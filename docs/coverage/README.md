# Coverage census and provenance reconstruction

The reviewed platform now contains **153 IPOs**: 23 fitting records from 2024, 39 calibration records from 2025, the original frozen 26-record 2026 evaluation, and 65 additional reviewed 2026 records. Model parameters and calibrated radii are unchanged.

## An explicit denominator

The official [NSE past-issue page](https://www.nseindia.in/market-data/all-upcoming-issues-ipo) declares the `public-past-issues` endpoint used here. Its captured query is `from_date=01-01-2026&to_date=04-12-2026`. This is an issue-date query snapshot, not proof that every 2026 listing or every Indian IPO is retained in the response. The [official advertisement register](https://www.nseindia.in/companies-listing/corporate-public-issue-advertisements) supplies IPO and Main Board classifications; a 2020–2026 filing-date query includes notices filed before the IPO year. Current securities-master dates and ISINs corroborate identity.

Every one of the **206 returned rows** remains in [coverage_register.json](../../data/coverage_2026/coverage_register.json):

| Decision | Rows |
| --- | ---: |
| Reviewed original frozen 2026 cohort | 26 |
| Reviewed coverage extension | 65 |
| Source/structure/timing/price exclusions | 19 |
| Equity register entries without listing dates | 4 |
| Unresolved issue classification | 1 |
| Other security types outside this mainboard study | 91 |

This gives **91 reviewed of 110 classified, dated mainboard IPO entries (82.7%)**. The four missing-date records and unclassified record are shown separately rather than silently excluded from discovery. BSE-only listings, SME modeling, retained-response completeness and delisted securities remain outside the population claim. Mainboard classification is corroborated from advertisements, not inferred from an `Equity` label alone.

The original 2026 sample had no June–September records. The expanded reviewed set represents **all twelve months**, with monthly numerators and denominators in [report.json](report.json). Nineteen classified candidates still fail the evidence requirements; this release does not pretend their missing facts were recovered.

## Identity and source checks

Two exact company/date aliases matter: the issue register's `AMIRCHAND` resolves to current symbol `AEROPLANE`, ISIN `INE05TO01019`, already in the original 26; `LEAP` resolves to `LEAPIND`, ISIN `INE00GO01025`. They require unique normalized company matches and equal official listing dates. No fuzzy matching is used. The Adani-labelled equity row has no same-date IPO identity/classification corroboration and remains unresolved; it is not forced into an IPO count.

Sixty-five added records pass official company/ISIN/listing-date matching, notice/register opening-date and final-price agreement, gross category-count reconciliation, original-denominator ratio checks, pre-listing archive modification dates, and unique official listing-day price checks. An available notice is insufficient if the price archive is ambiguous. For example, CORDELIA's notice becomes readable via the indexed alternative PDF, but its official price match remains ambiguous and it stays excluded.

All 65 accepted subscription tables were rendered and visually reviewed. Four anchor rows are headed “Qualified Institutional Bidders – Anchor”; the parser now distinguishes them from QIB excluding anchors. This corrects their category tags and auxiliary ex-anchor ratios. The primary anchor-inclusive feature values remain the same. A regression test covers this header distinction.

Canonical features, share counts, outcomes, source metadata, distinct pricing/amount/subscription page locators and source hashes live in [data/coverage_2026](../../data/coverage_2026). `register_sources.json` records the original public-response hashes and observation times; `classification_evidence.json` retains the matching public facts and basis links without copying unnecessary company identifiers. Hashes bind every canonical file and completed rendered review. Original PDFs/ZIPs stay in the ignored local source cache and are linked through official URLs.

## Wider evaluation, unchanged model

| Retrospective evaluation | n | Ridge MAE (pp) | Frozen training-median MAE (pp) | 90% nominal band coverage |
| --- | ---: | ---: | ---: | ---: |
| Original frozen sample | 26 | 13.41 | 26.02 | 23/26 · 88.5% |
| Added coverage sample | 65 | 16.72 | 20.59 | 56/65 · 86.2% |
| Combined reviewed 2026 | 91 | 15.77 | 22.14 | 79/91 · 86.8% |

Mean 90% width stays **64.57 pp** because neither the 2025 calibration scores nor the model changed. The 80% band covers 77/91 (84.6%) on the combined sample, with 61.19 pp width. Undercoverage at the 90% nominal level is retained, not repaired by choosing a new radius from these outcomes. This broader evaluation is retrospective development evidence, not prospective validation or a model-promotion decision.

## Original export provenance

[legacy_provenance.csv](legacy_provenance.csv) maps all **747 historical rows** to their repository raw file and SHA-256; **62** have an independently reconstructed primary-source comparison. Hashes normalize checkout CRLF to repository LF bytes for cross-platform reproducibility. They establish which repository file supplied a row, not its original downloader/provider.

The original export URL, collection time and original NSE/BSE attribution remain unverified. Reconstructing a value from an official notice does not recover the old export's history, prove publication timing for that export, or make gross bids equivalent to after-rejection bids. Original values are preserved, and every row retains `unverified_original_export` status. These are irrecoverable attribution gaps without additional external evidence; they are not filled by assumption.

## Reproduce

```bash
python -m pip install -r requirements-analysis.txt
python ipo_analysis_pipeline.py
python -m ipo_platform.coverage
python -m ipo_platform.build
python -m unittest discover
node scripts/test-model.mjs
```

Optional exact-source byte and listing-price re-verification accepts only the recorded official NSE hosts and rejects changed snapshots:

```bash
python -m ipo_platform.coverage --source-cache work/coverage-cache
```

Canonical audits run offline. Changed source layouts or newly recovered exclusions require a new reviewed evidence revision; they never silently expand the fitting/calibration cohorts. The future [prospective study](../prospective/README.md) uses a separately registered protocol and independently verified publication receipts.
