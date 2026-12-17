# IPO Atlas — Indian IPO Research & Forecasting

**How well does subscription demand predict listing gains?** In a retrospective backtest on 98 Indian mainboard IPOs from 2026, ridge regression reduced mean absolute error by **28.6%** compared with a forecast fixed at the training median. The model beat the baseline on 62 of 98 listings.

[Open the live Render demo](https://ipo-atlas-harshit.onrender.com) · [Render deployment](docs/v2/RENDER.md) · [V2 release and reproduction](docs/v2/RELEASE.md) · [Architecture](docs/v2/ARCHITECTURE.md) · [Product requirements](docs/v2/PRD.md)

## What the backtest covers

The model uses 23 IPOs from 2024 for training and 39 from 2025 for interval calibration. Both stayed fixed when I added 72 listings to the original 2026 sample. The [source audit](docs/coverage/README.md) accounts for 98 of 110 classified, dated mainboard entries in the exchange snapshot. The app keeps 747 legacy records separate from these 160 reviewed records.

| 2026 cohort | Listings | Ridge MAE | Median baseline MAE | Smaller error with ridge |
| --- | ---: | ---: | ---: | ---: |
| [Original sample](docs/uncertainty/report.json) | 26 | 13.41 pp | 26.02 pp | 20 |
| [Additional listings](docs/coverage/report.json) | 72 | 16.41 pp | 20.38 pp | 42 |
| Combined | 98 | 15.62 pp | 21.88 pp | 62 |

MAE is the mean absolute error in percentage points. The nominal 90% intervals covered 86 of 98 outcomes (87.8%) and averaged 64.57 percentage points wide. The error reduction was smaller on the additional listings. These are historical results from a research model.

## Prospective study

The [registered protocol](docs/prospective/README.md) requires a timestamped forecast before the outcome can count. The [initial run](https://github.com/Harshit-2118/IPO-Analysis/actions/runs/47412727696) archived 207 records and identified eight candidates. The [checked-in snapshot](data/prospective/status.json) contains no scored forecasts. See the [study archive](https://github.com/Harshit-2118/IPO-Analysis/releases/tag/ipo-atlas-prospective-v1) for subsequent captures and the [release notes](docs/v2/RELEASE.md) for limitations.

## Run locally

```bash
python -m pip install -r requirements-analysis.txt
python ipo_analysis_pipeline.py
python -m ipo_platform.build
python -m unittest discover
node scripts/test-model.mjs
python -m ipo_platform.cli serve
```

Open `http://127.0.0.1:8765`. The hosted app is a read-only static research snapshot; the optional local API and ledger CLI run in Python.

## Historical research foundation

**Can subscription demand help explain and predict listing-day gains?** This project explores Indian IPO records from raw annual files through cleaning, descriptive statistics, visualizations and correlation analysis.

| IPOs analyzed | Period | Median listing gain | Positive listing gains |
| ---: | :--- | ---: | ---: |
| 747 | 2006–2025 | 8.71% | 67.1% |

![Scatter plot of subscription and listing gains](docs/subscription-gains.svg)

The chart uses a logarithmic subscription axis and displays records with positive subscription values. The statistical results below use all complete pairs.

## Stability across years

A prequential experiment evaluates 394 IPOs across 2019–2025, refitting parameters annually and updating recent-IPO context only with outcomes listed before each new IPO's opening.

| Candidate | Pooled MAE, percentage points | Worst yearly MAE relative to median baseline |
| --- | ---: | ---: |
| Historical median | 24.29 | 1.000 |
| Annual subscription booster | 20.37 | 1.328 |
| Conservative context-centered Huber blend | 20.86 | **0.931** |

The conservative blend has lower MAE than the median baseline in each of the seven evaluated years. In 2025, its MAE is **13.67**, compared with **14.68** for the median and **19.50** for the annual booster. The booster has lower pooled error across years. Worst absolute yearly MAE is 32.80 for the blend and 29.97 for the booster. Both earlier-year selection policies still favor it, so the blend's observed stability remains a research finding.

![Yearly stability comparison](docs/stability/yearly_stability.svg)

All evaluated years have been inspected during project development. This is retrospective evidence, with independent future evaluation still required. [Read the stability design, tradeoffs and timing checks](STABILITY_REPORT.md).

The fixed ten-model benchmark was also rerun after correcting late-December selection timing and excluding four flagged date records. These corrections change its validation winner and supersede the earlier figures. [Inspect the corrected fixed benchmark](PREDICTIVE_ANALYSIS.md).

## Independent 2026 source evaluation

A frozen-model evaluation on **26 IPOs** from January–November 2026 uses official NSE allotment notices and listing-day archives. The conservative blend achieves **13.01 pp MAE**, compared with **16.81** for the historical median and **11.01** for the booster. The cohort contains 21 listing-date clusters and has substantial coverage gaps. No 2026 labels enter model fitting or tuning.

Every accepted record passes identity, share-count, price-reference and pre-listing archive-metadata checks. Legacy subscription definitions remain partly unresolved, and observed archive modification dates cannot certify exact first publication. [Read the source evidence, coverage, sensitivity results and reproduction steps](EVALUATION_2026.md).

## Descriptive findings

Among 720 IPOs with both total subscription and listing gain available, the Pearson correlation is **0.596** and the Spearman rank correlation is **0.659**. A 2,000-resample IPO-level bootstrap gives a 95% interval of **0.518–0.673** for Pearson's coefficient. The average listing gain across all 747 records is 19.59%, compared with a median of 8.71%.

These historical associations do not establish causation or strategy returns. The bootstrap resamples IPOs independently and does not account for shared market conditions within a year. Year-by-year coefficients and sample sizes are generated to help inspect variation across periods.

## What the project does

- Combines annual CSV files into a cleaned master dataset in CSV and Parquet formats.
- Validates required columns, reports unrecognized numeric values and missing data, removes exact duplicates, and flags remaining potential duplicates.
- Summarizes gains by year and subscription level, and creates charts for market trends, investor categories and correlations.
- Calculates Pearson and Spearman correlations, a reproducible bootstrap interval and yearly correlations.

The raw inputs contain three exact duplicate pairs, which are removed before analysis. Of the 747 remaining records, 27 lack total subscription data. The owner recalls either NSE or BSE as the original provider. Original export details remain unverified. A unique-name comparison against NSE's current securities master finds 544 matching listing dates, 26 date differences and 177 unmatched names. Four implausible date records are excluded from modeling under documented rules. [Read the data card and availability assumptions](DATA_CARD.md).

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
python stability_analysis.py
python verify_2026_sources.py
python evaluate_2026.py
python -m unittest test_predictive_analysis test_stability_analysis test_2026_evaluation
```

The pipeline reads `data/00_raw/ipo_report_listing_day_gainYYYY.csv`. It writes the master CSV and Parquet files to `OUTPUT/` and timestamped reports and charts to `ANALYSIS/`. It overwrites existing master files. The summary script writes yearly correlations to `OUTPUT/correlation_summary.csv`.

The pinned analysis requirements were installed and tested in a fresh Python 3.11 environment. Automated checks rebuild the data and run chronological development validation on pull requests.

## Definitions and limitations

Listing gain is the supplied percentage change from issue price to listing-day close. Subscription is expressed as a multiple of shares offered. The positive-gain rate uses records with a known gain. Listing gains do not account for allocation probability, fees, or the price at which an investor could trade. Results describe the included records.

Built with Python, pandas, NumPy, scikit-learn, SciPy, Matplotlib, seaborn and Parquet.
