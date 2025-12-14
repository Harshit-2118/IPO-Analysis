# Quick correlation check
import pandas as pd
df = pd.read_csv("OUTPUT/IPO_MASTER_DATABASE.csv")

# What's the correlation between subscription and gains?
if 'Total_Subscription' in df.columns and 'Listing_Gain_Pct' in df.columns:
    corr = df['Total_Subscription'].corr(df['Listing_Gain_Pct'])
    print(f"📈 Subscription-Gain Correlation: {corr:.3f}")
    
    # What does this mean?
    if corr > 0.3:
        print("   ➡️ Strong positive relationship: Higher subscription → Higher gains")
    elif corr > 0.1:
        print("   ➡️ Moderate positive relationship")
    elif corr < -0.1:
        print("   ➡️ Negative relationship: Higher subscription → Lower gains")
    else:
        print("   ➡️ Weak or no relationship")

# Best and worst years
if 'Data_Year' in df.columns and 'Listing_Gain_Pct' in df.columns:
    yearly_perf = df.groupby('Data_Year')['Listing_Gain_Pct'].mean()
    best_year = yearly_perf.idxmax()
    worst_year = yearly_perf.idxmin()
    print(f"\n🏆 Best year: {best_year} ({yearly_perf.max():.1f}% avg gain)")
    print(f"💥 Worst year: {worst_year} ({yearly_perf.min():.1f}% avg gain)")