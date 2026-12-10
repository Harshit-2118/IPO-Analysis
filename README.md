# IPO Atlas — Indian IPO Research & Forecasting

**Explore IPO outcomes, inspect model estimates and trace the source evidence behind each input.**

[Open the live Render demo](https://ipo-atlas-harshit.onrender.com) · [Render deployment](docs/v2/RENDER.md) · [V2 release and reproduction](docs/v2/RELEASE.md) · [Architecture](docs/v2/ARCHITECTURE.md) · [Product requirements](docs/v2/PRD.md)

The v2 research app includes a searchable explorer, source and timing drill-downs, separate chronological model comparisons, a saved-model scenario calculator and a prospective ledger. It keeps the 747 legacy records and 258 primary-source-reviewed records across 2023–2026 in distinct evidence tracks. Seventeen older reviewed records carry explicit gross-definition caveats; 241 records are eligible for the stricter challenger. Historical estimates are not relabelled as prospective forecasts.

The saved model remains research-only. Original legacy provenance, full feature equivalence, population completeness and prospective coverage remain unresolved. This revision makes no new prospective-performance claim. [Read the implemented scope and remaining research gates](docs/v2/RELEASE.md).

**V2.4: expanded evidence and a separately validated challenger.** Seven of the remaining twelve exclusions are recovered, giving **105/110 source-reviewed 2026 entries** in the scoped NSE snapshot. A stricter whole-document definition audit flags ten older 2026 records, leaving **95 eligible evaluation outcomes**. It also flags seven older development records. **91 additional 2023–2025 IPOs** support an expanded experiment with **81 fitting + 65 calibration records**. A design published before source expansion selects Huber using three eligible 2024 quarterly folds. On the 95-record retrospective sample, MAE is **14.97 pp**, versus **20.03 pp** for its training-median baseline and **16.10 pp** for the registered Ridge on the same sample. The paired improvement interval is **−0.68 to 2.99 pp**, so superiority remains uncertain. The challenger's 90% band covers **79/95 (83.2%)** with **56.05 pp** width. The prospective artifact and calculator stay frozen. [Full audit, all candidates, tradeoffs and reproduction](docs/challenger/README.md).

**V2.3 snapshot (5 December): source recovery and operating prospective collection.** That snapshot included 98 reviewed 2026 IPOs out of 110 classified, dated mainboard entries in an official NSE register snapshot, covering all twelve months. Adding 72 records leaves the model/calibration unchanged: combined MAE is 15.62 pp versus 21.88 pp for its training-median baseline; 90% nominal coverage is 86/98 (87.8%), with mean width 64.57 pp. [Coverage, exclusions and per-record provenance](docs/coverage/README.md).

**Prospective collection has started.** [The successful startup run](https://github.com/Harshit-2118/IPO-Analysis/actions/runs/47412727696) archived 207 observed issue records and eight in-scope candidates awaiting final evidence. That startup snapshot contained zero forecasts/outcomes; consult the study archive for later captures. Captures and monitoring reports are retained in the [permanent study archive](https://github.com/Harshit-2118/IPO-Analysis/releases/tag/ipo-atlas-prospective-v1); the active twice-daily schedule preserves outages and missing cases.

The [prospective protocol](docs/prospective/README.md) is registered before its 5 December 2026 start. The workflow captures sources, requires manual review, verifies independently timestamped forecast publication and scores official outcomes. Scheduled execution activates after merge to `main`; no prospective performance has been claimed. The production demo runs on Render from merged `main`; this release becomes live after merge and a successful build.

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
