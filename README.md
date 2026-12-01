# Indian IPOs: subscription demand and listing-day gains

**Does stronger subscription demand accompany higher listing-day gains?** This project explores Indian IPO records from raw annual files through cleaning, descriptive statistics, visualizations and correlation analysis.

| IPOs analyzed | Period | Median listing gain | Positive listing gains |
| ---: | :--- | ---: | ---: |
| 644 | 2006–2024 | 10.28% | 67.1% |

![Scatter plot of subscription and listing gains](docs/subscription-gains.svg)

The chart uses a logarithmic subscription axis and displays records with positive subscription values. The statistical results below use all complete pairs.

## Findings

Among 619 IPOs with both total subscription and listing gain available, the Pearson correlation is **0.625** and the Spearman rank correlation is **0.676**. A 2,000-resample IPO-level bootstrap gives a 95% interval of **0.543–0.704** for Pearson's coefficient. The average listing gain across all 644 records is 21.23%, compared with a median of 10.28%.

These historical associations do not establish causation or strategy returns. The bootstrap resamples IPOs independently and does not account for shared market conditions within a year. Year-by-year coefficients and sample sizes are generated to help inspect variation across periods.

## What the project does

- Combines annual CSV files into a cleaned master dataset in CSV and Parquet formats.
- Validates required columns, reports unrecognized numeric values and missing data, removes exact duplicates, and flags remaining potential duplicates.
- Summarizes gains by year and subscription level, and creates charts for market trends, investor categories and correlations.
- Calculates Pearson and Spearman correlations, a reproducible bootstrap interval and yearly correlations.

The raw inputs contain three exact duplicate pairs, which are removed before analysis. Of the 644 remaining records, 25 lack total subscription data. The original source and collection method are not documented in the repository, so the dataset's completeness and coverage cannot be independently established from these files.

## Reproduce the analysis

Use Python 3.11 and a virtual environment. Activate the environment using the command for your operating system.

```bash
python -m venv .venv
python -m pip install -r requirements.txt
python "ipo_analysis_pipeline code.txt"
python "Correlation Check.py"
python analysis_summary.py
```

The pipeline reads `data/00_raw/ipo_report_listing_day_gainYYYY.csv`. It writes the master CSV and Parquet files to `OUTPUT/` and timestamped reports and charts to `ANALYSIS/`. It overwrites existing master files. The summary script writes yearly correlations to `OUTPUT/correlation_summary.csv`.

## Definitions and limitations

Listing gain is the supplied percentage change from issue price to listing-day close. Subscription is expressed as a multiple of shares offered. The positive-gain rate uses records with a known gain. Listing gains do not account for allocation probability, fees, or the price at which an investor could trade. Results describe the included records.

Built with Python, pandas, NumPy, SciPy, Matplotlib, seaborn and Parquet.
