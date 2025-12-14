"""
🚀 UPDATED INDIAN IPO ANALYSIS - WITH ERROR HANDLING
Fixed for missing pyarrow/fastparquet dependencies
"""

import pandas as pd
import numpy as np
import os
import glob
import re
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Try to import visualization libraries with fallbacks
try:
    import matplotlib.pyplot as plt
    import seaborn as sns
    from matplotlib import cm
    import matplotlib.gridspec as gridspec
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    MATPLOTLIB_AVAILABLE = False
    print("⚠️  Matplotlib not available, visualizations will be limited")

try:
    from scipy import stats
    SCIPY_AVAILABLE = True
except ImportError:
    SCIPY_AVAILABLE = False
    print("⚠️  SciPy not available, some statistical features disabled")

print("="*70)
print("🚀 INDIAN IPO ANALYSIS - LIGHTWEIGHT VERSION")
print("="*70)

# ==================== CONFIGURATION ====================
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data", "00_raw")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "01_interim")
ANALYSIS_DIR = os.path.join(BASE_DIR, "docs")

for directory in [OUTPUT_DIR, ANALYSIS_DIR]:
    os.makedirs(directory, exist_ok=True)

print(f"📁 Project Path: {BASE_DIR}")
print(f"📂 Data Folder: {DATA_DIR}")
print(f"💾 Output Folder: {OUTPUT_DIR}")

# ==================== DATA LOADING & CLEANING ====================
def load_and_combine_data():
    """Load all CSV files and combine them"""
    
    print("\n📊 LOADING IPO DATA...")
    print("-" * 50)
    
    # Find all CSV files
    csv_files = glob.glob(os.path.join(DATA_DIR, "ipo_report_listing_day_gain*.csv"))
    
    if not csv_files:
        print(f"❌ No CSV files found in {DATA_DIR}")
        print("   Please ensure your CSV files are in the DATA folder")
        return None
    
    print(f"✅ Found {len(csv_files)} files")
    
    all_dfs = []
    successful_files = 0
    
    for file_path in sorted(csv_files):
        try:
            filename = os.path.basename(file_path)
            # Extract year from filename
            year_match = re.search(r'ipo_report_listing_day_gain(\d{4})\.csv', filename)
            year = year_match.group(1) if year_match else "Unknown"
            
            print(f"   📖 {filename} -> Year {year}", end=" ")
            
            # Read CSV with multiple encoding attempts
            try:
                df = pd.read_csv(file_path, encoding='utf-8-sig')
            except:
                try:
                    df = pd.read_csv(file_path, encoding='latin-1')
                except:
                    df = pd.read_csv(file_path)
            
            # Store original column names for reference
            original_cols = df.columns.tolist()
            
            # Clean column names
            df.columns = [col.replace('<br/>', ' ').replace('\n', ' ').strip() for col in df.columns]
            
            # Standardize common column names
            column_mapping = {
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
                'TOTAL': 'Total_Subscription',
                'Company': 'Company_Name'
            }
            
            # Apply renaming for columns that exist
            rename_dict = {k: v for k, v in column_mapping.items() if k in df.columns}
            df.rename(columns=rename_dict, inplace=True)
            
            # Add metadata
            df['Data_Year'] = int(year) if year.isdigit() else year
            df['Source_File'] = filename
            
            # Clean numeric columns
            numeric_cols = ['Issue_Price', 'Issue_Amount_Cr', 'Listing_Open', 'Listing_Close', 
                          'QIB_Subscription', 'NII_Subscription', 'RII_Subscription', 'Total_Subscription']
            
            for col in numeric_cols:
                if col in df.columns:
                    # Remove commas and convert to numeric
                    df[col] = pd.to_numeric(df[col].astype(str).str.replace(',', ''), errors='coerce')
            
            # Handle gain/loss percentage column
            gain_cols = [col for col in df.columns if any(word in col.lower() for word in ['gain', 'loss', '%'])]
            if gain_cols:
                gain_col = gain_cols[0]
                # Remove % sign and convert to numeric
                df['Listing_Gain_Pct'] = pd.to_numeric(
                    df[gain_col].astype(str).str.replace('%', ''), 
                    errors='coerce'
                )
            
            # Clean date columns
            date_cols = [col for col in df.columns if 'Date' in col]
            for col in date_cols:
                try:
                    df[col] = pd.to_datetime(df[col], format='%b %d, %Y', errors='coerce')
                except:
                    try:
                        df[col] = pd.to_datetime(df[col], format='mixed', errors='coerce')
                    except:
                        pass
            
            all_dfs.append(df)
            successful_files += 1
            print(f"-> {len(df)} records")
            
        except Exception as e:
            print(f"\n   ✗ Error: {str(e)[:100]}")
    
    if not all_dfs:
        print("\n❌ No data was successfully loaded!")
        return None
    
    # Combine all dataframes
    print(f"\n🔗 Combining {successful_files} dataframes...")
    master_df = pd.concat(all_dfs, ignore_index=True, sort=False)
    
    # Calculate derived metrics if we have the data
    if 'Listing_Open' in master_df.columns and 'Listing_Close' in master_df.columns:
        master_df['Listing_Day_Change'] = master_df['Listing_Close'] - master_df['Listing_Open']
    
    if 'Opening Date' in master_df.columns and 'Listing Date' in master_df.columns:
        master_df['Days_to_List'] = (master_df['Listing Date'] - master_df['Opening Date']).dt.days
    
    # Add success flag
    if 'Listing_Gain_Pct' in master_df.columns:
        master_df['Success_Flag'] = master_df['Listing_Gain_Pct'] > 0
    
    # Reorder columns logically
    priority_cols = ['Data_Year', 'Company_Name', 'Opening Date', 'Listing Date', 
                    'Issue_Price', 'Issue_Amount_Cr', 'Listing_Open', 'Listing_Close', 
                    'Listing_Gain_Pct', 'Success_Flag',
                    'QIB_Subscription', 'NII_Subscription', 'RII_Subscription', 'Total_Subscription']
    
    # Only include columns that exist
    existing_cols = [col for col in priority_cols if col in master_df.columns]
    other_cols = [col for col in master_df.columns if col not in existing_cols]
    final_order = existing_cols + sorted(other_cols)
    
    master_df = master_df[final_order]
    
    # Save the master database
    print("\n💾 SAVING MASTER DATABASE...")
    
    # Always save as CSV (guaranteed to work)
    csv_path = os.path.join(OUTPUT_DIR, "IPO_MASTER_DATABASE.csv")
    master_df.to_csv(csv_path, index=False, encoding='utf-8-sig')
    print(f"   ✅ CSV: {csv_path}")
    
    # Try to save as Excel (optional)
    try:
        excel_path = os.path.join(OUTPUT_DIR, "IPO_MASTER_DATABASE.xlsx")
        master_df.to_excel(excel_path, index=False)
        print(f"   ✅ Excel: {excel_path}")
    except Exception as e:
        print(f"   ⚠️  Excel: Not saved (install openpyxl for Excel support)")
    
    # Try to save as Parquet (optional)
    try:
        parquet_path = os.path.join(OUTPUT_DIR, "IPO_MASTER_DATABASE.parquet")
        master_df.to_parquet(parquet_path, index=False)
        print(f"   ✅ Parquet: {parquet_path}")
    except Exception as e:
        print(f"   ⚠️  Parquet: Not saved (install pyarrow for Parquet support)")
    
    return master_df

# ==================== BASIC ANALYSIS ====================
def perform_basic_analysis(df):
    """Perform basic statistical analysis"""
    
    print("\n📊 PERFORMING BASIC ANALYSIS...")
    print("-" * 50)
    
    # Create timestamp for this analysis run
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    analysis_dir = os.path.join(ANALYSIS_DIR, f"analysis_{timestamp}")
    os.makedirs(analysis_dir, exist_ok=True)
    
    results = {
        'total_records': len(df),
        'years_covered': f"{df['Data_Year'].min()} to {df['Data_Year'].max()}",
        'year_count': df['Data_Year'].nunique()
    }
    
    # Basic statistics
    print(f"📈 BASIC STATISTICS:")
    print(f"   Total IPOs: {len(df):,}")
    print(f"   Years: {df['Data_Year'].min()} - {df['Data_Year'].max()}")
    print(f"   Unique years: {df['Data_Year'].nunique()}")
    
    if 'Listing_Gain_Pct' in df.columns:
        gain_stats = df['Listing_Gain_Pct'].describe()
        results['avg_gain'] = gain_stats['mean']
        results['median_gain'] = gain_stats['50%']
        results['max_gain'] = gain_stats['max']
        results['min_gain'] = gain_stats['min']
        results['success_rate'] = (df['Listing_Gain_Pct'] > 0).mean() * 100
        
        print(f"   Average listing gain: {gain_stats['mean']:.2f}%")
        print(f"   Median listing gain: {gain_stats['50%']:.2f}%")
        print(f"   Maximum gain: {gain_stats['max']:.1f}%")
        print(f"   Minimum gain: {gain_stats['min']:.1f}%")
        print(f"   Success rate: {(df['Listing_Gain_Pct'] > 0).mean()*100:.1f}%")
    
    if 'Issue_Amount_Cr' in df.columns:
        total_raised = df['Issue_Amount_Cr'].sum()
        avg_issue = df['Issue_Amount_Cr'].mean()
        results['total_raised'] = total_raised
        results['avg_issue_size'] = avg_issue
        
        print(f"   Total capital raised: ₹ {total_raised:,.0f} Cr")
        print(f"   Average issue size: ₹ {avg_issue:,.0f} Cr")
    
    # Yearly summary
    print(f"\n📅 YEARLY SUMMARY:")
    yearly_stats = df.groupby('Data_Year').agg(
        IPOs=('Data_Year', 'count')
    )
    
    if 'Listing_Gain_Pct' in df.columns:
        yearly_gain = df.groupby('Data_Year')['Listing_Gain_Pct'].mean().round(2)
        yearly_stats['Avg_Gain_%'] = yearly_gain
    
    if 'Issue_Amount_Cr' in df.columns:
        yearly_raised = df.groupby('Data_Year')['Issue_Amount_Cr'].sum().round(0)
        yearly_stats['Total_Raised_Cr'] = yearly_raised
    
    print(yearly_stats.to_string())
    
    # Save yearly stats to CSV
    yearly_stats_path = os.path.join(analysis_dir, "yearly_statistics.csv")
    yearly_stats.to_csv(yearly_stats_path)
    print(f"\n   💾 Yearly stats saved: {yearly_stats_path}")
    
    # Correlation analysis
    print(f"\n🔗 CORRELATION ANALYSIS:")
    
    # Select numeric columns for correlation
    numeric_df = df.select_dtypes(include=[np.number])
    
    if len(numeric_df.columns) > 1 and 'Listing_Gain_Pct' in numeric_df.columns:
        # Calculate correlations with listing gain
        correlations = numeric_df.corr()['Listing_Gain_Pct'].sort_values(ascending=False)
        
        print("   Correlation with Listing Gain (%):")
        for col, corr_value in correlations.items():
            if col != 'Listing_Gain_Pct' and not pd.isna(corr_value):
                direction = "🟢" if corr_value > 0.2 else "🔴" if corr_value < -0.2 else "⚪"
                print(f"      {direction} {col:25} {corr_value:6.3f}")
        
        # Save correlation matrix
        corr_matrix = numeric_df.corr()
        corr_path = os.path.join(analysis_dir, "correlation_matrix.csv")
        corr_matrix.to_csv(corr_path)
        print(f"   💾 Correlation matrix saved: {corr_path}")
    
    # Create a text report
    report_path = os.path.join(analysis_dir, "analysis_report.txt")
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("INDIAN IPO ANALYSIS REPORT\n")
        f.write("="*50 + "\n\n")
        f.write(f"Report Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Total IPOs Analyzed: {len(df):,}\n")
        f.write(f"Years Covered: {df['Data_Year'].min()} to {df['Data_Year'].max()}\n")
        f.write(f"Unique Years: {df['Data_Year'].nunique()}\n\n")
        
        if 'Listing_Gain_Pct' in df.columns:
            f.write("PERFORMANCE METRICS:\n")
            f.write(f"  Average Listing Gain: {df['Listing_Gain_Pct'].mean():.2f}%\n")
            f.write(f"  Median Listing Gain: {df['Listing_Gain_Pct'].median():.2f}%\n")
            f.write(f"  Success Rate: {(df['Listing_Gain_Pct'] > 0).mean()*100:.1f}%\n")
            f.write(f"  Maximum Gain: {df['Listing_Gain_Pct'].max():.1f}%\n")
            f.write(f"  Minimum Gain: {df['Listing_Gain_Pct'].min():.1f}%\n\n")
        
        if 'Issue_Amount_Cr' in df.columns:
            f.write(f"Total Capital Raised: ₹ {df['Issue_Amount_Cr'].sum():,.0f} Crores\n")
            f.write(f"Average Issue Size: ₹ {df['Issue_Amount_Cr'].mean():,.0f} Crores\n\n")
        
        f.write("KEY FINDINGS:\n")
        f.write("-"*30 + "\n")
        
        # Add key findings
        if 'Total_Subscription' in df.columns and 'Listing_Gain_Pct' in df.columns:
            corr = df['Total_Subscription'].corr(df['Listing_Gain_Pct'])
            if corr > 0.3:
                f.write(f"• Strong positive correlation between subscription and gains (r={corr:.2f})\n")
            elif corr > 0.1:
                f.write(f"• Moderate positive correlation between subscription and gains (r={corr:.2f})\n")
            elif corr < -0.1:
                f.write(f"• Negative correlation between subscription and gains (r={corr:.2f})\n")
            else:
                f.write(f"• Weak correlation between subscription and gains (r={corr:.2f})\n")
        
        # Find best and worst years
        if 'Listing_Gain_Pct' in df.columns:
            best_year = df.groupby('Data_Year')['Listing_Gain_Pct'].mean().idxmax()
            worst_year = df.groupby('Data_Year')['Listing_Gain_Pct'].mean().idxmin()
            best_gain = df.groupby('Data_Year')['Listing_Gain_Pct'].mean().max()
            worst_gain = df.groupby('Data_Year')['Listing_Gain_Pct'].mean().min()
            
            f.write(f"• Best performing year: {best_year} (avg gain: {best_gain:.1f}%)\n")
            f.write(f"• Worst performing year: {worst_year} (avg gain: {worst_gain:.1f}%)\n")
        
        f.write(f"\nDATA QUALITY:\n")
        f.write(f"-"*30 + "\n")
        f.write(f"Missing values per column:\n")
        for col in df.columns:
            missing = df[col].isnull().sum()
            if missing > 0:
                f.write(f"  {col}: {missing} missing ({missing/len(df)*100:.1f}%)\n")
    
    print(f"\n📄 Analysis report saved: {report_path}")
    
    return analysis_dir, results

# ==================== SIMPLE VISUALIZATIONS ====================
def create_simple_visualizations(df, analysis_dir):
    """Create basic visualizations if matplotlib is available"""
    
    if not MATPLOTLIB_AVAILABLE:
        print("\n⚠️  Matplotlib not available. Skipping visualizations.")
        print("   Install with: pip install matplotlib seaborn")
        return
    
    print("\n🎨 CREATING VISUALIZATIONS...")
    
    try:
        # Create a simple dashboard
        fig, axes = plt.subplots(2, 2, figsize=(14, 10))
        
        # 1. IPOs per Year
        yearly_counts = df['Data_Year'].value_counts().sort_index()
        axes[0, 0].bar(yearly_counts.index.astype(str), yearly_counts.values, color='steelblue')
        axes[0, 0].set_title('IPOs per Year', fontweight='bold')
        axes[0, 0].set_xlabel('Year')
        axes[0, 0].set_ylabel('Number of IPOs')
        axes[0, 0].tick_params(axis='x', rotation=45)
        
        # Add count labels
        for i, v in enumerate(yearly_counts.values):
            axes[0, 0].text(i, v + 0.5, str(v), ha='center', va='bottom', fontsize=9)
        
        # 2. Average Gain per Year (if available)
        if 'Listing_Gain_Pct' in df.columns:
            yearly_gain = df.groupby('Data_Year')['Listing_Gain_Pct'].mean()
            
            # Color bars based on value
            colors = ['green' if val > 0 else 'red' for val in yearly_gain.values]
            
            bars = axes[0, 1].bar(yearly_gain.index.astype(str), yearly_gain.values, color=colors, alpha=0.7)
            axes[0, 1].axhline(y=0, color='black', linestyle='-', linewidth=0.5)
            axes[0, 1].set_title('Average Listing Gain per Year', fontweight='bold')
            axes[0, 1].set_xlabel('Year')
            axes[0, 1].set_ylabel('Average Gain (%)')
            axes[0, 1].tick_params(axis='x', rotation=45)
            
            # Add value labels
            for bar, val in zip(bars, yearly_gain.values):
                height = bar.get_height()
                axes[0, 1].text(bar.get_x() + bar.get_width()/2., 
                               height + (1 if height > 0 else -3),
                               f'{val:.1f}%', 
                               ha='center', va='bottom' if height > 0 else 'top',
                               fontsize=9)
        
        # 3. Subscription vs Gain Scatter
        if 'Total_Subscription' in df.columns and 'Listing_Gain_Pct' in df.columns:
            # Clean and filter data
            df_clean = df[['Total_Subscription', 'Listing_Gain_Pct']].dropna()
            
            # Remove extreme outliers for better visualization
            q_low = df_clean['Total_Subscription'].quantile(0.05)
            q_high = df_clean['Total_Subscription'].quantile(0.95)
            df_filtered = df_clean[(df_clean['Total_Subscription'] >= q_low) & 
                                  (df_clean['Total_Subscription'] <= q_high)]
            
            scatter = axes[1, 0].scatter(df_filtered['Total_Subscription'], 
                                        df_filtered['Listing_Gain_Pct'],
                                        alpha=0.6, s=30)
            axes[1, 0].axhline(y=0, color='red', linestyle='--', alpha=0.5)
            axes[1, 0].set_xlabel('Total Subscription (Times)')
            axes[1, 0].set_ylabel('Listing Gain (%)')
            axes[1, 0].set_title('Subscription vs Listing Gain', fontweight='bold')
            
            # Add correlation coefficient
            corr = df_filtered['Total_Subscription'].corr(df_filtered['Listing_Gain_Pct'])
            axes[1, 0].text(0.05, 0.95, f'Correlation: {corr:.3f}', 
                           transform=axes[1, 0].transAxes, fontsize=10,
                           verticalalignment='top', bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.5))
        
        # 4. Gain Distribution Histogram
        if 'Listing_Gain_Pct' in df.columns:
            axes[1, 1].hist(df['Listing_Gain_Pct'].dropna(), bins=30, edgecolor='black', alpha=0.7)
            axes[1, 1].axvline(x=0, color='red', linestyle='--', linewidth=2, label='Break-even')
            
            # Add mean and median lines
            mean_gain = df['Listing_Gain_Pct'].mean()
            median_gain = df['Listing_Gain_Pct'].median()
            
            axes[1, 1].axvline(x=mean_gain, color='blue', linestyle='--', linewidth=1.5, 
                              label=f'Mean: {mean_gain:.1f}%')
            axes[1, 1].axvline(x=median_gain, color='green', linestyle='--', linewidth=1.5,
                              label=f'Median: {median_gain:.1f}%')
            
            # Color positive/negative areas
            axes[1, 1].axvspan(0, df['Listing_Gain_Pct'].max(), alpha=0.1, color='green')
            axes[1, 1].axvspan(df['Listing_Gain_Pct'].min(), 0, alpha=0.1, color='red')
            
            axes[1, 1].set_xlabel('Listing Gain (%)')
            axes[1, 1].set_ylabel('Frequency')
            axes[1, 1].set_title('Distribution of Listing Gains', fontweight='bold')
            axes[1, 1].legend()
        
        plt.suptitle(f'Indian IPO Analysis ({df["Data_Year"].min()}-{df["Data_Year"].max()})', 
                    fontsize=16, fontweight='bold')
        plt.tight_layout(rect=[0, 0, 1, 0.96])
        
        # Save the figure
        chart_path = os.path.join(analysis_dir, "ipo_analysis_dashboard.png")
        plt.savefig(chart_path, dpi=150, bbox_inches='tight')
        print(f"   ✅ Dashboard saved: {chart_path}")
        
        # Create a second figure for investor analysis
        if 'QIB_Subscription' in df.columns or 'RII_Subscription' in df.columns:
            fig2, ax2 = plt.subplots(figsize=(10, 6))
            
            investor_data = []
            colors = []
            labels = []
            
            if 'QIB_Subscription' in df.columns:
                investor_data.append(df['QIB_Subscription'].mean())
                colors.append('#2E86AB')
                labels.append('QIB')
            
            if 'NII_Subscription' in df.columns:
                investor_data.append(df['NII_Subscription'].mean())
                colors.append('#A23B72')
                labels.append('NII')
            
            if 'RII_Subscription' in df.columns:
                investor_data.append(df['RII_Subscription'].mean())
                colors.append('#F18F01')
                labels.append('RII')
            
            if investor_data:
                bars = ax2.bar(labels, investor_data, color=colors)
                ax2.set_title('Average Subscription by Investor Category', fontweight='bold')
                ax2.set_xlabel('Investor Category')
                ax2.set_ylabel('Average Subscription (Times)')
                
                # Add value labels
                for bar, val in zip(bars, investor_data):
                    height = bar.get_height()
                    ax2.text(bar.get_x() + bar.get_width()/2., height + 0.1,
                            f'{val:.1f}x', ha='center', va='bottom', fontsize=10)
                
                investor_chart_path = os.path.join(analysis_dir, "investor_analysis.png")
                plt.tight_layout()
                plt.savefig(investor_chart_path, dpi=150, bbox_inches='tight')
                print(f"   ✅ Investor analysis saved: {investor_chart_path}")
        
        plt.show()
        
    except Exception as e:
        print(f"   ⚠️  Could not create visualizations: {str(e)}")

# ==================== MAIN FUNCTION ====================
def main():
    """Main execution function"""
    
    start_time = datetime.now()
    
    print("\n" + "="*70)
    print("🚀 STARTING IPO ANALYSIS")
    print("="*70)
    
    try:
        # Step 1: Load and combine data
        df = load_and_combine_data()
        
        if df is None:
            print("\n❌ Failed to load data. Exiting.")
            return
        
        # Step 2: Perform basic analysis
        analysis_dir, results = perform_basic_analysis(df)
        
        # Step 3: Create visualizations
        create_simple_visualizations(df, analysis_dir)
        
        # Step 4: Calculate execution time
        end_time = datetime.now()
        execution_time = (end_time - start_time).total_seconds()
        
        print("\n" + "="*70)
        print("✅ ANALYSIS COMPLETED SUCCESSFULLY!")
        print("="*70)
        
        print(f"\n📊 SUMMARY:")
        print(f"   • Execution Time: {execution_time:.1f} seconds")
        print(f"   • Total IPOs: {results['total_records']:,}")
        print(f"   • Years Covered: {results['years_covered']}")
        
        if 'avg_gain' in results:
            print(f"   • Average Gain: {results['avg_gain']:.2f}%")
            print(f"   • Success Rate: {results['success_rate']:.1f}%")
        
        print(f"\n📁 OUTPUT FILES:")
        print(f"   • Master Database: {os.path.join(OUTPUT_DIR, 'IPO_MASTER_DATABASE.csv')}")
        print(f"   • Analysis Folder: {analysis_dir}")
        
        # Show quick tips for further analysis
        print(f"\n💡 QUICK ANALYSIS COMMANDS:")
        print(f"   # Load the data for further analysis")
        print(f"   import pandas as pd")
        print(f"   df = pd.read_csv(r'{os.path.join(OUTPUT_DIR, 'IPO_MASTER_DATABASE.csv')}')")
        print(f"\n   # Get correlation between subscription and gains")
        print(f"   correlation = df['Total_Subscription'].corr(df['Listing_Gain_Pct'])")
        print(f"   print(f'Correlation: {{correlation:.3f}}')")
        
    except Exception as e:
        print(f"\n❌ ERROR: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()