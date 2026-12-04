# IPO Atlas v2 product requirements

Approved implementation brief. The first-release status is tracked separately in [RELEASE.md](RELEASE.md).

Yes. I’d make v2 an **IPO Research & Forecasting Platform**: a polished application where someone can explore IPOs, inspect predictions, trace every input to its source, and see how the models perform over time.

That would give you a much stronger CV story: **“I built and evaluated a complete forecasting system, including data collection, publication-time controls, model comparisons, deployment and monitoring.”**

A 10/10 portfolio project needs convincing evidence, a usable product and clear technical ownership. A higher model score alone won’t establish that.

Here is the PRD I would use, assuming you’re targeting entry-level data science or ML engineering roles.

**1. Product vision**

Build a public, reproducible platform for studying Indian mainboard IPOs and estimating listing-day gains using information available before listing.

The product must answer four questions:

1. What does the model estimate?
2. How uncertain is that estimate?
3. What information was available when it was produced?
4. How has this forecasting approach performed against simple alternatives?

The main audience is a recruiter or interviewer who should understand the project in two minutes, then be able to inspect its technical depth.

**2. Starting point and problems to solve**

Your current repository already provides a useful foundation. The gaps documented in the [2026 evaluation](https://github.com/Harshit-2118/IPO-Analysis/blob/main/EVALUATION_2026.md) should drive v2.

| Current position | V2 requirement |
|---|---|
| Substantial historical dataset with uncertain original provenance | Build a separately versioned, primary-source dataset |
| Legacy and new subscription definitions differ | Establish a consistent feature contract |
| Independent evaluation contains 26 IPOs with coverage gaps | Maintain an explicit universe and coverage ledger |
| Publication timing relies partly on retrospective metadata | Capture documents and predictions contemporaneously |
| Results are primarily reports and scripts | Deliver an interactive application |
| Point predictions have limited uncertainty information | Evaluate and display prediction intervals |
| CI reproduces analysis | Extend checks through inference and deployed application health |

**The existing 2026 results must remain historical evidence. Once we use them to design v2, they become development evidence for v2.**

**3. Core user journeys**

| User | Journey | Successful outcome |
|---|---|---|
| Recruiter | Opens the project and explores one IPO | Understands the problem, result and engineering contribution quickly |
| Analyst | Filters IPOs by year, sector and subscription | Finds patterns with visible sample sizes and coverage limitations |
| Researcher | Opens a prediction and its evidence | Can reconstruct the inputs, model version and prediction timestamp |
| Interviewer | Reviews the benchmark and reproduces a run | Can verify the validation design and baseline comparisons |
| Maintainer | Reviews a newly collected IPO | Can approve, reject or correct a record without losing its history |

**4. Release scope and priorities**

| Priority | Capability |
|---|---|
| P0 — required | Verified data contract, coverage ledger, reproducible benchmarks, inference pipeline, historical explorer, evidence pages, deployment |
| P1 — differentiators | Prospective prediction ledger, uncertainty intervals, model explanations, monitoring |
| P2 — optional | Additional prediction horizons, sector models, document-assisted extraction, richer fundamentals |

The first release should have a small number of excellent workflows. Authentication, portfolio management, brokerage integration and a conversational chatbot would stay outside this scope.

**5. Data requirements**

This is the highest-priority workstream.

Every modeled value should carry:

- IPO identity and ISIN.
- Source URL and document fingerprint.
- Document page or table reference.
- Value, unit and exact definition.
- Retrieval timestamp.
- Publication timestamp and the evidence supporting it.
- Extraction method and review status.
- Revision history.

Keep separate fields for **when a value was published**, **when we observed it**, and **when it applies**. An archive modification timestamp must retain its actual evidential status.

The subscription contract must distinguish:

- Gross bids from accepted bids.
- QIB including anchors from QIB excluding anchors.
- Original reservations from allocations after spillovers.
- Employee and shareholder reservations.
- Original offer size from subsequent changes.

Never silently combine these definitions into one feature.

Maintain two dataset tracks:

- **Legacy research dataset:** preserved with its current caveats.
- **Verified v2 dataset:** consistent definitions and sufficient source evidence for the specific experiment.

If a legacy record cannot be reconciled, it remains useful for exploration but is excluded from experiments requiring verified semantics.

**Acceptance criteria**

- Every training and evaluation record has a stable identity and recorded feature definitions.
- Missing timing evidence produces an explicit status.
- Conflicting records enter a review queue.
- Corrections preserve the previous value and its source.
- Coverage is reported against a documented eligible IPO universe.
- Every exclusion has a reason.
- Repeated ingestion of the same source does not create duplicates.

Avoid promising a particular dataset size before establishing how much reliable evidence is available.

**6. Prediction contract**

Define one primary forecasting task for the first release:

> Estimate issue-price-to-listing-close percentage change after final pricing and the required subscription information are available, before listing-day trading begins.

This timing matters. A forecast produced after subscription closes cannot demonstrate usefulness for an application decision made earlier.

Each prediction should record:

| Field | Purpose |
|---|---|
| Prediction ID and IPO ID | Stable reference |
| Prediction timestamp | Establishes when it was generated |
| Input snapshot ID | Reconstructs the exact available information |
| Model and training dataset versions | Identifies the forecasting system |
| Point estimate | Central prediction |
| Prediction interval, when validated | Communicates uncertainty |
| Baseline estimate | Provides a simple comparison |
| Eligibility and quality status | Explains whether forecasting was supported |

The system should decline to issue an official forecast when required evidence is unavailable. A clearly labelled experimental estimate can be a separate feature.

**7. Model development and validation**

Retain the current median, booster and conservative blend as reference implementations.

Then run a bounded research programme:

| Experiment | Question |
|---|---|
| Consistently defined features | How much error comes from inconsistent inputs? |
| Recent-history baselines | Does recent IPO behaviour outperform long-term history? |
| Regularized robust regression | Can a simpler model generalize reliably? |
| Gradient boosting | Do nonlinear relationships improve forecasting? |
| Recency weighting | Does reducing the influence of older observations help? |
| Restricted blending | Can a combination improve performance across periods? |
| Feature-group ablations | Which information contributes measurable value? |

Add fundamentals and market-context features only when their availability can be established. Candidate groups include offer structure, valuation, financial performance, issue size relative to the issuer, and market conditions before the prediction timestamp.

Every new feature group must justify its collection cost through an ablation study.

**Validation requirements**

- Use chronological outer evaluation periods.
- Tune models only within earlier development periods.
- Fit preprocessing exclusively on training observations.
- Require training labels to have been available before the relevant decision cutoff.
- Recreate market context from information available at each prediction timestamp.
- Separate model selection, interval calibration and final evaluation.
- Record all attempted experiments, including unsuccessful ones.

Report MAE, RMSE, median absolute error, errors across periods and the distribution of large misses. Direction accuracy can remain secondary.

For each period, show the sample size and baseline performance. A single pooled score must not conceal deterioration in particular years.

**Model promotion rule**

Write the rule before the next evaluation. An example target is:

> Seek at least a 10% relative MAE reduction against the strongest predeclared baseline, subject to a predeclared deterioration limit across evaluation periods.

That is a research target, not a promised result. Report paired uncertainty and sample limitations. If the evidence is insufficient, retain the incumbent model and document the finding.

A well-supported decision to retain a simple baseline is valuable engineering evidence.

**8. Uncertainty and explanations**

The forecast page should present an estimate together with the uncertainty and data quality behind it.

For prediction intervals:

- Evaluate empirical coverage and interval width.
- Show performance across chronological periods.
- Compare against a simple historical interval baseline.
- Document calibration sample size.
- Make clear that calibration can deteriorate as market conditions change.

For explanations:

- Show influential feature groups.
- Explain the direction of their contribution.
- Distinguish model attribution from causal explanation.
- Provide a comparison with the historical baseline.

A scenario explorer may allow users to change subscription inputs, but it must label those outputs as hypothetical model responses.

**9. Application requirements**

I would build five focused screens.

| Screen | Main content |
|---|---|
| Overview | Research question, dataset coverage, benchmark results, latest update |
| IPO explorer | Search, filters, distributions and issuer comparisons |
| IPO detail | Offer facts, prediction, uncertainty, baseline and source evidence |
| Model evaluation | Chronological results, large errors, ablations and limitations |
| Forecast ledger | Timestamped forecasts, pending outcomes and scored results |

The interface should work on mobile and make methodology easy to reach. Charts need sample sizes, units and useful tooltips.

**Demo acceptance criterion:** a new visitor can open an IPO, inspect its forecast, find the supporting source and compare model performance within two minutes.

**10. Prospective evaluation**

This is the strongest potential differentiator.

Before upcoming eligible IPOs list, the system should:

1. Capture and validate the available inputs.
2. Generate a forecast with the frozen model.
3. Publish its timestamp, input fingerprint and model version.
4. Preserve the original prediction.
5. Attach the realized outcome after listing.
6. Update the performance report without rewriting history.

Record eligible IPOs that received no prediction, with reasons. Otherwise, the ledger could conceal selective coverage.

Use a fixed future evaluation window chosen before collection begins. Do not stop early because the results look favourable. A small initial cohort should be presented as an early monitoring sample.

V2 can launch before this evaluation finishes. Its prospective evidence will accumulate over subsequent months.

**11. Engineering and operations**

Use a modular application with clear boundaries:

`Sources → reviewed observations → versioned features → training/evaluation → model artifact → inference → application`

The initial architecture can stay compact. Separate services should be introduced only when operational needs justify them.

Required engineering capabilities:

- Versioned data schemas and transformations.
- Saved model artifacts containing preprocessing.
- Shared feature definitions for training and inference.
- Structured logs and actionable ingestion failures.
- Source-change detection.
- Reproducible environments.
- Automated checks for data joins, timing and leakage.
- Deployment health checks and rollback to a previous model.
- Monitoring for missing inputs, coverage and forecast error.

**Acceptance criteria**

- A fresh environment reproduces the documented benchmark.
- A saved artifact reproduces its recorded predictions within stated numerical tolerances.
- Online and batch inference agree on the same input snapshot.
- The application displays its model and data versions.
- Broken ingestion is visible rather than silently reducing coverage.
- CI runs without requiring live exchange access.

**12. Portfolio deliverables**

The release should include:

- A working public demo.
- A concise README with screenshots and measured results.
- Architecture diagram and data dictionary.
- Dataset and model cards.
- Experiment registry with failed approaches.
- Reproduction instructions.
- A short technical case study.
- A two-minute walkthrough video.
- CV bullets supported by actual measurements.

The case study should explain one difficult decision in depth—for example, discovering inconsistent subscription definitions and redesigning the data contract around it.

Your ability to explain that decision will matter more than the number of tools listed.

**13. Suggested delivery sequence**

| Phase | Deliverable | Exit condition |
|---|---|---|
| 1 | V2 specification and data contract | Forecast timing, eligible universe and definitions are fixed |
| 2 | Verified dataset and review workflow | Source lineage and coverage checks pass |
| 3 | Benchmark and uncertainty research | Reproducible comparisons and promotion decision are recorded |
| 4 | Application and inference | Core user journeys work end to end |
| 5 | Deployment and monitoring | Public demo and automated checks pass |
| 6 | Prospective ledger | Future forecasts are recorded before outcomes |

A reasonable planning allowance is **six to eight weeks of focused part-time work**, with source reconciliation as the largest uncertainty. Prospective evidence takes additional calendar time.

**14. What would justify the “10/10” ambition**

I would assess the finished project against these gates:

| Dimension | Evidence expected |
|---|---|
| Data credibility | Consistent definitions, inspectable provenance and honest coverage |
| Scientific quality | Chronological evaluation, strong baselines and uncertainty |
| Engineering | Reproducible training, reliable inference and passing CI |
| Product quality | Clear, fast and usable public demonstration |
| Real-world evidence | Forecasts recorded before outcomes, including misses |
| Ownership | You can explain the implementation, failures and tradeoffs |

**My priority would be to fix the feature contract first, build the application second, and start the prospective ledger as soon as those foundations are reliable.** That combination gives v2 a stronger chance of becoming an exceptional CV project than adding more algorithms to the existing dataset.