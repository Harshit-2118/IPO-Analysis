# 2026 source and model verification

> **Later source audit (10 December 2026):** four of these 26 frozen evaluation notices qualify pre-rejection counts as considering only valid bids. Their historical facts and results remain unchanged with this caveat. The stricter challenger excludes them from evaluation, and separately excludes flagged development records from its fitting and calibration phases. See the [current audit and challenger](docs/challenger/README.md).

The frozen conservative Huber blend achieves **13.01 percentage points MAE** on 26 independently sourced 2026 IPOs, compared with **16.81** for the historical median and **11.01** for the annual booster. This is a retrospective transport evaluation on a document-availability sample. It does not establish full-year performance or prospective trading returns.

## Results

| Frozen model | MAE (pp) | RMSE (pp) | Direction accuracy |
| --- | ---: | ---: | ---: |
| Historical median | 16.81 | 22.60 | 46.2% |
| Annual booster | 11.01 | 14.00 | 50.0% |
| Conservative Huber blend | 13.01 | 18.45 | 65.4% |

The blend reduces MAE by 22.6% against the median. Its paired listing-date cluster bootstrap interval for MAE improvement is 0.50–6.78 pp. The booster's interval is −0.21–12.44 pp. These intervals use 5,000 resamples with seed 42 across 21 listing-date clusters. They do not remove selection bias or fully capture market dependence. Monthly samples contain only 1–7 observations and show uneven performance. Neither a universal stability claim nor model promotion follows from this sample.

The predeclared QIB-excluding-anchor sensitivity gives MAE 13.17 for the blend and 11.75 for the booster. The primary definition remains anchor-inclusive. Both scenarios use the same legacy training observations and frozen configurations.

[Metrics](docs/evaluation_2026/metrics.csv) · [Individual predictions](docs/evaluation_2026/predictions.csv) · [Monthly errors](docs/evaluation_2026/monthly_metrics.csv)

## Coverage and frozen design

Twenty-eight identities were registered: the first 20 NSE-listed mainboard identities in an [independent discovery repository](https://github.com/bebhuvan/ipo-performance-verification), plus eight later IPOs with primary allotment notices found during source research. Secondary data supplied discovery identities only. Official documents and price archives supply evaluated features and outcomes. Coverage runs January 19–November 27, 2026, with no included listings from June through September. This is neither a random sample nor a certified complete IPO universe.

Twenty-six records pass. Shree Ram Twistex is excluded because its published counts and ratios conflict: retail applied shares 80,299,440 divided by 1,060,000 reserved shares is approximately 75.75, while the notice prints 72.84. PNGS Reva's attempted primary document URL was unavailable and no summary table was reviewed. No price checks failed for the 26 accepted records. [Registered candidates](data/evaluation_2026/candidate_registry.json) · [Exclusions](data/evaluation_2026/exclusions.csv).

Algorithms come from main commit `7958a9463979d0f6d7e6c11b553920e045601bc8`. Features, exclusions and model hashes were committed before price extraction, ending at `c11a0457888c72a028e28b855fa2c690f4ccca5b`. One archive had already been downloaded as an access probe. This was historical collection after the listings, rather than a contemporaneously registered forecast. No 2026 outcome was used to fit parameters, select models or revise hyperparameters.

The runner fits on 743 eligible legacy records before the earliest cohort opening. Context uses up to 30 outcomes listed strictly before each IPO's opening, including earlier eligible 2026 cohort outcomes. Missing 2026 IPOs therefore also limit context coverage. The context cutoff is deliberately earlier than the final subscription prediction point.

## Provenance and feature timing

Every accepted record has an official NSE allotment-notice URL, SHA-256, table page, canonical share counts, observed HTTP Last-Modified value and conservative end-of-publication-day prediction timestamp. All 26 also match the recorded NSE securities master's ISIN, company identity and listing date. Official listing-day bhavcopies are matched uniquely by ISIN, equity instrument and EQ/BE series. Trade date must match listing date and the exchange reference price must equal the issue price. Gain is computed from issue price to official listing close.

All archive modification timestamps precede listing. The gate requires opening < Last-Modified ≤ end-of-publication-day < listing midnight in Asia/Kolkata. HTTP metadata and filenames were observed after the event. They support date-level availability but do not certify the exact first-ever public release or exclude every historical revision. [Publication audit](docs/evaluation_2026/publication_audit.csv) · [Original metadata](data/evaluation_2026/publication_metadata.json) · [Price archive manifest](data/evaluation_2026/price_sources.json).

The new contract uses gross bids before rejection, QIB including anchors, NII pooled by original reserved-share counts and total including reservations. Tables were extracted with pdfplumber, reconciled numerically and reviewed as rendered images. Canonical reviewed facts are committed; original copyrighted newspaper pages remain linked rather than redistributed. The counts support reproduction of ratios, while the reviewed transcription still requires human source inspection. Fractal, Sedemac and Sai Parenteral anchor counts come from separate paragraphs. Fractal's original category reservations plus anchors exceed its headline offered shares by 33,357; this discrepancy is retained. The 2% offer-amount check permits this difference and employee discounts. CMPDI's combined newspaper PDF includes another issuer's notice; its opening date was scoped to the CMPDI notice and corrected to March 20 before price extraction.

The original 2006–2025 exports remain untraceable. The owner recalls NSE or BSE, but original download links, collection settings and redistribution terms are unavailable. Two spot checks corroborate NSE open, close and reference prices for Hyundai and Unimech. Their legacy retail ratios instead match rounded **after-rejection** figures, differing from the new gross-bid contract. Complete six-feature semantic equivalence remains unverified. Consequently this measures transfer under a documented definition shift, rather than a perfectly harmonized new test set. [Legacy price checks](docs/provenance/legacy_price_spot_checks.csv) · [Subscription comparison](docs/provenance/legacy_subscription_semantics.csv) · [Audit notes](docs/provenance/provenance_audit.json).

## Reproduction

```bash
python -m pip install -r requirements-analysis.txt
python ipo_analysis_pipeline.py
python verify_2026_sources.py
python evaluate_2026.py
python -m unittest test_predictive_analysis test_stability_analysis test_2026_evaluation
```

These commands work offline from committed reviewed evidence. Outputs go to `OUTPUT/evaluation_2026`. Frozen feature hashes, model-code hashes and a canonical training fingerprint reject silent changes. To re-download original PDFs and ZIPs, compare hashes and re-extract price rows:

```bash
python verify_2026_sources.py --download-cache work/nse-sources
```

Network access and continued archive availability are required for that optional check. Changed snapshots fail verification. Resolving the remaining gaps requires tracing the legacy exports, harmonizing accepted/gross subscription definitions across years, expanding primary-source coverage and collecting predictions before future listings.
