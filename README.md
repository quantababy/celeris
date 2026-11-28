# Celeris — Industrial Demand Forecasting & Planning Control Tower

**Release status:** provisional hackathon demonstration; final browser acceptance pending.

Hackathon prototype for monthly automotive demand forecasting at SKU-region level, November 2026–May 2028. FastAPI, React/TypeScript, DuckDB, Parquet, SQLite, LightGBM and statistical forecasting. The pipeline separates observed shipments, reconstructed demand and unknown observations rather than silently replacing missing values with zeros.

## Reproduce locally (Windows)

Use Python 3.11 and Node 24. From the repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
cd ../frontend
npm ci
cd ..
```

Place the seven original competition CSVs in `backend/data/raw/`. Keep private data, tokens and generated artifacts outside Git. Configurations in this release map the original files. From `backend` run each stage separately, checking its manifest before proceeding:

```powershell
.venv\Scripts\python.exe -m app.pipeline.ingestion.runner
.venv\Scripts\python.exe -m app.pipeline.cleaning.runner
.venv\Scripts\python.exe -m app.pipeline.anomalies.runner
.venv\Scripts\python.exe -m app.pipeline.features.runner
.venv\Scripts\python.exe -m app.pipeline.forecasting.reports --allow-provisional
.venv\Scripts\python.exe -m app.pipeline.forecasting.runner --allow-provisional
```

Do not rerun completed stages during a live demo. Preserve the existing output artifacts and SQLite workflow database; a fresh checkout without those artifacts will require data preparation and pipeline execution. If local servers are already running, reuse them rather than starting duplicate listeners. From the root run `powershell -ExecutionPolicy Bypass -File scripts/start-local.ps1`, then open http://127.0.0.1:5173. API documentation is http://127.0.0.1:8000/docs. The local exception token is copied to your clipboard. Do not publish this token. For an optional containerized local demo set `CELERIS_EXCEPTION_TOKEN` (at least 32 printable non-space characters) and run `docker compose up --build`, then open http://127.0.0.1:8080. Container builds require access to the pinned dependencies; verify locally before relying on them.

## Architecture

Raw CSV → profiling → audited cleaning → stockout-aware demand reconstruction → origin-safe feature generation → rolling-origin evaluation → final point/quantile forecasts → verified analytical artifacts → FastAPI → React planning workspace.

The application includes executive and demand analytics, anomaly monitoring, forecasts and accuracy, lifecycle and stockout reports, direct scenario simulation, frozen-model macro simulation, planner-supplied procurement recommendations, exception workflow and downloadable artifacts. Availability depends on completed source runs and confirmed contracts. No automatic purchase orders or inventory changes are made.

### Planning exception storage

Analytical evidence is published into a SQLite workflow store with immutable publication, observation and audit records. Planner operations use authenticated local bearer sessions. Priority-aware composite indexes accelerate filtering and pagination; bounded immutable metadata projections avoid repeatedly decoding large publication payloads; revision-aware summary caching reuses exact aggregates while the audit-event and publication revision remains unchanged. Full evidence verification still reads the original payload.

## Measured development run (November 28, 2026)

- 7 source files; 313,085 source records.
- 248,248 historical sales records; 235,034 eligible transactions; 3,682 duplicate records removed; 9,532 unresolved transactions.
- 4,760 confirmed stockouts; net comparable demand adjustment +89,964 units.
- 1,962,576 training feature rows across 56 partitions; 146 features; five historical evaluation folds.
- 58,219 inference keys preserved.
- 386,068 exception cases and observations, with 70,135 analytical groups; 4 high-priority cases and no critical cases at the recorded snapshot. Five of six exception sources collected; procurement was not selected.
- Final backend regression: **1,357 passed**, including 380 exception tests and 9 cache-specific tests. One Starlette test-client deprecation warning remains.
- Frontend TypeScript/Vite build and ESLint passed; 2,944 modules transformed. Manual browser acceptance is not yet recorded.
- SQLite integrity and foreign-key checks passed after index creation. Database size increased from 1,211.70 to 1,304.36 MiB (approximately 7.65%).

### Forecast evaluation

| Metric | Recorded result |
|---|---:|
| Holdout WAPE | 38.48% |
| Configured WAPE threshold | 30.00% |
| Holdout signed bias (prediction minus actual) | +2.70% |
| Holdout evaluation coverage | 100% (55,448 scored observations) |

The holdout result exceeds the configured WAPE threshold. It is not a leaderboard score. The existing forecast was retained for the submission-ready scope rather than retrained against the observed holdout.

### Local API performance

| Exception endpoint | Original mean (ms) | Optimized mean (ms) | Optimized P95 (ms) | Speedup |
|---|---:|---:|---:|---:|
| Status | 767.83 | 39.223 | 41.499 | 19.58x |
| Summary | 1,431.83 | 4.138 | 5.291 | 346.02x |
| Cases, 50 rows | 467.61 | 47.920 | 51.958 | 9.76x |
| Cases, 500 rows | 549.99 | 99.274 | 141.680 | 5.54x |
| High-priority cases | 363.87 | 3.857 | 4.677 | 94.35x |
| Demand anomaly cases | 502.71 | 30.270 | 33.478 | 16.61x |
| Cases, offset 100,000 | 1,049.47 | 57.239 | 65.753 | 18.33x |
| Run history | 770.21 | 38.817 | 45.012 | 19.84x |

These are warm, sequential local HTTP measurements on the actual database, not a production load test. Original measurements used 10 requests per endpoint; optimized case-list measurements used 50 requests after index activation, and the remaining three endpoints used 20 after the final backend restart. All eight measurements met the development mean-latency targets. Cold-cache requests and post-mutation summary recalculations are more expensive. Cache invalidation assumes the application's audited mutation contract; unsupported manual SQL changes are not covered. Concurrent readers on unchanged data were tested, but production concurrency and concurrent-write scalability have not been established.

### Verification commands

From the repository root:

```powershell
cd backend
.venv\Scripts\python.exe -m pytest tests -q --tb=short
cd ../frontend
npm ci
npm run build
npm run lint
cd ..
```

### Demonstration workflow

1. Open the frontend and inspect executive KPIs, data health and demand history.
2. Review anomaly evidence, forecasts, evaluation metrics and lifecycle/stockout reports.
3. Inspect direct and macro scenario controls; clearly distinguish unavailable inputs from zero values.
4. Open procurement intelligence to review planner-supplied input requirements; no genuine inventory plan was selected in the measured run.
5. Authenticate locally in exception intelligence and inspect the summary, high-priority filter, case evidence and history without changing the recorded snapshot.
6. Inspect the download center and the validated forecast CSV. Confirm browser console and network behavior before presenting.

Do not trigger full pipeline or exception collection runs just to demonstrate existing results.

## Submission

The frozen submission file is `submission.csv` at the repository root of the measured local workspace. It is generated output, not a dependency of the source repository. Deliver it separately through the authorized competition submission channel.

| Validation metric | Recorded result |
|---|---:|
| Prediction rows | 58,219 |
| Unique SKUs | 595 |
| Regions | 6 |
| Horizon | Nov 2026–May 2028 (19 months) |
| Total predicted units | 2,769,453 |
| Zero predictions | 4,466 |
| File size | 1,888,268 bytes |

Schema: `Date,SKU_ID,Region,Units_Sold_Forecast`. Final validation confirmed exact normalized test-key coverage, no duplicate keys, and finite non-negative integer forecasts.

SHA256: `46c3c57402a1737a95fa9a31d8be741e02a43177c9b65091c515a77379ddc6aa`

Verify the frozen file from the repository root:

```powershell
(Get-FileHash submission.csv -Algorithm SHA256).Hash
```

To reproduce a separate submission, download the published prediction artifact from Data Downloads or locate it in the forecast manifest. From the repository root (with the backend virtual environment active):

```powershell
python scripts/validate_submission.py backend/data/raw/test.csv PATH_TO_PREDICTIONS.csv submission.revalidated.csv
```

The validator rejects duplicate/missing/unexpected keys and invalid units, preserves original test order and date formatting, and never overwrites an existing output. It checks format and coverage, not leaderboard accuracy or production certification. Keep the model validation report alongside the submission.

## Known limitations

Runs are provisional: historical availability, event contracts and stockout source coverage remain unverified. Unknown demand remains unknown. No macro features were selected in the measured feature run; macro simulation may therefore be unavailable. Procurement inputs must be supplied by a planner. Production security, full real-data exception ownership and scalability acceptance are not complete. Use this prototype locally; do not expose the API publicly. Holdout WAPE exceeds the configured threshold. Upstream currentness is unverified; lifecycle contracts are unconfirmed and procurement evidence is incomplete. The local bearer mechanism is not production authentication. Automatic operational actions remain disabled. Final browser acceptance, container deployment, external leaderboard scores and competition acceptance are not yet established.

## Release checkpoint

Verified code checkpoint: `03d14d0` (revision-aware summary caching and invalidation tests), following `c78dc67` (publication projections) and `a911e42` (priority-aware indexes). Keep raw data, database backups, tokens, generated artifacts and competition predictions outside Git unless explicitly authorized. The release is a local demonstration prototype, not a certified operational planning system.
