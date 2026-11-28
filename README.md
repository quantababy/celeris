# Celeris — Industrial Demand Forecasting & Planning Control Tower

Hackathon prototype for monthly automotive demand forecasting at SKU-region level, November 2026–May 2028. FastAPI, React/TypeScript, DuckDB, Parquet, LightGBM and statistical forecasting. The pipeline separates observed shipments, reconstructed demand and unknown observations rather than silently replacing missing values with zeros.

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

Do not rerun completed stages during a live demo. From the root run `powershell -ExecutionPolicy Bypass -File scripts/start-local.ps1`, then open http://127.0.0.1:5173. API documentation is http://127.0.0.1:8000/docs. The local exception token is copied to your clipboard. Do not publish this token. For an optional containerized local demo set `CELERIS_EXCEPTION_TOKEN` (at least 32 printable non-space characters) and run `docker compose up --build`, then open http://127.0.0.1:8080. Container builds require access to the pinned dependencies; verify locally before relying on them.

## Architecture

Raw CSV → profiling → audited cleaning → stockout-aware demand reconstruction → origin-safe feature generation → rolling-origin evaluation → final point/quantile forecasts → verified analytical artifacts → FastAPI → React planning workspace.

The application includes executive and demand analytics, anomaly monitoring, forecasts and accuracy, lifecycle and stockout reports, direct scenario simulation, frozen-model macro simulation, planner-supplied procurement recommendations, exception workflow and downloadable artifacts. Availability depends on completed source runs and confirmed contracts. No automatic purchase orders or inventory changes are made.

## Measured development run (November 28, 2026)

- 7 source files; 313,085 source records.
- 248,248 historical sales records; 235,034 eligible transactions; 3,682 duplicate records removed; 9,532 unresolved transactions.
- 4,760 confirmed stockouts; net comparable demand adjustment +89,964 units.
- 1,962,576 training feature rows across 56 partitions; 146 features; five historical evaluation folds.
- 58,219 inference keys preserved.
- 1,348 backend tests passed at the preceding verified milestone; 17 focused tests passed after taxonomy compatibility changes. Final release regression and model accuracy must be verified separately.

## Submission

Download the published prediction artifact from Data Downloads or locate it in the forecast manifest. For example, from the repository root:

```powershell
python scripts/validate_submission.py backend/data/raw/test.csv PATH_TO_PREDICTIONS.csv submission.csv
```

The validator rejects duplicate/missing/unexpected keys and invalid units, preserves original test order and date formatting, and never overwrites an existing output. It checks format and coverage, not leaderboard accuracy or production certification. Keep the model validation report alongside the submission.

## Known limitations

Runs are provisional: historical availability, event contracts and stockout source coverage remain unverified. Unknown demand remains unknown. No macro features were selected in the measured feature run; macro simulation may therefore be unavailable. Procurement inputs must be supplied by a planner. Production security, full real-data exception ownership and scalability acceptance are not complete. Use this prototype locally; do not expose the API publicly. Final model scores and submission acceptance are not yet established.
