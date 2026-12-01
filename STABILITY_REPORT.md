# Model stability across IPO years

This study asks whether recent realized IPO gains and conservative predictions reduce sensitivity to changing conditions. The raw research sample contains 747 cleaned records. Four date exceptions are excluded from modeling, leaving 743 eligible records.

![Yearly relative errors](docs/stability/yearly_stability.svg)

## Information timing

Each IPO's recent-gain baseline is the median of up to 30 earlier IPO outcomes listed strictly before its opening date. Outcomes from the same day and later days are excluded. As earlier IPOs list during an evaluation year, their outcomes may update the context of subsequent IPOs. This is a prequential experiment with incoming historical outcomes, rather than a single forecast of an entire year.

Model parameters are refitted once per year. Training outcomes precede the earliest opening in that evaluation year. The use of the opening date is conservative relative to the intended prediction point after final subscription publication. Feature publication timestamps remain unavailable.

For model selection, only earlier-year validation predictions whose outcomes were already available before the current cutoff are scored. This also excludes late-December outcomes when the earliest test opening falls in December. Selection logs record the latest included outcome and sample count.

## Candidate and selection comparisons

Six fixed candidates include historical and recent medians, an annual absolute-error booster, context-centered Huber and boosting models, and a conservative blend. Centered models learn gain minus contemporaneous recent median, and add the prediction-time median back. The conservative candidate averages the centered Huber estimate and recent median with fixed 50/50 weights.

Two selection rules use at least three earlier validation years. One minimizes average yearly MAE relative to the historical-median baseline, giving years equal weight. The other minimizes the worst earlier-year relative MAE, using the average as a tie-breaker. Both selection policies are retained in the results. The worst-year policy was added as an exploratory stability comparison after the initial average-loss run.

Candidate predictions begin in 2016. The outer comparison spans 2019–2025 and 394 IPOs. All these years have already been inspected during project development. Results are retrospective research and do not constitute a new independent test.

## Stability and average accuracy

Relative MAE below one beats the historical median for that year. The worst relative MAE measures the largest yearly ratio. Pooled MAE weights IPOs equally, while macro relative MAE weights years equally.

| Candidate or policy | Pooled MAE | Mean yearly relative MAE | Worst yearly relative MAE | Worst absolute yearly MAE |
| --- | --- | --- | --- | --- |
| historical_median | 24.293 | 1.000 | 1.000 | 41.442 |
| annual_booster | 20.374 | 0.811 | 1.328 | 29.973 |
| recent_median | 24.261 | 1.012 | 1.100 | 40.743 |
| centered_huber | 21.377 | 0.842 | 1.162 | 28.233 |
| centered_booster | 22.367 | 0.872 | 1.322 | 27.565 |
| conservative_huber | 20.856 | 0.848 | 0.931 | 32.796 |
| walk_forward_selection | 20.374 | 0.811 | 1.328 | 29.973 |
| walk_forward_minimax | 20.374 | 0.811 | 1.328 | 29.973 |

The conservative blend has lower error than the median baseline in all seven evaluated years. Its worst relative MAE is 0.931, compared with 1.328 for the annual booster. The booster has lower pooled MAE, and both chronological selection policies choose it in every outer year. The blend's observed stability is a candidate result, not a choice independently validated for deployment.

Worst absolute yearly MAE is 32.796 for the blend and 29.973 for the booster. The blend improves consistency relative to the yearly baseline while retaining substantial absolute error in high-gain years.

| Year | Candidate | IPOs | MAE | Relative MAE |
| --- | --- | --- | --- | --- |
| 2019 | historical_median | 17 | 21.254 | 1.000 |
| 2019 | annual_booster | 17 | 13.207 | 0.621 |
| 2019 | conservative_huber | 17 | 16.769 | 0.789 |
| 2020 | historical_median | 16 | 41.442 | 1.000 |
| 2020 | annual_booster | 16 | 29.973 | 0.723 |
| 2020 | conservative_huber | 16 | 32.796 | 0.791 |
| 2021 | historical_median | 66 | 33.262 | 1.000 |
| 2021 | annual_booster | 66 | 24.292 | 0.730 |
| 2021 | conservative_huber | 66 | 28.373 | 0.853 |
| 2022 | historical_median | 39 | 16.074 | 1.000 |
| 2022 | annual_booster | 39 | 12.395 | 0.771 |
| 2022 | conservative_huber | 39 | 14.143 | 0.880 |
| 2023 | historical_median | 60 | 25.914 | 1.000 |
| 2023 | annual_booster | 60 | 17.957 | 0.693 |
| 2023 | conservative_huber | 60 | 21.869 | 0.844 |
| 2024 | historical_median | 93 | 28.577 | 1.000 |
| 2024 | annual_booster | 93 | 23.123 | 0.809 |
| 2024 | conservative_huber | 93 | 24.340 | 0.852 |
| 2025 | historical_median | 103 | 14.684 | 1.000 |
| 2025 | annual_booster | 103 | 19.501 | 1.328 |
| 2025 | conservative_huber | 103 | 13.666 | 0.931 |

In 2025, the blend's MAE is 13.666 versus 14.684 for the median and 19.501 for the annual booster. The stronger historical result comes with a cost in the earlier high-gain years. The design, context window and blend weight were not grid-searched, and future observations are needed to assess durability.

## Reproduce and audit

```bash
python ipo_analysis_pipeline.py
python data_audit.py
python stability_analysis.py
python -m unittest test_predictive_analysis test_stability_analysis
```

Use the pinned analysis requirements and Python 3.11. Outputs under OUTPUT/stability contain predictions, context dates and counts, yearly errors, selection rankings, selection cutoffs, input checksum and plots. Eight tests cover input conflicts, implausible dates, strict chronology, context timing, validation availability and selection independence from unavailable labels.

## Remaining evidence gaps

The new date audit flags three unusually long gaps and the earlier reversed date. All supplied gain percentages agree with issue-to-close calculations within 0.05 percentage points. A broader unique-name comparison to NSE's current securities master finds 544 matching dates, 26 date differences and 177 unmatched names. Current relistings, changed names and exchange coverage can affect those comparisons, so the differences remain review flags.

Original export provenance, historical publication timestamps and completeness remain unresolved. A new, timestamped evaluation period with pre-recorded predictions is needed before claiming prospective stability. A CV rating cannot substitute for that evidence.

[Data card](DATA_CARD.md) · [Selection audit](docs/stability/selections.csv) · [Predictions](docs/stability/predictions.csv)
