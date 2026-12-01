"""Record immutable input fingerprints and audit the analysis dataset."""
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent


def audit():
    rows = []
    for path in sorted((ROOT / "data" / "00_raw").glob("ipo_report_listing_day_gain*.csv")):
        year = int(path.stem.removeprefix("ipo_report_listing_day_gain"))
        frame = pd.read_csv(path, encoding="utf-8-sig")
        required = {"Company", "Opening Date", "Listing Date", "TOTAL"}
        missing = required - set(frame.columns)
        if missing:
            raise ValueError(f"{path.name}: missing columns {sorted(missing)}")
        rows.append({"file": path.relative_to(ROOT).as_posix(), "year": year,
                     "rows": len(frame), "exact_duplicate_extras": int(frame.duplicated().sum()),
                     "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
    master = pd.read_csv(ROOT / "OUTPUT" / "IPO_MASTER_DATABASE.csv")
    opening = pd.to_datetime(master["Opening Date"], errors="coerce")
    listing = pd.to_datetime(master["Listing Date"], errors="coerce")
    bad_dates = opening.isna() | listing.isna() | (opening > listing)
    long_lag = (listing - opening).dt.days > 365
    implied_gain = 100 * (master["Listing_Close"] / master["Issue_Price"] - 1)
    gain_mismatch = (implied_gain - master["Listing_Gain_Pct"]).abs() > .05
    summary = {"source_status": "original provider, download dates and license unverified",
               "raw_rows": sum(row["rows"] for row in rows),
               "raw_exact_duplicate_extras": sum(row["exact_duplicate_extras"] for row in rows),
               "master_rows": len(master), "invalid_date_rows": int(bad_dates.sum()),
               "listing_lag_over_365_days": int(long_lag.sum()),
               "gain_formula_mismatches_over_0_05_pp": int(gain_mismatch.sum()),
               "missing_total_subscription": int(master["Total_Subscription"].isna().sum()),
               "missing_listing_gain": int(master["Listing_Gain_Pct"].isna().sum())}
    output = ROOT / "OUTPUT" / "audit"
    output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(output / "raw_manifest.csv", index=False)
    master.loc[bad_dates | long_lag, ["Company", "Opening Date", "Listing Date", "Source_File"]].to_csv(
        output / "date_exceptions.csv", index=False)
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    audit()
