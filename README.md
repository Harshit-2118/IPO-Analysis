# Indian IPOs: subscription demand and listing-day gains

**Can subscription demand help explain and predict listing-day gains?** This project explores Indian IPO records from raw annual files through cleaning, descriptive statistics, visualizations and correlation analysis.

| IPOs analyzed | Period | Median listing gain | Positive listing gains |
| ---: | :--- | ---: | ---: |
| 747 | 2006–2025 | 8.71% | 67.1% |

![Scatter plot of subscription and listing gains](docs/subscription-gains.svg)

The chart uses a logarithmic subscription axis and displays records with positive subscription values. The statistical results below use all complete pairs.

## Predictive benchmark

An expanding-window evaluation trains on earlier IPOs and validates on each year from 2016–2022. The selected model is fitted once before a 2023–2024 retrospective comparison of 153 IPOs. Every training outcome predates the earliest test IPO opening, and preprocessing is fitted on training data.

| 2023–2024 comparison | MAE, percentage points |
| --- | ---: |
| Historical mean | 25.78 |
| Forest using issue price and size | 27.01 |
| Absolute-error boosting with subscription demand | **22.04** |

The validation-selected absolute-error booster reduces later-period MAE by **14.5%** relative to the historical mean, with R² of 0.218. Huber regression performs best in the later period, while the booster wins on earlier validation MAE. Paired bootstrap improvement intervals include zero. These results are a retrospective comparison with assumed availability of final subscription statistics before listing.

![Predictive benchmark](docs/predictive/holdout_results.svg)

[Read the evaluation design, full comparison and limitations](PREDICTIVE_ANALYSIS.md). [Inspect holdout metrics](docs/predictive/holdout_metrics.csv) and [row-level predictions](docs/predictive/holdout_predictions.csv).

A separate 2025 evaluation covers 103 additional IPOs. The selected booster has MAE of **19.24**, while the historical median performs better at **14.68**. This exposes limited stability across periods. The 2025 sample runs through December 15, and its completeness is unverified. [Inspect the additional-year results](docs/predictive/additional_2025_metrics.csv).

## Descriptive findings

Among 720 IPOs with both total subscription and listing gain available, the Pearson correlation is **0.596** and the Spearman rank correlation is **0.659**. A 2,000-resample IPO-level bootstrap gives a 95% interval of **0.518–0.673** for Pearson's coefficient. The average listing gain across all 747 records is 19.59%, compared with a median of 8.71%.

These historical associations do not establish causation or strategy returns. The bootstrap resamples IPOs independently and does not account for shared market conditions within a year. Year-by-year coefficients and sample sizes are generated to help inspect variation across periods.

## What the project does

- Combines annual CSV files into a cleaned master dataset in CSV and Parquet formats.
- Validates required columns, reports unrecognized numeric values and missing data, removes exact duplicates, and flags remaining potential duplicates.
- Summarizes gains by year and subscription level, and creates charts for market trends, investor categories and correlations.
- Calculates Pearson and Spearman correlations, a reproducible bootstrap interval and yearly correlations.

The raw inputs contain three exact duplicate pairs, which are removed before analysis. Of the 747 remaining records, 27 lack total subscription data. The owner recalls either NSE or BSE as the original provider. Original export details remain unverified. Independent checks against NSE's public securities master confirm three sampled listing dates and flag one inconsistent date. [Read the data card and availability assumptions](DATA_CARD.md).

## Reproduce the analysis

Use Python 3.11 and a virtual environment. Activate the environment using the command for your operating system.

```bash
python -m venv .venv
python -m pip install -r requirements-analysis.txt
python ipo_analysis_pipeline.py
python data_audit.py
python "Correlation Check.py"
python analysis_summary.py
python predictive_analysis.py --development-only
python predictive_analysis.py
python -m unittest test_predictive_analysis
```

The pipeline reads `data/00_raw/ipo_report_listing_day_gainYYYY.csv`. It writes the master CSV and Parquet files to `OUTPUT/` and timestamped reports and charts to `ANALYSIS/`. It overwrites existing master files. The summary script writes yearly correlations to `OUTPUT/correlation_summary.csv`.

The pinned analysis requirements were installed and tested in a fresh Python 3.11 environment. Automated checks rebuild the data and run chronological development validation on pull requests.

## Definitions and limitations

Listing gain is the supplied percentage change from issue price to listing-day close. Subscription is expressed as a multiple of shares offered. The positive-gain rate uses records with a known gain. Listing gains do not account for allocation probability, fees, or the price at which an investor could trade. Results describe the included records.

Built with Python, pandas, NumPy, scikit-learn, SciPy, Matplotlib, seaborn and Parquet.
