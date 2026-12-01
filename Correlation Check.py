"""Summarize the association between subscription and listing gains."""
from pathlib import Path
import pandas as pd

path = Path(__file__).resolve().parent / "OUTPUT" / "IPO_MASTER_DATABASE.csv"
df = pd.read_csv(path)
required = ["Total_Subscription", "Listing_Gain_Pct"]
missing = [column for column in required if column not in df.columns]
if missing:
    raise ValueError(f"Missing required columns: {', '.join(missing)}")

pairs = df[required].apply(pd.to_numeric, errors="coerce").dropna()
print(f"Paired observations: {len(pairs)} of {len(df)}")
print(f"Pearson correlation: {pairs.corr().iloc[0, 1]:.3f}")
print(f"Spearman correlation: {pairs.corr(method='spearman').iloc[0, 1]:.3f}")
print("Correlations describe association and do not establish causation.")

if "Data_Year" in df.columns:
    gains = pd.to_numeric(df["Listing_Gain_Pct"], errors="coerce")
    yearly = df.assign(Listing_Gain_Pct=gains).groupby("Data_Year")["Listing_Gain_Pct"].agg(["mean", "count"])
    yearly = yearly.dropna(subset=["mean"])
    if not yearly.empty:
        print("\nYearly listing gains (mean and valid count):")
        print(yearly.to_string())
