# Primary-source expansion and calibrated uncertainty

> **Later source audit (10 December 2026):** the original frozen facts and results below are retained for audit history. The whole-document review identifies ambiguous valid-bid qualifiers in one original fitting record, six calibration records and four frozen evaluation records. The stricter challenger excludes all flagged identities from every phase. See the [current audit and challenger](../challenger/README.md).

V2.1 adds 62 reviewed NSE records and a separate model fitted and calibrated under one gross-bid definition. The app now contains 88 reviewed IPOs alongside the separate 747-row legacy track. This improves evidence quality and communicates uncertainty; it does not establish a complete dataset or better point accuracy than every earlier model.

## Fixed chronological design

[DESIGN.json](DESIGN.json) was committed before collecting the extension sources in commit `a3f7d69e674bb8a094fad4931fd70ee14d307706`. The periods had already been inspected in earlier project work. This is retrospective research, not a preregistered prospective trial or a genuinely unseen benchmark.

| Phase | Year | Accepted IPOs | Use |
| --- | --- | ---: | --- |
| Fit | 2024 | 23 | log1p, training-only StandardScaler, Ridge alpha=10 |
| Calibrate | 2025 | 39 | Absolute residuals from the fixed fitted model |
| Evaluate | 2026 | 26 | Report point error, coverage, width and misses only |

Identities are disjoint. Last fitting-label availability precedes the first calibration prediction cutoff, and last calibration-label availability precedes the first 2026 cutoff. Listing-day-end label availability is a conservative retrospective convention, not evidence of the first archive release. Outcome perturbation tests confirm that changing 2026 labels cannot change fitting or calibration. No 2026 result selects a model, radius or level in this extension.

The radius is calibration score number `ceil((n+1)*level)` in ascending order, giving ranks 32 and 36 for 80% and 90% with 39 calibration observations. An unavailable rank returns unbounded status instead of silently clamping it. Both levels were specified in advance. This follows [split-conformal regression](https://www.stat.berkeley.edu/~ryantibs/papers/conformal-jasa.pdf); marginal coverage theory requires exchangeability, which is not established across IPO years. [Conformal prediction guidance](https://arxiv.org/abs/2107.07511) explains why shift and dependence matter. These intervals describe listing-gain outcomes, not confidence intervals for coefficients or trading returns.

## Measured results

The fixed 26-record 2026 cohort produces:

| Model | MAE (pp) | Nominal | Covered | Mean width (pp) |
| --- | ---: | ---: | ---: | ---: |
| Verified Ridge | 13.41 | 80% | 22/26 · 84.6% | 61.19 |
| Verified Ridge | 13.41 | 90% | 23/26 · 88.5% | 64.57 |
| 2024 training median | 26.02 | 80% | 15/26 · 57.7% | 56.33 |
| 2024 training median | 26.02 | 90% | 18/26 · 69.2% | 63.39 |

The 90% radius is **32.29 percentage points**. Intervals are wide, and three outcomes fall outside the 90% band. The empirical coverage's approximate independent-observation Wilson 95% range is **71.0–96.0%**; shared market conditions make independence questionable. [report.json](report.json) contains all predictions, misses, observed monthly sample sizes, range-extrapolation flags and interval scores. [calibration_scores.json](calibration_scores.json) exposes every calibration residual.

The earlier legacy-trained Huber and booster have MAEs of 13.01 and 11.01 pp on the same 2026 cohort. Their training sample and partly unresolved subscription definitions differ. The verified Ridge is not promoted as the point-accuracy winner. Its intervals are never attached to those other models. Its training-median baseline also differs from the earlier legacy-median baseline (16.81 pp).

## Data provenance and unresolved gaps

The extension starts with the last 40 chronological legacy records from 2024 and first 60 from 2025. Thirteen fail unique exact normalized name/date matching to the cached official NSE securities master. Of 87 remaining candidates, 84 notices were retrieved; 62 pass the identity, source structure, gross-count, pricing, timing and listing-price checks. The other 25 have explicit source/timing/structure exclusion reasons. Together with the original 26 accepted of 28 registered 2026 candidates, this is **88 accepted of 128 candidates**. Candidate registration does not establish a population denominator.

Canonical evidence is in [data/verified_extension](../../data/verified_extension):

- `features.csv`, `subscription_counts.csv` and `outcomes.csv` preserve derived inputs and original share denominators. QIB includes anchors, NII pools original reserved counts, and all ratios use gross bids before rejection.
- `publication_metadata.json` records official URLs, retrieval observations, HTTP Last-Modified and ETag metadata. Source SHA-256 and distinct pricing/amount/subscription page locators are retained. All 62 accepted subscription tables were rendered and visually reviewed; numerical reconciliation is audited offline.
- `price_sources.json` records the official listing-day archives. ISIN, instrument/series, trade date and issue-reference price are checked against the official bhavcopy rows. Original source PDFs and ZIPs are linked, not redistributed.
- `candidate_registry.json`, `identity_exclusions.json` and `exclusions.csv` retain missingness decisions. Ambiguous or contradictory source tables are excluded rather than forced into a ratio.
- `legacy_reconciliation.csv` exposes differences from old CSV values without replacing them or declaring definitions equivalent.
- `listing_reference_coverage.csv` lists 739 current NSE securities with listing dates in 2024–2026. A current securities master includes listings that are not necessarily IPOs and omits delisted securities; it is a screening reference, not a complete IPO universe.
- `manifest.json` binds the canonical files to hashes and records completed review. Changed source snapshots fail verification; they are not silently refreshed.

The original 2006–2025 export provenance remains unverified. The owner recalls NSE or BSE, but original collection notes are unavailable. Current archive metadata supports pre-listing dates for accepted notices, not exact first publication or contemporaneous capture. The 2026 cohort still lacks June–September coverage. Small source-availability samples and market shift limit generalization. A future independently timestamped prospective cohort remains necessary.

## Reproduce

```bash
python -m pip install -r requirements-analysis.txt
python ipo_analysis_pipeline.py
python -m ipo_platform.verify_extension
python -m ipo_platform.build
python -m unittest discover
node scripts/test-model.mjs
python -m ipo_platform.cli serve
```

Builds audit committed canonical facts without network or PDF dependencies. They reproduce both the older model artifact and `platform_data/verified_model.json`. The latter binds its calibration to the fitted artifact hash. Complete inputs are required; out-of-development-range scenarios are flagged, not represented as validated extrapolations. Python/API/browser parity covers all 26 point estimates and both interval levels.

Optional source re-verification downloads only recorded official NSE URLs and rejects changed bytes:

```bash
python -m ipo_platform.verify_extension --source-cache work/extension-cache
python -m pip install -r requirements-sources.txt
python -m ipo_platform.verify_extension --source-cache work/extension-cache --reextract
```

The re-extractor compares features and page locators and never overwrites reviewed canonical facts. Changed document layouts require maintainer review and a new evidence revision. Source collection is not automated candidate discovery.

The default CLI/API uses the verified calibrated artifact; API `level` accepts `0.8` or `0.9`, default `0.9`. Optional `asof` rejects a fitting/calibration history unavailable at that instant. Browser scenarios are explicitly hypothetical, including when an example belonged to fitting or calibration. To reproduce the older Huber API, pass `--model platform_data/model.json` before `serve`. The prospective ledger checks both fitting and calibration cutoffs, requires contemporaneous source captures and experimental opt-in, and preserves intervals with a forecast. No prospective forecast has been fabricated.
