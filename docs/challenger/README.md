# Expanded evidence and retrospective challenger

The v2.4 revision contains **258 reviewed IPOs** across 2023–2026. It adds 91 historical source records and recovers seven of the remaining twelve 2026 exclusions. Five of the original twelve exclusions remain unresolved. A subsequent uniform definition audit flags seventeen older reviewed records; the stricter challenger excludes them from every phase, leaving 241 eligible records. Earlier frozen data and results remain intact with explicit caveats. The registered prospective Ridge artifact, its original 23 training/39 calibration records and original 26-record evaluation remain unchanged.

## Design and chronological separation

[DESIGN.json](DESIGN.json) was published in [commit 42abcbb](https://github.com/Harshit-2118/IPO-Analysis/commit/42abcbb27d9ca126d52b7e1e8caffc608801aa8c) before collecting the expanded source cohort and evaluating the challenger. This is a retrospective design: 2026 outcomes had already been inspected in earlier project versions. It is not a prospective preregistration or an untouched test-year claim.

| Phase | Period | Records | Role |
| --- | --- | ---: | --- |
| Fitting | 2023–2024 | 81 | 34 additional 2023 + 25 additional 2024 + 22 eligible original records |
| Model selection | Quarterly origins during 2024 | 3 eligible folds | Q1: 34/14 train/validation; Q2: 48/6; Q4: 58/23 |
| Calibration | 2025 | 65 | 33 eligible original + 32 additional; absolute residual split conformal |
| Retrospective evaluation | 2026 | 95 | 22 eligible original + 73 eligible coverage records |

Q3 has only three validation records and is skipped under the fixed minimum-five rule. Training requires at least thirty outcomes available strictly before each quarter's cutoff. Historical outcome availability uses the conservative end-of-listing-day convention. Features use pre-listing archive dates; these are reconstructed availability bounds, not first-release certificates.

The six fixed candidates are training median, log1p/scaled Ridge with alpha 1, 10 or 100, log1p/scaled Huber, and a shallow absolute-error histogram booster. Scaling is trained inside each fold. Selection minimizes equal-quarter MAE relative to the fold's training-median MAE, with a predeclared simplicity preference within 1%. At least three eligible folds are required; otherwise fixed Ridge alpha 10 is the fallback. Calibration and 2026 labels cannot affect this selection. All candidate/fold results are retained in [report.json](report.json).

**Huber is selected** with mean relative validation MAE **0.783**, versus 0.907 for Ridge alpha 10, 0.921 for Ridge alpha 1, 0.908 for Ridge alpha 100, 1.008 for the booster and 1.000 for the baseline. It does not win every individual quarter.

## Measured tradeoffs

| Same retrospective 2026 sample | MAE · pp | RMSE · pp | Direction accuracy | 90% nominal coverage | Mean interval width · pp |
| --- | ---: | ---: | ---: | ---: | ---: |
| Expanded-training median | 20.03 | 26.29 | 70.5% | — | — |
| Frozen registered Ridge | 16.10 | 20.48 | 77.9% | 83/95 · 87.4% | 64.57 |
| Research challenger Huber | 14.97 | 19.33 | 77.9% | 79/95 · 83.2% | 56.05 |

The challenger reduces MAE by **25.3% versus its training-median baseline** and by **1.13 pp versus the frozen Ridge**. A paired bootstrap of listing-date clusters (5,000 resamples, seed 42) puts the Ridge-to-challenger MAE improvement at **−0.68 to 2.99 pp** (95% interval). It includes zero: this is not conclusive evidence of superiority. Monthly performance is fully reported, including months where the baseline is better. Direction accuracy is equal on this sample. The challenger has lower 90% coverage than the registered model, with narrower intervals. Its 80% band covers 75/95 (78.9%) with 45.82 pp mean width. The 90% undercoverage is material and is not repaired using evaluation labels.

No 2026 model or hyperparameter selection, recalibration, hidden interval widening or promotion occurs. The calculator and prospective ledger continue using the frozen registered artifact. The separate [research artifact](../../platform_data/challenger.json) contains Huber preprocessing, coefficients, fingerprints and calibration radii; no executable pickle is distributed.

## Source cohort and remaining provenance gaps

[data/verified_training](../../data/verified_training) records every one of 313 candidates: **91 accepted and 222 excluded**. Discovery uses the current NSE securities master: all 2023–2024 identities not already reviewed, excluding explicit SME/FPO classifications, plus confirmed 2025 Main Board IPO advertisements. An older unmatched candidate is included only when its primary basis notice explicitly establishes mainboard IPO status. No inclusion rule uses listing gains.

Accepted sources contain 34 IPOs from 2023, 25 from 2024 and 32 from 2025. Each passes official identity/date matching, gross share-count reconciliation, printed-ratio checks, final amount reconciliation, pre-listing archive metadata and exact listing-day bhavcopy identity/reference-price checks. Historical bhavcopy schema support covers the pre-UDiFF archives. Source SHA-256, metadata, page locators, classification evidence and price archive hashes are retained. The manifest binds all canonical files and the completed rendered-table review receipt.

Of 104 extractable, price-matched candidates, **thirteen** are rejected during the full source audit: ORKLAINDIA allocates more anchor shares than its paragraph reports as demanded; LENSKART, PWL, EXICOM, TBOTEK, DEEDEV, URBANCO, SAATVIKGL, CANHLIFE, STUDDS, PINELABS, TENNIND and PARKHOSPS qualify pre-rejection summaries as considering only valid bids. A parser success or table crop alone is insufficient. Whole-document text checks complement rendered-table review. Review was performed by one reviewer, without an independent second transcription.

The same phrase audit was applied to **every** reviewed source in all four cohorts, bound to the canonical feature hashes in [data/definition_review](../../data/definition_review). It flags DIFFNKG in original fitting data; SAMBHV, SMARTWORKS, CPPLUS, GEMAROMA, MEIL and VIKRAN in original calibration; BHARATCOAL, GAUDIUMIVF, GSPCROP and AEROPLANE in frozen evaluation; ORIENTCABL, SHIPROCKET, ARDEE, JNPR, CMRGREEN and PARASHLTH in earlier coverage data. These seventeen older records remain visible with caveats for audit history, while the challenger excludes them from fitting, calibration and evaluation. The 105-record historical coverage metrics therefore use a different cohort from the 95-record challenger comparison. The registered model was originally fitted/calibrated before these concerns were identified; its comparison is a frozen historical reference with those development-data caveats, not a claim of flawless training semantics.

The phrase is an ambiguity flag, not proof that each reported count is erroneous. Exclusion is deliberately conservative. Absence of the phrase is not a complete independent semantic audit. Decisions depend on source wording rather than gains, model error or which candidate benefits.

Current-master survivor selection, unavailable archives and classification gaps limit representativeness. This is not the full Indian IPO population; BSE-only IPOs are outside the study. Original-export provenance for all 747 legacy records remains unverified even though **145** now have an independently reconstructed primary comparison. Reconstructed gross counts are not silently substituted into legacy data. Exact historical first publication remains unproven. [Current 2026 exclusions and recovery evidence](../coverage/README.md).

## Reproduce

```bash
python -m pip install -r requirements-analysis.txt
python ipo_analysis_pipeline.py
python -m ipo_platform.challenger
python -m ipo_platform.build
python -m unittest discover
node scripts/test-model.mjs
python -m ipo_platform.cli serve
```

Open `http://127.0.0.1:8765/#/challenger`. Canonical audits and model rebuilding run offline. Downloads and original PDFs/ZIPs are not committed. When the original ignored cache is available, `python scripts/assemble_training.py --cache work/v4-source --output work/training-replay` re-extracts official price rows and checks the existing review receipt. New hashes require new explicit source review; the assembler cannot automatically certify unseen sources.

Tests bind definition flags to the full source inventory and verify they are excluded from every challenger phase. Tests perturb 2026 labels to verify identical model selection, fitted parameters, predictions and calibration; perturb 2025 labels to verify that only calibration changes; reject outcomes crossing phase cutoffs; check each quarterly cutoff; and reject changed source receipts and incorrect historical price identities/dates/reference prices. GitHub Actions runs these checks alongside the existing prospective protocol and browser/Python parity checks.
