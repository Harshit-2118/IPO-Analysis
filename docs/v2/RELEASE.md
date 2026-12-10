# IPO Atlas v2.4 — expanded evidence and retrospective challenger

This release turns the existing research into a working, inspectable application. It is not completion of every research objective in the [PRD](PRD.md). The application contains real repository evidence, a saved research model and an operational local ledger. It adds chronologically calibrated research intervals; it does not invent prospective forecasts or certified source histories. [See the full uncertainty design and measured coverage](../uncertainty/README.md).

## Run locally

Use Python 3.11 and the pinned analysis requirements. Node 22+ runs the dependency-free browser parity checks.

```bash
python -m venv .venv
python -m pip install -r requirements-analysis.txt
python ipo_analysis_pipeline.py
python -m ipo_platform.build
python -m unittest discover
node scripts/test-model.mjs
python -m ipo_platform.cli serve
```

Open `http://127.0.0.1:8765`. The app can also be served by any static server from `web/`; only the optional local Python API requires the CLI server. The hosted demo serves a read-only generated snapshot, not a persistent Python service.

The v2.4 revision adds 91 reviewed historical IPOs, recovers seven further 2026 exclusions and introduces a research challenger with 2024 quarterly selection, 2025 calibration and retrospective 2026 evaluation. Seventeen older records have later-identified definition caveats and are excluded from the challenger. Its final split is 81 fitting / 65 calibration / 95 evaluation records. The registered prospective artifact remains unchanged. [Measured tradeoffs and reproduction](../challenger/README.md).

## Implemented

| Capability | Behavior |
| --- | --- |
| Research overview | Historical yearly medians, verified sample coverage, baseline comparisons |
| IPO explorer | Search by company/symbol/ISIN, evidence/year filters, sorting, pagination and CSV export |
| IPO detail | Historical estimates and outcomes, exact input snapshot, official source links, source fingerprints, category counts and timing evidence |
| Model evaluation | Separate legacy and 2026 comparisons, stability chart, uncertainty limitations, QIB sensitivity and verified-only development experiment |
| Scenario calculator | Frozen portable Huber model, fixed historical context, model arithmetic contributions, explicit research status |
| Data contract | Versioned gross-bid definitions, units, source pages/hashes, review status and separate observed/published times |
| Reviewed warehouse | Append-only reviewed snapshots, explicit revision predecessors and candidate eligibility decisions |
| Prospective ledger | System timestamps, historical-input rejection, reviewed-snapshot/source-capture checks, experimental opt-in, immutable outcomes and hash-chain export |
| Monitoring | Local ledger integrity, missing forecasts among registered candidates, resolved forecast error |
| Research API | Health, filtered records, validated inference, rejection of official inference from the research artifact |

## Research boundaries

The 747 legacy records and 258 primary-source-reviewed records remain separate. Four implausible legacy date rows are excluded from modeling. Original export provenance and full legacy subscription semantics remain unresolved. Historical archive Last-Modified metadata is not relabelled as contemporaneous observation.

The older artifact retains the legacy-trained conservative Huber blend as a **research-only** reference. The default CLI/API and scenario calculator now use a separate verified Ridge artifact with 2025 split calibration; it also remains research-only. It reproduces the 26 recorded estimates. The portable JSON includes preprocessing, missing-value indicators, scaling and coefficients. Python, HTTP and browser inference are checked for agreement. It cannot issue official forecasts. No unsafe executable model pickle is distributed.

The verified-only experiment uses the consistent gross-bid contract, at least ten training outcomes available before each opening, log1p features and fixed Ridge alpha=10. It scores 14 records and skips 12. MAE is approximately 13.29 pp for regression, 14.05 pp for the available-history median and 14.31 pp for a recent-ten-outcome median. The cohort was already inspected, so these are exploratory development results. They are not comparable directly with the frozen 26-record headline scores, and no model is promoted.

The expanded primary-source cohort supplies 23 fitting and 39 calibration records. The 90% nominal interval covers 23 of 26 evaluation outcomes with 64.57 pp mean width; the 80% interval covers 22 of 26 with 61.19 pp width. Chronological shift can invalidate nominal coverage guarantees. Candidate discovery is not a complete IPO universe. Future market outcomes cannot be obtained early to complete prospective validation.

## Ledger workflow

All write operations are local CLI operations. The hosted app has no public write endpoint. Original PDF pages stay in the local source cache and are linked in the app.

1. Register every discovered candidate, including exclusions and missed forecasts.
2. Capture the official PDF while it is available before listing.
3. Create a snapshot under `platform_data/contract.json`, using the captured source hash and observation timestamp. Review the values against the document.
4. Append a reviewed snapshot with a substantive note. A correction must name the previous snapshot hash and increment its revision.
5. Record an experimental forecast within five minutes of the snapshot's as-of point and before listing. The model's training cutoff must precede that point. Features must reference a source-capture event in the ledger.
6. Independently publish the ledger export before listing to obtain external timestamp evidence. A local SQLite hash chain alone is not such evidence.
7. After listing-day close, attach a reviewed official close and its ISIN/date/hash.
8. Rebuild with `--ledger` and redeploy the read-only snapshot.

```bash
python -m ipo_platform.cli candidate --db work/atlas.sqlite --isin ISIN --company "Company" --listing-date YYYY-MM-DD --decision pending --reason "Primary source review is pending"
python -m ipo_platform.cli capture-source --db work/atlas.sqlite --url OFFICIAL_PDF_URL
python -m ipo_platform.cli review-snapshot --db work/atlas.sqlite --input snapshot.json --note "Reviewed pricing, category counts and timing against source"
python -m ipo_platform.cli forecast --db work/atlas.sqlite --snapshot snapshot.json --context STRICTLY_LAGGED_MEDIAN --experimental
python -m ipo_platform.cli ledger-export --db work/atlas.sqlite
python -m ipo_platform.cli monitor --db work/atlas.sqlite
python -m ipo_platform.cli outcome --db work/atlas.sqlite --forecast-id EVENT_HASH --close CLOSE_PRICE --source outcome-source.json
python -m ipo_platform.build --ledger work/atlas.sqlite
```

The uppercase values above are placeholders. No test or synthetic forecast is included in the released ledger. Review and publication are trusted maintainer operations; hashes and database triggers do not prevent a privileged operator from replacing a whole database. There is no automatic model promotion, live exchange ingestion schedule or trading execution.

## Local API

| Method / path | Contract |
| --- | --- |
| `GET /api/health` | App/model versions and artifact health |
| `GET /api/ipos?cohort=verified&query=...` | Read-only filtered records |
| `POST /api/predict` | Exact six-feature object; optional level 0.8/0.9 and asof; research inference only |

Example JSON body: `{"features":{"Issue_Price":100,"Issue_Amount_Cr":500,"QIB_Subscription":5,"NII_Subscription":4,"RII_Subscription":2,"Total_Subscription":3},"context":8}`. The default verified Ridge ignores context. For the older Huber artifact, context is a strictly lagged outcome median in percentage points. Do not supply future realized gains. The local server binds to loopback and is intended for development; the hosted static app evaluates the same artifact in the browser.

## Release gates and remaining work

The build audits original evidence, checks portable-model parity, validates snapshots and writes deterministic exports. CI runs the original pipeline, chronological studies and v2 tests offline. Artifact hashes and training fingerprints remain visible.

Before claiming a complete v2 research platform, expand and certify the eligible universe, reconcile or replace legacy feature definitions, collect a larger consistent cohort across years, calibrate uncertainty on a separate chronological cohort, obtain prospective evidence and record an externally timestamped model approval decision. Broader financial features are optional later work requiring publication-time evidence. The first release has an operational foundation for this work, not proof that these research gaps have disappeared.

## V2.2 evidence and deployment

The coverage expansion adds 65 reviewed 2026 records and a full decision register for 206 official issue-feed rows. Ninety-one of 110 classified, dated mainboard IPO entries are reviewed; all twelve months are represented. Nineteen source/price exclusions and five unresolved equity entries remain explicit. The frozen model and calibration are unchanged; combined retrospective MAE is 15.77 pp, with 86.8% coverage for the 90% nominal interval. [Full coverage report](../coverage/README.md).

A registered prospective study starts 5 December 2026. It captures official sources, requires manual input review, independently verifies pre-listing GitHub publication and retains missing forecasts/outcomes. Its schedule activates on default-branch merge. [Operation guide](../prospective/README.md).

Production hosting uses [Render Static Sites](RENDER.md). The local API remains optional. The original legacy provider and exact first publication remain unverified despite complete repository-file lineage and 62 primary-source comparisons.


## V2.3 — recovery and prospective operations

Recover seven exclusions through reviewed source parsing fixes, bringing primary-source coverage to 160 records overall and 98/110 scoped 2026 IPOs. Keep the prior exclusion reasons and new source/page/price proof in `docs/coverage/recovery.json`. Update totals and measured interval coverage from generated evidence. Model and calibration remain frozen. Prospective startup creates permanent source/monitor archives, retains outages and uses an explicitly recorded standard HTTP transport; final facts and admitted forecasts are still required before prospective performance exists.
