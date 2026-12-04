# Dataset and feature availability

The project owner recalls downloading the data from either NSE or BSE. The original export URL, collection date, filters and redistribution terms were not retained. Exchange attribution remains provisional. The file names and schema alone cannot establish the provider.

The audit records SHA-256 fingerprints, row counts and duplicate counts for all 20 annual files. The research sample contains 750 raw rows, three identical duplicate extras and 747 cleaned rows. Mainboard/SME coverage and population completeness have not been independently established.

## Independent checks

Four listing dates were compared with NSE's public securities master on December 1, 2026. Hyundai, Waaree Energies and Unimech match. 20 Microns differs: the project records September 6, 2008, while NSE records October 6, 2008. The inconsistent original row remains excluded from modeling and preserved in the raw data. A current securities master can reflect later listing events, so these checks apply only to the named records.

Extracted checks include the source URL, full-file SHA-256 and retrieval timestamp. Re-run `python verify_exchange_reference.py`, or supply a downloaded master with `--reference path/to/EQUITY_L.csv`.

[NSE securities master](https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv) · [Recorded checks](docs/audit/nse_listing_date_checks.csv) · [Raw manifest](docs/audit/raw_manifest.csv)

## Availability contract

| Field | Model use | Assumed availability |
| --- | --- | --- |
| Issue price and amount | Features | After final issue pricing and size publication |
| QIB, NII, retail and total subscription | Features | After final subscription publication |
| Opening and listing dates | Split boundaries only | Historical evaluation metadata |
| Listing open and close | Excluded | Realized listing-day prices |
| Listing gain | Target only | After listing-day close |
| Company and source file | Audit identifiers | Historical metadata |

The prediction point is after pricing and final subscription publication, before listing. Historical publication timestamps and revision snapshots are unavailable. This timing is an assumption. Final subscription figures cannot support decisions made before their publication.

Each model fits its imputer on training data or uses native missing-value handling. Missing gains, unusable dates and negative feature values exclude a record from modeling. Conflicting company/listing-date records stop the run. The audit exports missingness and date exceptions.

The updated model cohort excludes four date exceptions. In addition to the reversed 20 Microns date, Manaksia, Precision Pipes & Profiles and Barak Valley Cements have opening-to-listing gaps of roughly twelve years. An analyst-defined limit of 365 days flags these three for exclusion. This limit is a study quality rule and does not assert a regulatory deadline. The raw records remain preserved. All supplied listing-gain percentages agree with the issue-price and listing-close calculation within 0.05 percentage points.

The exchange verification now also compares every record using unique normalized company names against the downloaded NSE master. It finds 544 matching dates, 26 date differences and 177 unmatched names. Names are normalized only for punctuation, ampersands and Ltd/Limited suffixes. Ambiguous identities are retained as flags. There are no fuzzy matches or automatic corrections. A current master cannot by itself establish an original IPO date for renamed or relisted securities. [Full name/date audit](docs/audit/nse_name_date_audit.csv).

The experiment models gains for the included sample. Allocation, executable entry prices, costs and portfolio returns are outside the measured outcomes. The 2023–2024 period has been inspected repeatedly and is a retrospective comparison. A newly collected period is needed for prospective validation.

The additional 2025 file contains 103 records dated January 7 through December 15, 2025. It was discovered during the repository-wide CI rebuild and was included in the audit and a separate evaluation with the candidate configurations and selection rule already fixed. Completeness for 2025 is unverified.

## Independently sourced 2026 evaluation

The separate 26-record 2026 cohort has primary allotment-notice URLs, source hashes, reviewed category counts, observed archive timestamps and official listing-day bhavcopies. Publication gates pass at date level for all accepted records; exact first-publication times remain unproven. Two legacy retail checks match after-rejection figures, while the new cohort explicitly uses gross bids. Original legacy export provenance and full feature equivalence remain unresolved. See [the 2026 verification report](EVALUATION_2026.md) for the sample selection, exclusions and measured transfer performance.

## V2.1 primary-source reconstruction

A separate [reviewed extension](docs/uncertainty/README.md) adds 62 IPOs (23 in 2024, 39 in 2025) under the gross-bid contract. Together with the original 26 reviewed 2026 records, the platform displays 88 accepted of 128 registered candidates. This is an availability sample, not a complete IPO universe. Legacy CSV values and their unresolved original provenance remain unchanged. Primary-source reconstruction is not recovery of the original CSV export. Exact first publication remains uncertified.

## V2.2 coverage census

The platform adds 65 reviewed 2026 IPOs, covering all twelve months and bringing the 2026 reviewed set to 91 of 110 classified dated mainboard register entries. Every official issue-feed row has a decision. All 747 legacy rows now trace to a raw repository file and LF-normalized SHA-256; 62 have primary-source comparisons. Original provider attribution remains unverified. See [coverage and provenance](docs/coverage/README.md) and the [registered prospective protocol](docs/prospective/README.md).

The 5 December 2026 recovery adds seven previously excluded records after date/layout extraction fixes and source review: 72 coverage-extension records, 98/110 scoped 2026 IPOs, and 160 reviewed records overall. Twelve exclusions and original-provider uncertainty remain explicit. See `docs/coverage/recovery.json` for prior decisions, source/page hashes and review evidence.
