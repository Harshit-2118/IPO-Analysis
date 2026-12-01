# Chronological IPO prediction benchmark

This experiment asks whether final subscription demand improves estimates of issue-to-listing-close gain beyond issue terms and historical averages.

![Retrospective evaluation](docs/predictive/holdout_results.svg)

## Evaluation design

Seven expanding-window folds cover 2016–2022, producing 230 validation predictions per candidate. Every training listing outcome predates the earliest test IPO opening. Imputation and scaling are fitted inside training folds. The lowest pooled validation MAE determines selection, with model name as a deterministic tie-breaker.

The expanded candidate set adds robust Huber regression, extra trees and histogram gradient boosting with absolute and squared error losses to the original six models. Configurations were fixed before running the expanded later-period evaluation. Parameters are explicit in the script.

The development-only mode saves metrics, predictions and selection.json before evaluating later years. The selected absolute-error booster uses 150 iterations, learning rate 0.05, seven maximum leaf nodes, at least 15 samples per leaf and L2 regularization of 10. Early stopping is disabled to avoid an internal random split.

The 2023–2024 comparison contains 153 IPOs. Models are fitted once on 486 earlier IPOs, through December 22, 2022. The earliest test opening is December 23, 2022. There is no refitting during the later period. These years have already been inspected in earlier project iterations, so this is a retrospective comparison.

## Results

Errors are in percentage points.

| Model | Validation MAE | Later MAE | Later RMSE | Later R² |
| --- | ---: | ---: | ---: | ---: |
| Historical mean | 25.91 | 25.78 | 38.42 | -0.063 |
| Historical median | 24.86 | 27.84 | 42.94 | -0.328 |
| Issue terms, ridge | 25.61 | 26.24 | 39.38 | -0.117 |
| Issue terms, forest | 25.67 | 27.01 | 39.76 | -0.138 |
| Subscription, ridge | 19.87 | 23.39 | 31.51 | 0.285 |
| Subscription, forest | 17.93 | 23.26 | 34.12 | 0.162 |
| Subscription, Huber | 18.63 | 20.12 | 30.31 | 0.338 |
| Subscription, extra trees | 17.51 | 24.34 | 36.06 | 0.063 |
| **Subscription, absolute-error boosting — selected** | **17.46** | **22.04** | **32.95** | **0.218** |
| Subscription, squared-error boosting | 17.83 | 24.54 | 37.16 | 0.006 |

The selected model's later MAE is 14.5% below the historical mean and 5.2% below the earlier forest. Huber has the lowest later-period MAE, but it was not the validation winner. This distinction is retained.

Selected-model MAE is 17.27 in 2023 and 25.12 in 2024. Direction accuracy is 83.0%, compared with the historical baseline's 79.7%. Most later IPOs have positive gains, so accuracy alone overstates the information supplied by the model.

## Uncertainty

Paired bootstrap comparisons resample identical IPO indices for each model, using 2,000 draws and seed 42. Positive differences favor the selected model. Its mean-baseline MAE reduction is 3.73 points, with a 95% interval from -1.11 to 8.49. The forest comparison is 1.22 points, with an interval from -0.60 to 3.04. Both intervals include zero.

These intervals describe conditional prediction-error differences and assume independent IPO observations. They exclude training uncertainty and shared market regimes. The numerical improvement has substantial uncertainty about its stability.

## Reproduce

Use Python 3.11 and an activated virtual environment.

```bash
python -m pip install -r requirements-analysis.txt
python -m pip check
python ipo_analysis_pipeline.py
python data_audit.py
python predictive_analysis.py --development-only
python predictive_analysis.py
python -m unittest test_predictive_analysis
```

The legacy text entry point delegates to the Python pipeline. The predictive script accepts --input and --output. It saves metrics, predictions, selection, input SHA-256, package version, plots, year-specific metrics and paired error comparisons. Outputs are overwritten. The fixed design rejects data beyond 2025.

A fresh isolated Python 3.11 environment installed the pinned analysis requirements, passed pip check, rebuilt the dataset and completed the analysis and tests. Four checks cover chronological isolation, target independence, impossible dates and conflicting duplicate records. The GitHub workflow installs dependencies, runs the tests, rebuilds and audits data, and evaluates development folds.

[Data provenance and feature availability](DATA_CARD.md) · [Metrics](docs/predictive/holdout_metrics.csv) · [Paired comparisons](docs/predictive/paired_error_comparisons.csv)

## Additional 2025 evaluation

The repository-wide CI rebuild revealed a 2025 input absent from the earlier local dataset. With candidate configurations and the selection rule fixed, the selected algorithm was refitted on 642 IPOs whose outcomes preceded December 31, 2024, the earliest opening in the 2025 sample. The 103 listings run from January 7 through December 15, 2025.

| Model | 2025 MAE | 2025 RMSE | 2025 R² |
| --- | ---: | ---: | ---: |
| Historical mean | 19.47 | 22.51 | -0.387 |
| Historical median | **14.68** | **19.13** | **-0.002** |
| Earlier subscription forest | 21.56 | 28.85 | -1.279 |
| Validation-selected booster | 19.24 | 26.23 | -0.884 |

The selected booster underperforms the historical median in this additional period. Its negative R² and higher errors on large misses show that the earlier improvement does not transfer reliably to this sample. The historical median is the strongest 2025 comparator among the fixed candidates. The algorithm selection is retained and no configurations are revised after this result.

[All 2025 model metrics](docs/predictive/additional_2025_metrics.csv) · [2025 row-level predictions](docs/predictive/additional_2025_predictions.csv)
