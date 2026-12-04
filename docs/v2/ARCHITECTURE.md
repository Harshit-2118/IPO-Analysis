# Architecture and design decisions

```mermaid
flowchart LR
  A[Official source PDFs] --> B[Capture now and fingerprint]
  B --> C[Reviewed versioned snapshots]
  D[Legacy CSVs] --> E[Legacy research track]
  C --> F[Consistent-contract experiment]
  E --> G[Frozen research artifact]
  C --> H[Eligibility gates]
  G --> H
  H --> I[Append-only local ledger]
  I --> J[Read-only published snapshot]
  F --> J
  G --> J
  J --> K[IPO Atlas browser app]
```

The static frontend has no runtime package dependencies. It uses semantic HTML, responsive CSS, accessible controls, hash routes and labelled SVG charts. Static hosting avoids making a Python training service part of every page load. Generated data and the portable Huber and calibrated Ridge artifacts are bundled with the app.

Python owns the evidence contract, deterministic export, model fitting and optional local API. The data-only artifact preserves the existing imputer, missingness indicators, log transform, standardization and linear residual model. An explicit parity suite checks all 26 reviewed IPOs in Python and JavaScript. The HTTP API calls the same Python inference function as the CLI.

The warehouse and ledger use SQLite transactions and append-only triggers. Events link to the previous hash. Forecast uniqueness binds the snapshot hash and model version. Reviewed corrections name their predecessor. Outcome events reference forecast IDs and cannot replace original forecasts. Candidate decisions preserve missing and excluded cases.

The ledger trusts maintainer review and the machine's clock. It cannot establish an independent timestamp or prevent a privileged database replacement. Independent publication remains a required operational step for prospective claims. No credentials, local database or raw PDF cache is included in the static bundle.

The legacy model remains research-only. Official inference is rejected. A new model must have a matching verified contract and documented approval; this release does not supply such an approved model. Empty prospective state is a valid state and is displayed explicitly.

CI builds the same static export that is deployed, verifies the original studies, runs temporal/contract/ledger/API tests and checks browser/Python arithmetic. Dataset and artifact fingerprints are visible in the application. Future artifact promotion should preserve the old artifact for rollback and publish the decision evidence.

The verified extension fits on 2024 and calibrates fixed absolute-residual ranks on 2025, with 2026 used only for evaluation. Calibration is bound to the fitted model hash; model loading and prospective recording enforce temporal boundaries. The uncertainty report retains every interval, monthly sample size and range-extrapolation flag. Browser/Python parity checks all 26 point estimates and both interval levels. [Design and limitations](../uncertainty/README.md).
