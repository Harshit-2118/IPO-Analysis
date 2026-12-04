# Registered prospective validation

The [protocol](PROTOCOL.json) was independently published in GitHub commit [4cb8363](https://github.com/Harshit-2118/IPO-Analysis/commit/4cb8363a7dcf4d32bc14b0586c06691b31479226) before the study's **5 December 2026–30 June 2027** window. A [pre-start clarification](https://github.com/Harshit-2118/IPO-Analysis/commit/68560330db13dce70aac86a1d475521a4de43e48) binds publication proof to durable GitHub release assets instead of expiring Actions artifacts; model, dates, baselines and metrics are unchanged. The frozen verified Ridge artifact, its 80%/90% calibration, two fixed baselines, target, deadlines and minimum evidence rule are specified there. No prospective outcome or accuracy result exists yet.

## What is operationally configured

`.github/workflows/prospective.yml` runs at **01:17 and 13:17 UTC daily** (06:47 and 18:47 IST) after merge into the default branch. It can also be dispatched manually on `main`. The three modes are `collect`, `forecast`, and `monitor`. A maintainer can also commit an auditable request under `data/prospective/collection_requests/` on `main` to start collection with existing repository access. This path always runs collect mode; request-file contents cannot select forecast mode or supply arbitrary commands.

1. **Collect** captures current, upcoming and past NSE issue feeds plus the official IPO advertisement register. It keeps security types, conflicting metadata, missing dates and discovery failures. For pending candidates it archives available basis notices; it never treats live subscription bids or price ranges as final reviewed inputs.
2. **Review** is a maintainer operation against the archived documents. Extraction or a successful download does not grant review. The initial committed observation contains ten corroborated in-scope candidates awaiting final facts/review; it contains no forecast.
3. **Forecast** requires a reviewed input file and a previously published source ZIP asset ID. It re-downloads and verifies that source publication, checks every source/member hash and source reference, assigns the actual execution-time as-of point, enforces the frozen model and study window, computes the estimate, intervals and baselines, and publishes a unique experimental JSON asset.
4. **Admit** independently re-downloads the forecast and its capture archive, checks GitHub's asset creation timestamp/digest, recomputes frozen inference, and rejects any publication at or after listing-date midnight in Asia/Kolkata. Preparing a forecast file, starting a workflow or editing a git author date is insufficient.
5. **Monitor** re-verifies publications, preserves the first admitted forecast per candidate, reports duplicates and missing forecasts, and retrieves official listing-day bhavcopies only after the closing-price gate. Outcomes must match ISIN, date, ordinary-equity instrument/series and issue-reference price. The first valid official price ZIP is preserved as a release asset and reused on later runs, so revised exchange files cannot silently rewrite an outcome; corrections require explicit new evidence and review. Missing or failed outcomes remain unresolved, never zero gain.

The fixed midnight deadline is intentionally conservative. Final facts or manual review that arrive later produce a documented missed forecast. Jobs are not guaranteed to run exactly on time. NSE may reject cloud-runner requests or change a feed; failures are archived and the workflow fails visibly rather than reporting an empty complete universe.

## Publication and persistence

The workflow creates one GitHub release, `ipo-atlas-prospective-v1`, and uploads uniquely named capture ZIPs, forecast JSONs and lightweight census JSONs and monitoring reports without overwrite. Monitoring reads census metadata and caches shared capture publications within a run, avoiding repeated downloads of the entire document history. These release assets are the durable archive; supplementary diagnostic Actions artifacts expire after 90 days. GitHub's server-managed asset creation time and SHA-256 digest are checked against downloaded bytes. Missing/deleted/changed evidence fails re-verification. This is independent publication on GitHub, not a cryptographic timestamp authority or protection against the repository owner deleting the archive.

The workflow has repository `contents: write` permission only to publish study release assets. It does not modify model files or grant automatic model approval. It runs publication jobs only on `main`; PRs run offline tests. No new API keys, trading account, paid server or brokerage access is needed. The workflow token remains in the Actions environment and is never written into study files.

The app is a dated static snapshot hosted on Render. Subsequent study events live in the GitHub release archive and workflow reports; rebuilding and redeploying refreshes the app. The data collector/scoring job runs in GitHub Actions, not a continuously running public web API.

## Prepare a reviewed snapshot

After a capture run, download its ZIP and inspect `capture.json` and each referenced notice. Confirm final price, amount, gross subscriptions, original reservations, anchor treatment, company/ISIN, opening and listing dates, and each source page. Preserve the captured source URL, hash and observation timestamp exactly.

Create a JSON file under `data/prospective/reviewed/` with this structure (placeholders are intentionally unusable):

```json
{
  "snapshot": {
    "contract": "nse-gross-pre-rejection-anchor-inclusive-v1",
    "isin": "REVIEWED_ISIN",
    "symbol": "OFFICIAL_SYMBOL",
    "revision": 1,
    "opening_at": "OFFICIAL_OPENING_DATE_T00:00:00+05:30",
    "listing_at": "OFFICIAL_LISTING_DATE_T00:00:00+05:30",
    "features": {
      "EXACT_SIX_FEATURE_NAMES": {
        "value": "REVIEWED_FINITE_NUMBER",
        "unit": "INR_OR_INR_crore_OR_multiple",
        "source_url": "CAPTURED_OFFICIAL_NOTICE_URL",
        "source_sha256": "CAPTURED_DOCUMENT_HASH",
        "source_page": "REVIEWED_INTEGER_PAGE",
        "published_at": "OBSERVED_AVAILABILITY_UPPER_BOUND",
        "observed_at": "EXACT_CAPTURE_TIMESTAMP",
        "review_status": "reviewed",
        "timing_evidence": "contemporaneous_capture"
      }
    }
  },
  "manual_review": {
    "reviewer": "MAINTAINER_GITHUB_LOGIN",
    "reviewed_at": "ACTUAL_REVIEW_TIMESTAMP_WITH_TIMEZONE",
    "note": "SUBSTANTIVE_FACTS_AND_SOURCE_REVIEW_NOTE"
  }
}
```

The six feature names/units are defined in `platform_data/contract.json`. All are required. For a ZIP notice, each feature must additionally identify `source_member` (the PDF member path) and its `source_member_sha256`; the published outer ZIP hash remains `source_sha256`. A source observation is a conservative availability bound, not an assertion of exact first publication.

Commit the reviewed file through normal maintainer review. Then dispatch **Prospective IPO study** on `main`, choose `forecast`, and supply its repository path and the source capture asset's numeric ID. The forecast's as-of time is assigned during execution, not copied from a historical file. The final workflow step must confirm admission; an uploaded but late forecast is rejected.

Manual/local verification and monitoring are also available:

```bash
python -m ipo_platform.prospective collect --output work/prospective/capture
python -m ipo_platform.prospective forecast --reviewed data/prospective/reviewed/REVIEWED_FILE.json --capture-asset SOURCE_ASSET_ID --output work/forecast.json
python -m ipo_platform.prospective verify-publication --asset FORECAST_ASSET_ID --output work/admission.json
python -m ipo_platform.prospective monitor --output work/monitor.json
```

Local commands do not independently publish files. Only a verified pre-listing server receipt admits a forecast. Public archive downloads can be read without exposing credentials; Actions supplies its scoped `GH_TOKEN` for authenticated GitHub metadata calls.

## Evaluation rule

Report MAE, RMSE, direction accuracy, paired MAE improvements against the frozen training median and zero-gain baselines, empirical 80%/90% coverage, interval width/score, monthly/out-of-development-range strata, unresolved outcomes, duplicates and missing forecasts. Monthly monitoring is descriptive. Do not refit, recalibrate or claim superiority while peeking at the study. No promotion decision is supported before the study ends and at least **50 independently resolved IPOs** exist; otherwise report insufficient evidence. The future sample may be too small or shifted to justify promotion even then.

The existing SQLite ledger remains available for local append-only review/forecast operations. This study adds a separately verifiable publication layer; it does not relabel historical reconstructed estimates as prospective forecasts.

Builds retain the exact registered model artifact and its SHA-256 hash. A fresh fit checks reproducibility within an absolute numerical tolerance of 1e-8; it never replaces the artifact. Publication admission allows the same tiny tolerance for recomputed numeric predictions across platforms, while artifact hashes, source bytes, identities and publication deadlines remain exact.

## Operating source access

The startup runs archive incomplete captures when Python urllib requests time out. The collector supports `IPO_SOURCE_TRANSPORT=powershell`, using the standard PowerShell/.NET HTTP client available on hosted runners. The same HTTPS official-host allowlist, response-size limit, JSON/PDF/ZIP checks, hashes and review gates apply. Redirects are rejected by this transport. Both official public website hosts are tried explicitly, with attempts and actual successful URLs retained. No proxy rotation, credentials or model changes are involved. A transport test passing locally does not certify cloud access; consult the latest archived capture status.

Operational requests start source collection only. The study window starts at **05 December 2026 00:00 UTC (05:30 IST)**; captures before then are startup evidence. A forecast still requires final reviewed inputs and a later, valid pre-listing server publication inside the registered window. Current/upcoming feeds can change; prior observations and failed captures stay archived.

## Verified startup

[Study run #3](https://github.com/Harshit-2118/IPO-Analysis/actions/runs/47412727696) completed successfully and published 207 issue observations, including eight corroborated in-scope candidates awaiting final facts or listing dates. It published zero forecasts and resolved zero outcomes. Runs #1 and #2 preserve the preceding network outages; the third monitoring report retains those failures instead of erasing them.

The [permanent release archive](https://github.com/Harshit-2118/IPO-Analysis/releases/tag/ipo-atlas-prospective-v1) holds the raw capture ZIP, census and monitoring report. `data/prospective/publications.json` records GitHub asset IDs, creation timestamps and digests. The downloaded ZIP, its census and all four archived feed hashes were independently verified. The app's latest status is derived from these hash-bound reports, with tests rejecting changed reports or performance claimed without outcomes. A complete capture means all configured requests succeeded, not complete Indian IPO population coverage. This first run is startup evidence before the protocol's UTC forecast-window start, not a prospective accuracy result.
