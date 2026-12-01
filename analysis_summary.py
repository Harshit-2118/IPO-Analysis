"""Produce a reproducible summary of subscription and listing-gain relationships."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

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
    chart = pairs.loc[pairs["Total_Subscription"] > 0]
    fig, ax = plt.subplots(figsize=(9, 4.4))
    ax.scatter(chart["Total_Subscription"], chart["Listing_Gain_Pct"], color="#315f8c", alpha=.5, s=18)
    ax.set_xscale("log")
    ax.axhline(0, color="#a4aeb9", linewidth=.8)
    ax.set(title=f"IPO subscription and listing-day gains | {int(pairs['Data_Year'].min())}-{int(pairs['Data_Year'].max())}",
           xlabel="Total subscription (times, logarithmic scale)", ylabel="Listing gain (%)")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(ROOT / "OUTPUT" / "subscription-gains.svg", bbox_inches="tight")
    plt.close(fig)
    print(f"Yearly correlations saved to {OUTPUT}")
    print("Associations are descriptive. Bootstrap interval resamples IPOs, not years.")


if __name__ == "__main__":
    main()
