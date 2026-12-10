# Coverage census and provenance reconstruction

The platform contains **258 reviewed IPOs**: the original 62 historical development records, 91 additional historical records, the original frozen 26-record 2026 evaluation and 79 additional reviewed 2026 records. The registered model parameters and calibrated radii are unchanged. The separate [research challenger](../challenger/README.md) uses the expanded historical evidence.

## An explicit denominator

The official [NSE past-issue page](https://www.nseindia.in/market-data/all-upcoming-issues-ipo) declares the `public-past-issues` endpoint used here. Its captured query is `from_date=01-01-2026&to_date=04-12-2026`. This is an issue-date query snapshot, not proof that every 2026 listing or every Indian IPO is retained in the response. The [official advertisement register](https://www.nseindia.in/companies-listing/corporate-public-issue-advertisements) supplies IPO and Main Board classifications; a 2020–2026 filing-date query includes notices filed before the IPO year. Current securities-master dates and ISINs corroborate identity.

Every one of the **206 returned rows** remains in [coverage_register.json](../../data/coverage_2026/coverage_register.json):

| Decision | Rows |
| --- | ---: |
| Reviewed original frozen 2026 cohort | 26 |
| Reviewed coverage extension | 79 |
| Source/structure/timing/price exclusions | 5 |
| Equity register entries without listing dates | 4 |
| Unresolved issue classification | 1 |
| Other security types outside this mainboard study | 91 |

This gives **105 source-reviewed of 110 classified, dated mainboard IPO entries (95.5%)**. A later whole-document audit flags **ten** of those previously accepted notices for ambiguous gross-bid wording. The stricter challenger therefore uses **95/110 (86.4%)**; the 105-record historical coverage result is retained with caveats, not promoted as 105 fully unambiguous definitions. The four missing-date records and unclassified record are shown separately rather than silently excluded from discovery. BSE-only listings, SME modeling, retained-response completeness and delisted securities remain outside the population claim. Mainboard classification is corroborated from advertisements, not inferred from an `Equity` label alone.

The original 2026 sample had no June–September records. The expanded reviewed set represents **all twelve months**, with monthly numerators and denominators in [report.json](report.json). Five classified candidates still fail the evidence requirements; this release does not pretend their missing facts were recovered.

## Identity and source checks

Two exact company/date aliases matter: the issue register's `AMIRCHAND` resolves to current symbol `AEROPLANE`, ISIN `INE05TO01019`, already in the original 26; `LEAP` resolves to `LEAPIND`, ISIN `INE00GO01025`. They require unique normalized company matches and equal official listing dates. No fuzzy matching is used. The Adani-labelled equity row has no same-date IPO identity/classification corroboration and remains unresolved; it is not forced into an IPO count.

Seventy-nine added records passed the original review gates for official company/ISIN/listing-date matching, notice/register opening-date and final-price agreement, gross category-count reconciliation, original-denominator ratio checks, pre-listing archive modification dates, and unique official listing-day price checks. An available notice is insufficient if the price archive is ambiguous. CORDELIA is now resolved using the historical ISIN explicitly recorded in an official pre-split clearing circular, rather than forcing the current post-split ISIN onto the listing-day archive.

All 79 accepted subscription tables were rendered and visually reviewed, including manual transcriptions for five scanned notices. Four anchor rows are headed “Qualified Institutional Bidders – Anchor”; the parser now distinguishes them from QIB excluding anchors. This corrects their category tags and auxiliary ex-anchor ratios. The primary anchor-inclusive feature values remain the same. A regression test covers this header distinction.

Canonical features, share counts, outcomes, source metadata, distinct pricing/amount/subscription page locators and source hashes live in [data/coverage_2026](../../data/coverage_2026). `register_sources.json` records the original public-response hashes and observation times; `classification_evidence.json` retains the matching public facts and basis links without copying unnecessary company identifiers. Hashes bind every canonical file and completed rendered review. Original PDFs/ZIPs stay in the ignored local source cache and are linked through official URLs.

## Historical evaluation, unchanged model and later definition caveats

| Retrospective evaluation | n | Ridge MAE (pp) | Frozen training-median MAE (pp) | 90% nominal band coverage |
| --- | ---: | ---: | ---: | ---: |
| Original frozen sample | 26 | 13.41 | 26.02 | 23/26 · 88.5% |
| Added coverage sample | 79 | 16.37 | 20.91 | 70/79 · 88.6% |
| Combined reviewed 2026 | 105 | 15.64 | 22.17 | 93/105 · 88.6% |

Mean 90% width stays **64.57 pp** because neither the 2025 calibration scores nor the model changed. The 80% band covers 91/105 (86.7%) on the combined sample, with 61.19 pp width. Undercoverage at the 90% nominal level is retained, not repaired by choosing a new radius from these outcomes. This broader evaluation is retrospective development evidence, not prospective validation or a model-promotion decision.

## Original export provenance

[legacy_provenance.csv](legacy_provenance.csv) maps all **747 historical rows** to their repository raw file and SHA-256; **145** have an independently reconstructed primary-source comparison. Hashes normalize checkout CRLF to repository LF bytes for cross-platform reproducibility. They establish which repository file supplied a row, not its original downloader/provider.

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

## Recovery review — 5 December 2026

Seven previously excluded records are recovered without changing any source bytes, model weights or calibration radii: PARASHLTH, HEROMOTORS, LUMINO, DHOOTTRANS, MVELECTRO, BLSPOLY and CMLL. The extractor now recognizes both English date orders and “initial public issue” wording. It distinguishes one complete, reconciling category summary from enclosing newspaper layout tables; two valid summaries or contradictory counts still fail. All seven rendered tables were visually inspected and final prices matched to unique official bhavcopy rows. The original 65 accepted rows remain intact.

[recovery.json](recovery.json) retains each previous exclusion reason, the resolution, source hash, separate page locators, visual review time and price archive hash. That revision left twelve exclusions. The follow-up below supersedes those dispositions; the original receipt remains an audit history.

Original downloader attribution and exact first publication cannot be inferred from the recovery. Historical reconstructions remain retrospective; the prospective study's contemporaneous captures and independent server receipts are a separate evidence track.


## Recovery review — 10 December 2026

The original 72 accepted feature, count and outcome rows remain byte-for-byte intact. Their retention preserves audit history; it does not hide the six later definition flags in that subset, plus four in the frozen 26. [source_reviews.json](../../data/coverage_2026/source_reviews.json) binds each new transcription and resolution to exact source hashes and page locators.

| Recovered record | Evidence and resolution |
| --- | --- |
| BCSSL, BLEL, PNGSREVA | Rendered scans manually transcribed; gross category counts, totals, final terms and official listing prices reconcile |
| HTEL | The alleged malformed PDF was actually ZIP bytes under a PDF filename. The indexed official ZIP contains a scanned English newspaper notice; outer ZIP and inner PDF hashes are both retained |
| SHAHINVEST | Rendered summary transcribed; unusual HNI labels and scanned layout no longer prevent review |
| AASTHA | Official advertisement register corroborates Main Board IPO classification; source headline uses PUBLIC OFFERING rather than INITIAL PUBLIC OFFER |
| CORDELIA | [CMPT75889](https://nsearchives.nseindia.com/content/circulars/CMPT75889.pdf) explicitly identifies old ISIN INE0LZF01013; [CML75908](https://nsearchives.nseindia.com/content/circulars/CML75908.pdf) corrects split effectiveness to 25 August. Listing-day 1 July prices use that historical ISIN; the current master remains preserved with INE0LZF01039 |

Five remain excluded: **SONA** has a small-NII denominator printed as `715,00`; `715,000` is implied by the total and ratio but lacks an independently verified official correction. A fresh official price-band archive did not establish that count. **SRTL** has multiple printed ratios contradicting its category counts. **GERMAN** and **XTRANET** lack reconcilable gross anchor demand; allocation alone is insufficient. **ACEVECTOR** has a visible final price but qualifies its summary as considering only valid bids, leaving the gross-bid definition ambiguous. None is imputed or admitted through a looser ratio tolerance.

These are single-reviewer source reconstructions, not an independent dual-entry audit. Archive Last-Modified dates do not prove exact first publication. The five exclusions, four missing-date entries, one unclassified record, BSE-only listings and original-export attribution remain explicit research gaps.


## Consistent definition audit across all cohorts

[data/definition_review](../../data/definition_review) binds source hashes, page locators and a full inventory to every current feature file. Seventeen older reviewed notices qualify their pre-rejection summary as considering only valid bids: one original 2024 fitting record, six original 2025 calibration records, four frozen 2026 records and six earlier coverage records. Their exact gross-bid equivalence is unresolved. All seventeen are excluded from **every phase** of the research challenger. The registered artifact and historical tables retain their original cohorts with explicit caveats; earlier claims of fully consistent definitions are qualified by this audit.

The additional historical cohort excludes thirteen of 104 price-matched candidates after whole-document review. Ten more ambiguous qualifiers were caught when the same audit was applied beyond the subscription-table crops. Ninety-one additional historical records remain accepted; no score or gain was used to make these decisions. Absence of the detected phrase is not an independent proof of perfect source semantics. The [challenger report](../challenger/report.json) records the stricter 81/65/95 fitting/calibration/evaluation split.
