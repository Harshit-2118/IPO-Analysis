"""Audit reviewed 2026 evidence offline; optionally reverify original NSE files."""
import argparse
import hashlib
import io
import json
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "data" / "evaluation_2026"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def source_bytes(url, cache, expected=None):
    """Download only the public exchange archive; never accept changed snapshots silently."""
    parsed = urlparse(url)
    require(parsed.scheme == "https" and parsed.hostname == "nsearchives.nseindia.com",
            "Only the recorded official NSE archive is supported")
    suffix = Path(parsed.path).suffix
    require(suffix.lower() in {".pdf", ".zip", ".csv"}, "Unsupported source type")
    path = cache / (hashlib.sha256(url.encode()).hexdigest()[:20] + suffix)
    cache.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with urlopen(url, timeout=60) as response:
            content = response.read()
        if expected:
            require(hashlib.sha256(content).hexdigest() == expected, f"Source hash changed: {url}")
        path.write_bytes(content)
    content = path.read_bytes()
    if expected:
        require(hashlib.sha256(content).hexdigest() == expected, f"Cached source hash changed: {url}")
    return content


def validate_features(features, counts, metadata):
    require(not features.empty, "Empty cohort")
    require(not features.symbol.duplicated().any() and not features.ISIN.duplicated().any(),
            "Duplicate cohort identity")
    from predictive_analysis import FEATURES
    require(np.isfinite(features[FEATURES].to_numpy()).all(), "Non-finite feature")
    require(features[FEATURES].ge(0).all().all(), "Negative feature")
    require(features[["Issue_Price", "Issue_Amount_Cr"]].gt(0).all().all(), "Invalid issue terms")
    require(set(counts.symbol) == set(features.symbol), "Count/feature cohort mismatch")
    timing = []
    for row in features.to_dict("records"):
        symbol = row["symbol"]
        group = counts.loc[counts.symbol.eq(symbol)]
        require(set(group.role) <= {"retail", "nii", "qib", "anchor", "other", "total", "reported_net_total"},
                f"Unrecognized count role: {symbol}")
        values = group[["applied_shares", "reserved_shares"]].to_numpy()
        require(np.isfinite(values).all() and (values >= 0).all() and (values == np.floor(values)).all(),
                f"Invalid share counts: {symbol}")
        require(group.reserved_shares.gt(0).all(), f"Invalid denominator: {symbol}")
        require(group.role.eq("total").sum() == 1, f"Ambiguous total: {symbol}")
        total = group.loc[group.role.eq("total")].iloc[0]
        parts = group.loc[~group.role.isin(["total", "reported_net_total"])]
        for column in ["applied_shares", "reserved_shares"]:
            require(parts[column].sum() == total[column], f"Counts do not reconcile: {symbol}")
        for role_set, feature in [({"retail"}, "RII_Subscription"), ({"nii"}, "NII_Subscription"),
                                  ({"qib", "anchor"}, "QIB_Subscription"),
                                  ({"qib"}, "QIB_Ex_Anchor_Sensitivity")]:
            subset = parts.loc[parts.role.isin(role_set)]
            require(not subset.empty, f"Required category missing: {symbol}")
            ratio = subset.applied_shares.sum() / subset.reserved_shares.sum()
            require(np.isclose(ratio, row[feature], rtol=1e-10), f"Feature/count mismatch: {symbol}/{feature}")
        require(np.isclose(total.applied_shares / total.reserved_shares, row["Total_Subscription"], rtol=1e-10),
                f"Total feature/count mismatch: {symbol}")
        printed = group.loc[group.reported_times.notna()]
        require(((printed.applied_shares / printed.reserved_shares - printed.reported_times).abs() <= .025).all(),
                f"Printed ratio mismatch: {symbol}")
        require(abs(row["Issue_Amount_Cr"] / (total.reserved_shares * row["Issue_Price"] / 1e7) - 1) <= .02,
                f"Offer amount mismatch: {symbol}")
        meta = metadata[symbol]
        modified = pd.to_datetime(meta["last_modified"], utc=True)
        require(modified == pd.Timestamp(row["source_last_modified_utc"]), f"Metadata mismatch: {symbol}")
        require(meta["url"] == row["source_url"], f"Source URL mismatch: {symbol}")
        opening = pd.Timestamp(row["Opening Date"]).tz_localize("Asia/Kolkata")
        listing = pd.Timestamp(row["Listing Date"]).tz_localize("Asia/Kolkata")
        asof = pd.Timestamp(row["prediction_asof_utc"])
        require(opening < modified <= asof < listing, f"Feature publication gate failed: {symbol}")
        require(asof.tz_convert("Asia/Kolkata").time().isoformat() == "23:59:59", f"Invalid date-level cutoff: {symbol}")
        timing.append({"symbol": symbol, "source_modified_utc": modified.isoformat(),
                       "prediction_asof_utc": asof.isoformat(), "listing_midnight_utc": listing.tz_convert("UTC").isoformat(),
                       "hours_before_listing_midnight": (listing - asof).total_seconds() / 3600,
                       "evidence_level": "archive date metadata observed after event"})
    return pd.DataFrame(timing)


def extract_price(content, row):
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".csv")]
        require(len(names) == 1, "Expected one bhavcopy CSV")
        frame = pd.read_csv(archive.open(names[0]))
    if 'FinInstrmTp' not in frame.columns:
        required={'ISIN','SYMBOL','SERIES','PREVCLOSE','OPEN','CLOSE','TIMESTAMP'}
        require(required<=set(frame.columns),'Unrecognized official bhavcopy schema')
        match=frame.loc[frame.ISIN.eq(row['ISIN']) & frame.SERIES.isin(['EQ','BE'])]
        require(len(match)==1,f"Missing or ambiguous official price: {row['symbol']}")
        result=match.iloc[0]
        require(pd.to_datetime(result.TIMESTAMP,format='%d-%b-%Y').date().isoformat()==row['Listing Date'],f"Wrong trading date: {row['symbol']}")
        require(np.isclose(float(result.PREVCLOSE),row['Issue_Price'],rtol=0,atol=.01),f"IPO reference price mismatch: {row['symbol']}")
        require(np.isfinite([float(result.OPEN),float(result.CLOSE)]).all() and min(float(result.OPEN),float(result.CLOSE))>0,'Invalid official listing price')
        return {'symbol':row['symbol'],'ISIN':result.ISIN,'trade_date':row['Listing Date'],
                'exchange_symbol':result.SYMBOL,'series':result.SERIES,'issue_reference_price':float(result.PREVCLOSE),
                'listing_open':float(result.OPEN),'listing_close':float(result.CLOSE)}
    match = frame.loc[frame.ISIN.eq(row["ISIN"]) & frame.FinInstrmTp.eq("STK") & frame.SctySrs.isin(["EQ", "BE"])]
    require(len(match) == 1, f"Missing or ambiguous official price: {row['symbol']}")
    result = match.iloc[0]
    require(result.TradDt == row["Listing Date"], f"Wrong trading date: {row['symbol']}")
    require(np.isclose(float(result.PrvsClsgPric), row["Issue_Price"], rtol=0, atol=.01),
            f"IPO reference price mismatch: {row['symbol']}")
    return {"symbol": row["symbol"], "ISIN": result.ISIN, "trade_date": result.TradDt,
            "exchange_symbol": result.TckrSymb, "series": result.SctySrs,
            "issue_reference_price": float(result.PrvsClsgPric), "listing_open": float(result.OpnPric),
            "listing_close": float(result.ClsPric)}


def audit(folder=EVIDENCE):
    plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    for name, expected in plan["feature_artifact_sha256"].items():
        require(digest(folder / name) == expected, f"Frozen feature evidence changed: {name}")
    features = pd.read_csv(folder / "features.csv")
    counts = pd.read_csv(folder / "subscription_counts.csv")
    metadata = {item["symbol"]: item for item in json.loads((folder / "publication_metadata.json").read_text())}
    registry = pd.DataFrame(json.loads((folder / "candidate_registry.json").read_text()))
    exclusions = pd.read_csv(folder / "exclusions.csv")
    require(not registry.symbol.duplicated().any(), "Duplicate registered candidate")
    require(set(features.symbol).isdisjoint(exclusions.symbol), "Included and excluded cohorts overlap")
    require(set(features.symbol) | set(exclusions.symbol) == set(registry.symbol), "Unreported candidate")
    require(len(features) == plan["accepted_features"] and len(registry) == plan["registered_candidates"], "Frozen cohort count changed")
    master_path = folder / "nse_identity_snapshot.csv"
    require(digest(master_path) == "b492fc5089790b05bb2c8eb1350ed3c0b188c39b20b9248a6a849060897c136f", "NSE identity snapshot changed")
    master = pd.read_csv(master_path)
    master.columns = master.columns.str.strip()
    from verify_exchange_reference import normalized_company
    for row in features.to_dict("records"):
        candidate = registry.loc[registry.symbol.eq(row["symbol"])].iloc[0]
        require(candidate["isin"] == row["ISIN"] and candidate.listing_date == row["Listing Date"]
                and candidate.boa_url == row["source_url"], "Registered identity changed")
        official = master.loc[master["ISIN NUMBER"].eq(row["ISIN"])]
        require(len(official) == 1, f"Ambiguous exchange identity: {row['symbol']}")
        official = official.iloc[0]
        require(normalized_company(official["NAME OF COMPANY"]) == normalized_company(row["Company"]),
                f"Exchange company identity mismatch: {row['symbol']}")
        require(pd.to_datetime(official["DATE OF LISTING"], format="%d-%b-%Y") == pd.Timestamp(row["Listing Date"]),
                f"Exchange listing date mismatch: {row['symbol']}")
    timing = validate_features(features, counts, metadata)
    return plan, features, timing


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download-cache", type=Path, help="Re-download and hash-check primary sources. No network by default.")
    args = parser.parse_args()
    _, features, timing = audit()
    if args.download_cache:
        manifest = json.loads((EVIDENCE / "price_sources.json").read_text())
        for row in features.to_dict("records"):
            source_bytes(row["source_url"], args.download_cache, row["source_sha256"])
        outcomes = pd.read_csv(EVIDENCE / "outcomes.csv").set_index("symbol")
        for row in features.to_dict("records"):
            source = manifest[row["Listing Date"]]
            content = source_bytes(source["url"], args.download_cache, source["sha256"])
            price = extract_price(content, row)
            recorded = outcomes.loc[row["symbol"]]
            for key, value in price.items():
                if key != "symbol":
                    require(recorded[key] == value, f"Price evidence changed: {row['symbol']}/{key}")
        print("Original PDFs and listing-day prices match recorded hashes and facts")
    print(f"Verified {len(features)} feature records, counts and publication gates")


if __name__ == "__main__":
    main()
