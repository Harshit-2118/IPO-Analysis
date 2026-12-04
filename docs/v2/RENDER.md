# Render hosting

[Live production demo](https://ipo-atlas-harshit.onrender.com) · [Render dashboard](https://dashboard.render.com/static/srv-dc9e8luq1p3s73daodug)

The initial Render deployment is verified live on merged PR #7, commit `d71e71993bf28b118f2eac037d00cbb288abc030`. The coverage/prospective-study release remains in its review branch until merged into `main`.

IPO Atlas is a static HTML/JavaScript research app. Model inference runs in the browser from a data-only artifact; the optional Python API and local SQLite ledger are not exposed by this deployment.

Create or reuse a Render Static Site for `https://github.com/Harshit-2118/IPO-Analysis` with:

| Setting | Value |
| --- | --- |
| Production branch | `main` |
| Build command | `python -m pip install -r requirements-analysis.txt && python ipo_analysis_pipeline.py && python -m ipo_platform.build` |
| Publish directory | `web` |
| `PYTHON_VERSION` | `3.11.13` |
| `OMP_NUM_THREADS` | `1` |
| `MPLBACKEND` | `Agg` |
| `SKIP_INSTALL_DEPS` | `true` |

The build regenerates the cleaned master before building the app; it must not use the stale tracked output CSV directly. It audits committed canonical evidence without exchange-network requests or PDF extraction dependencies. The app uses hash routing, so no catch-all rewrite is required. Build failures must retain the prior live deployment.

The Render production site follows the merged `main` code. Feature-branch changes become live after merge and a successful Render deploy. Do not report a queued/building deployment as live; verify the returned `onrender.com` page and data snapshot after status becomes `live`.

Prospective discovery, source publication and scoring run in the registered GitHub Actions workflow. This static site does not run scheduled collectors, accept public forecast writes, or require a paid Python web service. Study reports are independently archived on GitHub; a rebuild refreshes the app snapshot.

No ChatGPT Sites deployment is part of this workflow.
