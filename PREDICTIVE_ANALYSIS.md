# Predicting IPO listing-day gains

Can subscription demand improve estimates of listing-day gains beyond issue price, issue size and historical averages? This experiment predicts the supplied issue-to-listing-close percentage gain and evaluates predictions in chronological order.

![Historical holdout results](docs/predictive/holdout_results.svg)

## Evaluation design

Annual expanding-window validation covers 2016–2022, producing 230 predictions. For each test year, training uses only IPOs whose listing outcome predates the earliest opening date in that test year. This conservative boundary removes overlapping IPOs whose outcome might otherwise leak into training. Imputation, scaling and model fitting occur inside each training fold.

The model with the lowest pooled validation mean absolute error is selected before the final evaluation. All preprocessing and hyperparameters are fixed in the script. The selected model is a random forest with 300 trees, a maximum depth of six and a minimum of ten observations per leaf.

The final historical holdout comprises 153 IPOs listed in 2023–2024. Models are fitted once to 486 earlier IPOs, with the latest training listing on December 22, 2022. The earliest holdout opening is December 23, 2022. There is no refitting during the holdout period.

Six specifications are compared. Historical mean and median predictors use the training target alone. Ridge and random forest models using issue price and size provide comparisons for the same two algorithms using those features plus total, QIB, NII and retail subscription multiples. The ridge pipeline applies log1p and scaling after median imputation. The forest uses median imputation. Missing indicators are fitted within the training data.

## Results

Errors are measured in percentage points of listing gain. Positive-gain direction accuracy uses a zero threshold on the predicted gain.

| Model | Validation MAE | Holdout MAE | Holdout RMSE | Holdout R² | Holdout direction accuracy |
| --- | ---: | ---: | ---: | ---: | ---: |
| Historical mean | 25.91 | 25.78 | 38.42 | -0.063 | 79.7% |
| Historical median | 24.86 | 27.84 | 42.94 | -0.328 | 79.7% |
| Issue terms, ridge | 25.61 | 26.24 | 39.38 | -0.117 | 79.1% |
| Issue terms, forest | 25.67 | 27.01 | 39.76 | -0.138 | 79.7% |
| Subscription, ridge | 19.87 | 23.39 | 31.51 | 0.285 | 82.4% |
| **Subscription, forest — selected** | **17.93** | **23.26** | **34.12** | **0.162** | **83.7%** |

The selected model reduces holdout MAE by 9.8% relative to the historical mean and by 13.9% relative to the issue-terms forest. The holdout subscription ridge achieves lower RMSE and higher R², while the forest was selected using validation MAE. Large errors remain, and predictive performance declines from validation to the later holdout.

Direction accuracy should be read alongside the 79.7% historical baseline. Most holdout IPOs have positive gains, so accuracy alone would overstate the usefulness of the model. This is a regression experiment with a secondary sign metric.

## Feature availability and interpretation

The intended prediction point is after final subscription statistics become available and before listing. Features include issue price, issue amount, and final subscription multiples. Listing open, listing close, realized gain, company identity and post-listing variables are excluded from the feature matrix. Dates determine validation boundaries only.

The data lacks timestamps for subscription publication, issue closing dates and revisions to the source. Availability at the stated prediction point is an assumption. Final subscription figures cannot support a decision made before those figures are published. This experiment measures historical predictive association and does not estimate executable investment returns, allocation probability or transaction costs.

The 2023–2024 period is a retrospective holdout after earlier descriptive exploration of the dataset. It provides a chronological comparison rather than prospective live evidence. The script performs no tuning against holdout metrics.

## Data checks

The cleaned dataset contains 644 records after removing three identical source duplicates. The model loader excludes one record, 20 Microns Ltd., whose recorded opening date is September 8, 2008 and listing date is September 6, 2008. The raw record is preserved. The remaining 643 records are eligible, with some excluded from individual training windows by the chronological boundary. Missing numeric features are imputed using training data. Conflicting company/listing-date records stop the run.

The original collection source and coverage remain undocumented. Results depend on the included historical sample and do not establish population completeness or stability under future market conditions.

## Reproduce

After installing the repository requirements and rebuilding the cleaned master dataset, run from the repository root.

```bash
python predictive_analysis.py
python -m unittest test_predictive_analysis
```

The script accepts `--input` and `--output`. Defaults use the repository-relative master file and `OUTPUT/predictive/`. It writes fold metrics, pooled validation metrics, holdout metrics, row-level validation and holdout predictions, a summary with the input SHA-256 and scikit-learn version, and SVG/PNG plots. Outputs are overwritten on each run. The fixed evaluation design covers 2006–2024 and rejects newer observations to prevent silent changes to the holdout.

The checks verify that training outcomes after the earliest test opening are excluded and that changing holdout target values cannot change predictions. The recorded run used the local Anaconda environment with scikit-learn 1.7.2. A fresh installation using the repository's pinned dependency versions has not been verified.
