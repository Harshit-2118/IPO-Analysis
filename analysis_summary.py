"""Produce a reproducible summary of subscription and listing-gain relationships."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parent
INPUT = ROOT / "OUTPUT" / "IPO_MASTER_DATABASE.csv"
OUTPUT = ROOT / "OUTPUT" / "correlation_summary.csv"


def main():
    data = pd.read_csv(INPUT)
    required = ["Data_Year", "Total_Subscription", "Listing_Gain_Pct"]
    missing = sorted(set(required) - set(data.columns))
    if missing:
        raise ValueError(f"Missing required columns: {', '.join(missing)}")
    pairs = data[required].copy()
    for column in required:
        pairs[column] = pd.to_numeric(pairs[column], errors="coerce")
    pairs = pairs.dropna(subset=["Total_Subscription", "Listing_Gain_Pct"])
    if len(pairs) < 3:
        raise ValueError("At least three complete observations are required.")

    rng = np.random.default_rng(42)
    values = pairs[["Total_Subscription", "Listing_Gain_Pct"]].to_numpy()
    bootstraps = []
    for _ in range(2000):
        sample = values[rng.integers(0, len(values), len(values))]
        coefficient = pd.Series(sample[:, 0]).corr(pd.Series(sample[:, 1]))
        if np.isfinite(coefficient):
            bootstraps.append(coefficient)
    low, high = np.percentile(bootstraps, [2.5, 97.5])
    print(f"Complete pairs: {len(pairs)} of {len(data)}")
    print(f"Pearson: {pairs['Total_Subscription'].corr(pairs['Listing_Gain_Pct']):.3f}")
    print(f"Pearson bootstrap 95% interval: [{low:.3f}, {high:.3f}]")
    print(f"Spearman: {spearmanr(values[:, 0], values[:, 1]).statistic:.3f}")

    rows = []
    for year, group in pairs.groupby("Data_Year"):
        if len(group) < 3:
            continue
        rows.append({
            "year": int(year),
            "complete_pairs": len(group),
            "pearson": group["Total_Subscription"].corr(group["Listing_Gain_Pct"]),
            "spearman": group["Total_Subscription"].corr(group["Listing_Gain_Pct"], method="spearman"),
        })
    pd.DataFrame(rows, columns=["year", "complete_pairs", "pearson", "spearman"]).to_csv(OUTPUT, index=False)
    print(f"Yearly correlations saved to {OUTPUT}")
    print("Associations are descriptive. Bootstrap interval resamples IPOs, not years.")


if __name__ == "__main__":
    main()
