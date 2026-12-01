import pandas as pd
import glob
import os
import re
import numpy as np
from datetime import datetime
import matplotlib.pyplot as plt
import seaborn as sns

# ==================== CONFIGURATION ====================
BASE_PATH = os.path.dirname(os.path.abspath(__file__))
DATA_FOLDER = os.path.join(BASE_PATH, "data", "00_raw")
OUTPUT_FOLDER = os.path.join(BASE_PATH, "OUTPUT")
ANALYSIS_FOLDER = os.path.join(BASE_PATH, "ANALYSIS")

# Create necessary folders
for folder in [OUTPUT_FOLDER, ANALYSIS_FOLDER]:
    os.makedirs(folder, exist_ok=True)

print(f"📁 Project Structure:")
print(f"   Data: {DATA_FOLDER}")
print(f"   Output: {OUTPUT_FOLDER}")
print(f"   Analysis: {ANALYSIS_FOLDER}")
print()

# ==================== DATA LOADING & CLEANING ====================
def clean_ipo_data(filepath):
    """
    Professional-grade data cleaning for IPO CSVs
    Returns: Cleaned DataFrame
    """
    try:
        # Read with proper encoding
        df = pd.read_csv(filepath, encoding='utf-8-sig')
        
        # Extract year from filename
        year_match = re.search(r'ipo_report_listing_day_gain(\d{4})\.csv', filepath)
        year = year_match.group(1) if year_match else "Unknown"
        
        # Clean column names
        df.columns = [re.sub(r'<br.*?>', ' ', col).strip() for col in df.columns]
        df.columns = [col.replace('\n', ' ').replace('  ', ' ') for col in df.columns]
        
        # Standardize column names
        column_standardization = {
            'Issue Price (Rs.)': 'Issue_Price',
            'Issue Amount (Rs.cr.)': 'Issue_Amount_Cr',
            'Issue Amount (Rs. cr.)': 'Issue_Amount_Cr',
            'Open Price on Listing (Rs.)': 'Listing_Open',
            'Close Price on Listing (Rs.)': 'Listing_Close',
            '% Gain / Loss (Issue price v/s Close price on Listing)': 'Listing_Gain_Pct',
            'Gain / Loss %': 'Listing_Gain_Pct',
            'QIB': 'QIB_Subscription',
            'NII': 'NII_Subscription', 
            'RII': 'RII_Subscription',
            'TOTAL': 'Total_Subscription'
        }
        df.rename(columns={k: v for k, v in column_standardization.items() if k in df.columns}, inplace=True)
        
        required = ['Company', 'Listing Date', 'Issue_Price', 'Issue_Amount_Cr', 'Listing_Open',
                    'Listing_Close', 'Listing_Gain_Pct', 'QIB_Subscription',
                    'NII_Subscription', 'RII_Subscription', 'Total_Subscription']
        missing = [col for col in required if col not in df.columns]
        if missing:
            raise ValueError(f"Missing required columns: {', '.join(missing)}")

        # Clean and convert numeric columns
        numeric_cols = ['Issue_Price', 'Issue_Amount_Cr', 'Listing_Open', 'Listing_Close', 
                       'Listing_Gain_Pct', 'QIB_Subscription', 'NII_Subscription', 
                       'RII_Subscription', 'Total_Subscription']
        
        for col in numeric_cols:
            if col in df.columns:
                # Remove commas, convert to float
                original = df[col].astype('string').str.strip().str.replace(',', '', regex=False)
                converted = pd.to_numeric(original, errors='coerce')
                invalid = original.notna() & original.ne('') & converted.isna()
                if invalid.any():
                    print(f"\n   {col}: {invalid.sum()} unrecognized values converted to missing")
                df[col] = converted
        
        # Convert date columns with multiple format support
        date_columns = [col for col in df.columns if 'Date' in col]
        for col in date_columns:
            df[col] = pd.to_datetime(df[col], format='mixed', errors='coerce')
        
        # Add metadata
        df['Data_Year'] = int(year) if year.isdigit() else year
        df['Source_File'] = os.path.basename(filepath)
        
        # Calculate derived metrics
        if 'Opening Date' in df.columns and 'Listing Date' in df.columns:
            df['Days_to_Listing'] = (df['Listing Date'] - df['Opening Date']).dt.days
        
        if 'Listing_Open' in df.columns and 'Listing_Close' in df.columns:
            df['Listing_Day_Volatility'] = (abs(df['Listing_Open'] - df['Listing_Close']) / df['Listing_Open'].replace(0, np.nan)) * 100
        
        return df
        
    except Exception as e:
        raise ValueError(f"Error processing {os.path.basename(filepath)}: {e}") from e

# ==================== MAIN PIPELINE ====================
def build_ipo_database():
    """
    Main pipeline: Load, clean, combine all IPO data
    """
    print("🔍 Searching for IPO files...")
    files = glob.glob(os.path.join(DATA_FOLDER, "ipo_report_listing_day_gain*.csv"))
    
    if not files:
        raise FileNotFoundError(f"No input files found in {DATA_FOLDER}")
    
    print(f"📥 Found {len(files)} files:")
    
    all_data = []
    yearly_stats = {}
    
    for file in sorted(files):
        year_match = re.search(r'ipo_report_listing_day_gain(\d{4})\.csv', file)
        if year_match:
            year = year_match.group(1)
            print(f"   Processing {year}...", end=" ")
            
            df = clean_ipo_data(file)
            if df is not None and not df.empty:
                all_data.append(df)
                yearly_stats[year] = len(df)
                print(f"✓ {len(df)} records")
            else:
                print(f"✗ Failed")
    
    if not all_data:
        print("❌ No valid data found")
        return None
    
    # Combine all data
    master_df = pd.concat(all_data, ignore_index=True, sort=False)
    
    exact_duplicates = master_df.duplicated()
    print(f"Exact duplicate rows removed: {exact_duplicates.sum()}")
    master_df = master_df.loc[~exact_duplicates].copy()
    duplicates = master_df.duplicated(subset=['Company', 'Listing Date'], keep=False)
    print(f"Potential duplicate company/listing-date rows: {duplicates.sum()}")
    print(f"Missing listing gains: {master_df['Listing_Gain_Pct'].isna().sum()}")
    print(f"Missing subscriptions: {master_df['Total_Subscription'].isna().sum()}")

    # Order columns logically
    primary_cols = ['Data_Year', 'Company', 'Opening Date', 'Listing Date', 
                    'Issue_Price', 'Issue_Amount_Cr', 'Listing_Open', 'Listing_Close', 
                    'Listing_Gain_Pct', 'QIB_Subscription', 'NII_Subscription', 
                    'RII_Subscription', 'Total_Subscription']
    
    # Add remaining columns
    existing_primary = [col for col in primary_cols if col in master_df.columns]
    other_cols = [col for col in master_df.columns if col not in existing_primary]
    final_order = existing_primary + sorted(other_cols)
    
    master_df = master_df[final_order]
    
    # Save master database
    master_path = os.path.join(OUTPUT_FOLDER, "IPO_MASTER_DATABASE.csv")
    master_df.to_csv(master_path, index=False, encoding='utf-8-sig')
    
    # Also save as Parquet for better performance
    master_df.to_parquet(os.path.join(OUTPUT_FOLDER, "IPO_MASTER_DATABASE.parquet"))
    
    print(f"\n✅ DATABASE CREATED SUCCESSFULLY!")
    print(f"   Total records: {len(master_df):,}")
    print(f"   Time period: {master_df['Data_Year'].min()} - {master_df['Data_Year'].max()}")
    print(f"   Master file: {master_path}")
    print(f"   Parquet file: {os.path.join(OUTPUT_FOLDER, 'IPO_MASTER_DATABASE.parquet')}")
    
    return master_df

# ==================== ADVANCED ANALYSIS ====================
def analyze_ipo_performance(df):
    """
    Run comprehensive financial analysis on IPO data
    """
    print("\n📊 RUNNING ADVANCED ANALYSIS...")
    
    # Create analysis subfolder for this run
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_folder = os.path.join(ANALYSIS_FOLDER, f"analysis_{timestamp}")
    os.makedirs(run_folder, exist_ok=True)
    
    # 1. Basic Statistics
    print("\n1️⃣ BASIC STATISTICS")
    print("="*50)
    
    basic_stats = pd.DataFrame({
        'Metric': ['Total IPOs', 'Years Covered', 'Avg Listing Gain', 'Median Gain', 
                  'Success Rate (>0%)', 'Avg Subscription', 'Max Gain', 'Min Gain'],
        'Value': [len(df), df['Data_Year'].nunique(), 
                 f"{df['Listing_Gain_Pct'].mean():.2f}%",
                 f"{df['Listing_Gain_Pct'].median():.2f}%",
                 f"{(df['Listing_Gain_Pct'].dropna() > 0).mean()*100:.1f}%",
                 f"{df['Total_Subscription'].mean():.1f}x",
                 f"{df['Listing_Gain_Pct'].max():.1f}%",
                 f"{df['Listing_Gain_Pct'].min():.1f}%"]
    })
    print(basic_stats.to_string(index=False))
    print(f"Known listing gains: {df['Listing_Gain_Pct'].notna().sum()} of {len(df)}")
    
    # 2. Yearly Performance Analysis
    print("\n2️⃣ YEARLY PERFORMANCE METRICS")
    print("="*50)
    
    yearly_analysis = df.groupby('Data_Year').agg(
        IPO_Count=('Company', 'count'),
        Avg_Gain=('Listing_Gain_Pct', 'mean'),
        Median_Gain=('Listing_Gain_Pct', 'median'),
        Win_Rate=('Listing_Gain_Pct', lambda x: (x.dropna() > 0).mean() * 100),
        Avg_Subscription=('Total_Subscription', 'mean'),
        Total_Raised_Cr=('Issue_Amount_Cr', 'sum'),
        Volatility=('Listing_Gain_Pct', 'std')
    ).round(2)
    
    print(yearly_analysis)
    yearly_analysis.to_csv(os.path.join(run_folder, "yearly_performance.csv"))
    
    # 3. Correlation Analysis
    print("\n3️⃣ CORRELATION MATRIX (Key Metrics)")
    print("="*50)
    
    corr_columns = ['Listing_Gain_Pct', 'Total_Subscription', 'QIB_Subscription', 
                   'NII_Subscription', 'RII_Subscription', 'Issue_Amount_Cr', 
                   'Issue_Price']
    corr_matrix = df[corr_columns].corr()
    
    print("\nCorrelation with Listing Gain:")
    gain_corr = corr_matrix['Listing_Gain_Pct'].sort_values(ascending=False)
    for metric, value in gain_corr.items():
        if metric != 'Listing_Gain_Pct':
            direction = "🟢 POSITIVE" if value > 0.1 else "🔴 NEGATIVE" if value < -0.1 else "⚪ WEAK"
            print(f"   {metric:25} {value:6.3f}  {direction}")
    
    # 4. Investor Behavior Analysis
    print("\n4️⃣ INVESTOR CATEGORY ANALYSIS")
    print("="*50)
    
    investor_stats = pd.DataFrame({
        'Category': ['QIB (Institutions)', 'NII (High Net Worth)', 'RII (Retail)'],
        'Avg_Subscription': [df['QIB_Subscription'].mean(), 
                           df['NII_Subscription'].mean(), 
                           df['RII_Subscription'].mean()],
        'Correlation_with_Gain': [df['QIB_Subscription'].corr(df['Listing_Gain_Pct']),
                                 df['NII_Subscription'].corr(df['Listing_Gain_Pct']),
                                 df['RII_Subscription'].corr(df['Listing_Gain_Pct'])]
    }).round(3)
    
    print(investor_stats.to_string(index=False))
    
    # 5. Performance by Subscription Buckets
    print("\n5️⃣ PERFORMANCE BY SUBSCRIPTION LEVEL")
    print("="*50)
    
    df['Subscription_Bucket'] = pd.cut(df['Total_Subscription'], 
                                       bins=[0, 1, 3, 10, 50, 100, 1000, float('inf')],
                                       right=False,
                                       labels=['0-<1x', '1-<3x', '3-<10x', '10-<50x', '50-<100x', '100-<1000x', '1000x+'])
    
    bucket_stats = df.groupby('Subscription_Bucket', observed=False).agg(
        Count=('Company', 'count'),
        Avg_Gain=('Listing_Gain_Pct', 'mean'),
        Win_Rate=('Listing_Gain_Pct', lambda x: (x.dropna() > 0).mean() * 100),
        Median_Gain=('Listing_Gain_Pct', 'median')
    ).round(2)
    
    print(bucket_stats)
    
    return {
        'dataframe': df,
        'yearly_stats': yearly_analysis,
        'correlation_matrix': corr_matrix,
        'run_folder': run_folder
    }

# ==================== VISUALIZATION ====================
def create_visualizations(results):
    """
    Create professional visualizations
    """
    print("\n🎨 CREATING VISUALIZATIONS...")
    
    df = results['dataframe']
    run_folder = results['run_folder']
    
    # Set style
    plt.style.use('seaborn-v0_8-darkgrid')
    sns.set_palette("husl")
    
    # Figure 1: Yearly Trends
    fig1, axes1 = plt.subplots(2, 2, figsize=(16, 12))
    
    # 1A: IPOs per Year
    yearly_counts = df.groupby('Data_Year')['Company'].count()
    axes1[0, 0].bar(yearly_counts.index.astype(str), yearly_counts.values, color='steelblue')
    axes1[0, 0].set_title('Number of IPOs per Year', fontsize=14, fontweight='bold')
    axes1[0, 0].set_xlabel('Year')
    axes1[0, 0].set_ylabel('Number of IPOs')
    axes1[0, 0].tick_params(axis='x', rotation=45)
    
    # 1B: Average Gain per Year
    yearly_gain = df.groupby('Data_Year')['Listing_Gain_Pct'].mean()
    axes1[0, 1].plot(yearly_gain.index.astype(str), yearly_gain.values, 
                     marker='o', linewidth=2, color='crimson')
    axes1[0, 1].axhline(y=0, color='gray', linestyle='--', alpha=0.5)
    axes1[0, 1].fill_between(yearly_gain.index.astype(str), 0, yearly_gain.values, 
                             where=yearly_gain.values > 0, color='green', alpha=0.3)
    axes1[0, 1].fill_between(yearly_gain.index.astype(str), 0, yearly_gain.values, 
                             where=yearly_gain.values < 0, color='red', alpha=0.3)
    axes1[0, 1].set_title('Average Listing Gain per Year', fontsize=14, fontweight='bold')
    axes1[0, 1].set_xlabel('Year')
    axes1[0, 1].set_ylabel('Average Gain (%)')
    axes1[0, 1].tick_params(axis='x', rotation=45)
    
    # 1C: Subscription vs Gain Scatter
    scatter = axes1[1, 0].scatter(df['Total_Subscription'], df['Listing_Gain_Pct'], 
                                  c=df['Issue_Amount_Cr'], alpha=0.6, 
                                  cmap='viridis', s=50)
    axes1[1, 0].set_xscale('log')  # Log scale for better visualization
    axes1[1, 0].set_xlabel('Total Subscription (Times, log scale)')
    axes1[1, 0].set_ylabel('Listing Day Gain (%)')
    axes1[1, 0].set_title('Subscription vs Listing Gain', fontsize=14, fontweight='bold')
    plt.colorbar(scatter, ax=axes1[1, 0], label='Issue Amount (₹ Cr)')
    
    # 1D: Distribution of Gains
    axes1[1, 1].hist(df['Listing_Gain_Pct'].dropna(), bins=50, 
                     edgecolor='black', alpha=0.7, density=True)
    axes1[1, 1].axvline(x=0, color='red', linestyle='--', linewidth=2, label='Break-even')
    axes1[1, 1].axvline(x=df['Listing_Gain_Pct'].median(), color='green', 
                        linestyle='--', linewidth=2, label=f'Median: {df["Listing_Gain_Pct"].median():.1f}%')
    axes1[1, 1].set_xlabel('Listing Day Gain (%)')
    axes1[1, 1].set_ylabel('Density')
    axes1[1, 1].set_title('Distribution of Listing Gains', fontsize=14, fontweight='bold')
    axes1[1, 1].legend()
    
    plt.suptitle('Indian IPO Market Analysis', fontsize=16, fontweight='bold')
    plt.tight_layout()
    plt.savefig(os.path.join(run_folder, 'ipo_analysis_dashboard.png'), dpi=150, bbox_inches='tight')
    
    # Figure 2: Investor Analysis
    fig2, axes2 = plt.subplots(1, 2, figsize=(14, 6))
    
    # 2A: Subscription by Investor Type
    investor_data = pd.DataFrame({
        'Category': ['QIB', 'NII', 'RII'],
        'Avg_Subscription': [df['QIB_Subscription'].mean(), 
                           df['NII_Subscription'].mean(), 
                           df['RII_Subscription'].mean()]
    })
    axes2[0].bar(investor_data['Category'], investor_data['Avg_Subscription'], 
                 color=['#2E86AB', '#A23B72', '#F18F01'])
    axes2[0].set_title('Average Subscription by Investor Type', fontsize=14, fontweight='bold')
    axes2[0].set_xlabel('Investor Category')
    axes2[0].set_ylabel('Average Subscription (Times)')
    
    # 2B: Correlation Heatmap
    corr_cols = ['Listing_Gain_Pct', 'Total_Subscription', 'QIB_Subscription', 
                'NII_Subscription', 'RII_Subscription', 'Issue_Amount_Cr']
    corr_data = df[corr_cols].corr()
    im = axes2[1].imshow(corr_data, cmap='coolwarm', vmin=-1, vmax=1)
    axes2[1].set_xticks(range(len(corr_cols)))
    axes2[1].set_yticks(range(len(corr_cols)))
    axes2[1].set_xticklabels(corr_cols, rotation=45, ha='right')
    axes2[1].set_yticklabels(corr_cols)
    axes2[1].set_title('Correlation Heatmap', fontsize=14, fontweight='bold')
    
    # Add correlation values
    for i in range(len(corr_cols)):
        for j in range(len(corr_cols)):
            text = axes2[1].text(j, i, f'{corr_data.iloc[i, j]:.2f}',
                                ha="center", va="center", color="black", fontsize=9)
    
    plt.colorbar(im, ax=axes2[1])
    plt.tight_layout()
    plt.savefig(os.path.join(run_folder, 'investor_analysis.png'), dpi=150, bbox_inches='tight')
    
    print(f"   Visualizations saved to: {run_folder}")
    plt.show()

# ==================== FINANCE ENGINEERING PROJECTS ====================
def suggest_projects(df):
    """
    Suggest finance engineering projects based on the data
    """
    print("\n" + "="*60)
    print("💡 FINANCE ENGINEERING PROJECT SUGGESTIONS")
    print("="*60)
    
    projects = [
        {
            "name": "IPO Success Prediction Model",
            "difficulty": "Advanced",
            "description": "ML model predicting listing day gains",
            "features": ["Subscription rates", "Issue size", "Year quarter", "Investor mix"],
            "models": ["XGBoost", "Random Forest", "Neural Network"],
            "output": "Binary (Positive/Negative) or % gain prediction"
        },
        {
            "name": "Optimal IPO Allocation Strategy",
            "difficulty": "Intermediate",
            "description": "Backtest different subscription strategies",
            "strategies": ["QIB-focused", "Retail sentiment", "Size-based", "Sector rotation"],
            "metrics": ["Sharpe ratio", "Max drawdown", "Win rate", "Alpha"],
            "output": "Trading strategy with expected returns"
        },
        {
            "name": "IPO Market Regime Detection",
            "difficulty": "Advanced",
            "description": "Cluster analysis to identify IPO market phases",
            "techniques": ["K-means clustering", "PCA", "Time-series segmentation"],
            "regimes": ["Hot market", "Cold market", "Bubble", "Recovery"],
            "output": "Market phase indicator and trading signals"
        },
        {
            "name": "Subscription Anomaly Detection",
            "difficulty": "Intermediate",
            "description": "Identify IPOs with unusual subscription patterns",
            "methods": ["Z-score analysis", "Isolation Forest", "DBSCAN"],
            "anomalies": ["Manipulation signals", "Informed trading", "Sentiment extremes"],
            "output": "Risk scoring for each IPO"
        },
        {
            "name": "IPO Pricing Efficiency Analysis",
            "difficulty": "Expert",
            "description": "Calculate 'money left on table' and pricing inefficiencies",
            "metrics": ["Underpricing %", "First-day returns", "Long-term performance"],
            "analysis": ["Bookrunner comparison", "Sector analysis", "Market timing"],
            "output": "Pricing efficiency scores and arbitrage opportunities"
        }
    ]
    
    for i, project in enumerate(projects, 1):
        print(f"\n{i}. {project['name']} [{project['difficulty']}]")
        print(f"   📝 {project['description']}")
        print(f"   🛠️  Techniques: {', '.join(project.get('features', project.get('techniques', project.get('methods', []))))}")
        print(f"   📊 Output: {project['output']}")
    
    # Save project suggestions
    projects_df = pd.DataFrame(projects)
    projects_df.to_csv(os.path.join(OUTPUT_FOLDER, "project_suggestions.csv"), index=False)
    
    print(f"\n📁 Project details saved to: {os.path.join(OUTPUT_FOLDER, 'project_suggestions.csv')}")

# ==================== MAIN EXECUTION ====================
if __name__ == "__main__":
    print("🚀 INDIAN IPO DATA ANALYSIS PIPELINE")
    print("="*60)
    
    # Step 1: Build the database
    master_data = build_ipo_database()
    
    if master_data is not None:
        # Step 2: Run analysis
        analysis_results = analyze_ipo_performance(master_data)
        
        # Step 3: Create visualizations
        create_visualizations(analysis_results)
        
        # Step 4: Suggest projects
        suggest_projects(master_data)
        
        # Step 5: Save analysis report
        report_path = os.path.join(analysis_results['run_folder'], "analysis_report.txt")
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("INDIAN IPO ANALYSIS REPORT\n")
            f.write("="*50 + "\n\n")
            f.write(f"Analysis Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Total IPOs Analyzed: {len(master_data)}\n")
            f.write(f"Time Period: {master_data['Data_Year'].min()} - {master_data['Data_Year'].max()}\n")
            f.write(f"Average Listing Gain: {master_data['Listing_Gain_Pct'].mean():.2f}%\n")
            f.write(f"Success Rate: {(master_data['Listing_Gain_Pct'].dropna() > 0).mean()*100:.1f}%\n\n")
            
            # Add key findings
            f.write("KEY FINDINGS:\n")
            f.write("-"*30 + "\n")
            
            # Correlation findings
            gain_corr = master_data[['Listing_Gain_Pct', 'Total_Subscription', 
                                    'QIB_Subscription', 'NII_Subscription', 
                                    'RII_Subscription']].corr()['Listing_Gain_Pct']
            
            predictor_corr = gain_corr.drop('Listing_Gain_Pct').dropna()
            strongest_pos = predictor_corr[predictor_corr > 0].nlargest(1)
            strongest_neg = predictor_corr[predictor_corr < 0].nsmallest(1)
            
            for metric, value in strongest_pos.items():
                f.write(f"• Strongest positive correlation: {metric} = {value:.3f}\n")
            for metric, value in strongest_neg.items():
                f.write(f"• Strongest negative correlation: {metric} = {value:.3f}\n")
        
        print(f"\n📄 Analysis report saved to: {report_path}")
        print("\n" + "="*60)
        print("✅ ANALYSIS COMPLETE!")
        print("="*60)
        
        # Show quick access paths
        print("\n📁 QUICK ACCESS:")
        print(f"   Master Database: {os.path.join(OUTPUT_FOLDER, 'IPO_MASTER_DATABASE.csv')}")
        print(f"   Latest Analysis: {analysis_results['run_folder']}")
        print(f"   Project Ideas: {os.path.join(OUTPUT_FOLDER, 'project_suggestions.csv')}")
