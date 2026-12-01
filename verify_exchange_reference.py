"""Download NSE's public securities master and compare four named listing dates."""
from pathlib import Path
from urllib.request import urlopen
import argparse
from datetime import datetime, timezone
import hashlib
import json
import re
import pandas as pd

ROOT = Path(__file__).resolve().parent
URL = "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"
CHECKS = {
    "20MICRONS": "20 Microns Ltd.",
    "HYUNDAI": "Hyundai Motor India Ltd.",
    "WAAREEENER": "Waaree Energies Ltd.",
    "UNIMECH": "Unimech Aerospace & Manufacturing Ltd.",
}


def normalized_company(value):
    text = re.sub(r"[^a-z0-9]+", " ", str(value).casefold().replace("&", " and "))
    return "".join(word for word in text.split() if word not in {"ltd", "limited"})


def audit_name_date_matches(data, reference, output, digest):
    """Use unique exact normalized names; retain unmatched and ambiguous identities."""
    reference = reference.copy()
    reference["name_key"] = reference["NAME OF COMPANY"].map(normalized_company)
    sizes = reference.groupby("name_key").size()
    unique = reference.loc[reference.name_key.map(sizes) == 1].set_index("name_key")
    checked = data[["Company", "Opening Date", "Listing Date", "Source_File"]].copy()
    keys = checked.Company.map(normalized_company)
    checked["nse_company"] = keys.map(unique["NAME OF COMPANY"])
    checked["nse_symbol"] = keys.map(unique["SYMBOL"])
    checked["nse_listing_date"] = pd.to_datetime(keys.map(unique["DATE OF LISTING"]), format="%d-%b-%Y", errors="coerce")
    actual = pd.to_datetime(checked["Listing Date"], errors="coerce")
    checked["status"] = "unmatched_name"
    checked.loc[keys.map(sizes).gt(1), "status"] = "ambiguous_name"
    found = checked.nse_symbol.notna()
    checked.loc[found, "status"] = "date_conflict"
    checked.loc[found & actual.eq(checked.nse_listing_date), "status"] = "date_match"
    checked.loc[found & checked.nse_listing_date.isna(), "status"] = "unusable_reference_date"
    checked.to_csv(output / "nse_name_date_audit.csv", index=False)
    summary = {"source_url": URL, "source_sha256": digest,
               "method": "unique normalized company names, no fuzzy matching or automatic corrections",
               "counts": checked.status.value_counts().to_dict()}
    (output / "nse_name_date_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, help="Use an already downloaded NSE CSV")
    args = parser.parse_args()
    folder = ROOT / "data" / "reference"
    folder.mkdir(parents=True, exist_ok=True)
    path = args.reference or folder / "nse_equity_master.csv"
    if args.reference is None:
        with urlopen(URL, timeout=30) as response:
            path.write_bytes(response.read())
    reference = pd.read_csv(path)
    reference.columns = reference.columns.str.strip()
    data = pd.read_csv(ROOT / "OUTPUT" / "IPO_MASTER_DATABASE.csv")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    rows = []
    for symbol, company in CHECKS.items():
        official = reference.loc[reference.SYMBOL == symbol]
        project = data.loc[data.Company == company]
        if len(official) != 1 or len(project) != 1:
            raise ValueError(f"Expected exactly one record for {symbol}")
        expected = pd.to_datetime(official.iloc[0]["DATE OF LISTING"], format="%d-%b-%Y")
        actual = pd.to_datetime(project.iloc[0]["Listing Date"])
        rows.append({"symbol": symbol, "project_company": company,
                     "nse_company": official.iloc[0]["NAME OF COMPANY"],
                     "project_listing_date": actual.date(), "nse_listing_date": expected.date(),
                     "matches": actual == expected, "source_url": URL, "source_sha256": digest,
                     "retrieved_utc": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()})
    output = ROOT / "OUTPUT" / "audit"
    output.mkdir(parents=True, exist_ok=True)
    result = pd.DataFrame(rows)
    result.to_csv(output / "nse_listing_date_checks.csv", index=False)
    audit_name_date_matches(data, reference, output, digest)
    print(result[["symbol", "project_listing_date", "nse_listing_date", "matches"]].to_string(index=False))


if __name__ == "__main__":
    main()
