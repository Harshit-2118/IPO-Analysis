# Fixed chronological IPO benchmark

This benchmark estimates issue-to-listing-close gains using issue terms and final subscription multiples. The [stability study](STABILITY_REPORT.md) separately evaluates annual selection and lagged IPO context.

## Timing and cohort corrections

The model loader excludes four date exceptions from 747 cleaned records. One listing precedes opening. Three records have opening-to-listing gaps exceeding twelve years. An analyst-defined limit of 365 days flags the latter for exclusion while preserving the raw files.

The earlier version let model selection use a few late-December validation outcomes unavailable at the earliest test opening. Selection now includes only validation outcomes listed before December 23, 2022. This leaves 223 selection predictions and changes the winner to subscription_extra_trees. The corrected cohort and timing supersede the earlier published benchmark figures.

## Fixed evaluation

Seven annual folds cover 2016–2022. Every training outcome precedes the earliest test opening, and preprocessing is fitted inside each training fold. Lowest pooled MAE on available validation outcomes determines selection. The ten candidate configurations remain explicit in code.

The 2023–2024 comparison fits models once on 483 earlier IPOs and predicts 153 later listings. The last training listing is December 22, 2022 and the first test opening is December 23, 2022. This period has been inspected repeatedly and is retrospective.

| Model | Selection MAE | 2023–2024 MAE | RMSE | R² |
| --- | --- | --- | --- | --- |
| historical_mean | 25.707 | 25.776 | 38.401 | -0.062 |
| historical_median | 25.112 | 27.843 | 42.941 | -0.328 |
| issue_terms_ridge | 25.172 | 26.244 | 39.370 | -0.116 |
| issue_terms_forest | 25.220 | 27.078 | 39.696 | -0.135 |
| subscription_ridge | 19.445 | 23.547 | 31.655 | 0.278 |
| subscription_forest | 17.968 | 23.093 | 33.710 | 0.182 |
| subscription_huber | 17.977 | 20.158 | 30.284 | 0.340 |
| subscription_extra_trees | 17.425 | 24.497 | 36.192 | 0.057 |
| subscription_boost_absolute | 17.451 | 22.564 | 33.962 | 0.169 |
| subscription_boost_squared | 17.727 | 23.650 | 35.815 | 0.076 |

The additional 2025 comparison refits the candidates on 639 earlier IPOs and predicts 103 later listings. Selection remains based on the earlier validation outcomes.

| Model | 2025 MAE | RMSE | R² |
| --- | --- | --- | --- |
| historical_mean | 19.499 | 22.537 | -0.391 |
| historical_median | 14.684 | 19.131 | -0.002 |
| issue_terms_ridge | 19.194 | 22.467 | -0.382 |
| issue_terms_forest | 18.433 | 22.152 | -0.344 |
| subscription_ridge | 23.507 | 28.741 | -1.263 |
| subscription_forest | 21.568 | 28.710 | -1.258 |
| subscription_huber | 16.942 | 20.815 | -0.187 |
| subscription_extra_trees | 22.570 | 29.175 | -1.331 |
| subscription_boost_absolute | 19.501 | 26.622 | -0.941 |
| subscription_boost_squared | 21.428 | 29.499 | -1.383 |

The simple median remains a strong later comparator. Chronological selection alone does not guarantee stability under changing conditions. The stability experiment adds lagged context and conservative predictions, and reports both advantages and costs.

## Reproduction

Use Python 3.11 and an activated environment.

```bash
python -m pip install -r requirements-analysis.txt
python ipo_analysis_pipeline.py
python data_audit.py
python predictive_analysis.py --development-only
python predictive_analysis.py
python -m unittest test_predictive_analysis test_stability_analysis
```

Outputs include fold metrics, selection timing, checksums, predictions, plots and paired error comparisons. Original export details and feature-publication timestamps remain provisional. [Data card](DATA_CARD.md).
