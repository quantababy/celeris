<div align="center">

# 🚗 Celeris — Industrial Demand Forecasting & Planning Control Tower

**Audit-First, Stockout-Aware Automotive Demand Forecasting & Planning Workspace**  
*19-Month Horizon (November 2026 – May 2028) · SKU × Region Granularity · Full-Stack Decision Intelligence*

[![Release](https://img.shields.io/badge/release-v1.0.0--hackathon-0ea5e9?style=for-the-badge)](https://github.com/quantababy/celeris/tags)
[![Status](https://img.shields.io/badge/status-provisional%20prototype-f59e0b?style=for-the-badge)](#-known-limitations--release-status)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)](backend/requirements.lock.txt)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?style=for-the-badge&logo=fastapi&logoColor=white)](backend/app/main.py)
[![React](https://img.shields.io/badge/React-19%20%2B%20TypeScript-61DAFB?style=for-the-badge&logo=react&logoColor=black)](frontend/package.json)
[![LightGBM](https://img.shields.io/badge/LightGBM-4.7-22c55e?style=for-the-badge)](backend/config/forecasting.yaml)
[![DuckDB](https://img.shields.io/badge/DuckDB%20%2B%20Parquet-2.0-FFF000?style=for-the-badge&logo=duckdb&logoColor=black)](backend/requirements.lock.txt)
[![Tests](https://img.shields.io/badge/backend%20tests-1%2C357%20passed-16a34a?style=for-the-badge)](#-verification--testing)

[🧭 Architecture](#-system-architecture--pipeline) ·
[💻 Control Tower Views](#-control-tower-workspace-12-views) ·
[⚡ Quick Start](#-quick-start) ·
[📊 Measured Run](#-measured-development-run-november-28-2026) ·
[📦 Submission](#-submission--validation) ·
[🚧 Limitations](#-known-limitations--release-status)

</div>

---

> [!IMPORTANT]
> **Release Status:** Provisional hackathon demonstration prototype; final manual browser acceptance, container deployment acceptance, and external leaderboard validation are pending. Use locally and do **not** expose the API publicly.

## ✨ What Makes Celeris Different

Celeris treats supply-chain forecasting as an **auditable decision pipeline** rather than a black-box regression script:

| Principle | How Celeris Implements It |
| :--- | :--- |
| 🔍 **Missing ≠ Zero** | Separates **observed shipments**, **reconstructed unconstrained demand**, **true ordering-cycle zeros**, **structural gaps**, and **unknown observations** instead of blindly zero-filling. |
| 🧾 **Nothing Changed Silently** | Every cleaning adjustment, deduplication, price/unit triangulation, and anomaly classification writes traceable lineage and evidence scores. |
| ⏱️ **Leakage-Safe Direct Horizon** | Builds origin-frozen feature snapshots across **5 rolling evaluation origins** (`2023-03` to `2025-03`) for **19 monthly horizons** (`2026-11` to `2028-05`). |
| 🎯 **Stockout-Aware Unconstrained Demand** | Separates `Shipped`, `Carried_In`, `Backordered`, and `Lost` units so supply shortages are not mislearned as demand dips. |
| 🛡️ **Audited Exception Workflow** | Publishes multi-source operational signals into a **SQLite WAL** workflow database with immutable publication records, bearer-authenticated planner actions, and revision-aware summary caching. |

---

## 🧭 System Architecture & Pipeline

```mermaid
flowchart LR
    RAW["📁 7 Source CSVs<br/>(train, test, master, events,<br/>stockouts, macro, sample_sub)"] --> ING["📥 Stage 1<br/>Ingestion & Profiling"]
    ING --> CLN["🧹 Stage 2<br/>Audited Cleaning<br/>(Dates, Labels, Dedup, Prices, Grid)"]
    CLN --> ANM["🚨 Stage 3<br/>Anomalies & Stockout<br/>Demand Reconstruction"]
    ANM --> FEAT["🧬 Stage 4<br/>Origin-Safe Features<br/>& Macro Lead/Lag Drivers"]
    FEAT --> FC["📈 Stage 5<br/>Forecasting & Backtest<br/>(Baselines, Croston/TSB, LightGBM,<br/>Quantiles, Reconciliation)"]
    FC --> ART["💾 Analytical Artifacts<br/>(Parquet, JSON Manifests,<br/>SQLite WAL Workflow Store)"]
    ART --> API["⚡ FastAPI Backend<br/>(/api/v1/* + OpenAPI)"]
    API --> UI["🖥️ React Control Tower<br/>(12 Interactive Views)"]
```

<details>
<summary>📂 <strong>Explore Repository Structure & Pipeline Modules (Click to expand)</strong></summary>

```text
celeris/
├── 📄 compose.yaml                    # Multi-container backend + Nginx/React setup
├── 📄 README.md
├── 📁 scripts/
│   ├── 🚀 start-local.ps1             # One-shot Windows local launcher (FastAPI + Vite + token)
│   └── ✅ validate_submission.py      # Key, format, non-negativity & integer validator
├── 📁 backend/
│   ├── 📁 app/
│   │   ├── main.py                    # FastAPI app, lifespan & CORS configuration
│   │   ├── core/                      # Config, structlog logging, local bearer auth
│   │   ├── api/v1/routes/             # 14 domain routers (analytics, anomalies, cleaning,
│   │   │                              #   downloads, exceptions, features, forecasts,
│   │   │                              #   ingestion, lifecycle, macro_scenarios,
│   │   │                              #   procurement, scenarios, stockouts, system)
│   │   └── pipeline/
│   │       ├── 📥 ingestion/          # Fingerprint, profiler, reader, registry, validator
│   │       ├── 🧹 cleaning/           # Dates, labels, dedup, prices, units, macro, grid, ledger
│   │       ├── 🚨 anomalies/          # Changepoints, cycles, events, stockouts, taxonomy, reconstruction
│   │       ├── 🧬 features/           # Calendar, history, intermittency, lags, leakage, lifecycle, coldstart
│   │       ├── 📉 drivers/            # Lead-lag analysis, macro availability, significance & selection
│   │       ├── 📈 forecasting/        # Baselines, Croston/SBA/TSB, LightGBM Tweedie & Hurdle,
│   │       │                          #   conformal quantiles, coldstart, overlays, backtesting, runner
│   │       ├── ⚖️ reconciliation/     # Bottom-up & weighted hierarchy reconciliation
│   │       ├── 🎛️ simulation/         # Direct demand shocks & frozen-model macro scenario rescoring
│   │       ├── 📦 procurement/        # Lead-time demand, safety stock & reorder policy engine
│   │       ├── 🔄 product_intelligence/ # Lifecycle exposure, stockout analytics & transitions
│   │       └── 🛡️ exceptions/         # 6-source adapters, deduplication, prioritization & SQLite WAL store
│   ├── 📁 config/                     # 12 declarative YAML configs (datasets, cleaning, forecasting, etc.)
│   ├── 📁 benchmarks/                 # Procurement & product intelligence benchmarks
│   ├── 📁 tests/                      # 88 unit test files + 27 integration test files
│   ├── 🐳 Dockerfile
│   └── 📦 requirements.lock.txt       # Pinned Python 3.11 dependencies
└── 📁 frontend/
    ├── 📁 src/
    │   ├── pages/                     # 12 Control Tower pages + NotFound
    │   ├── components/                # Recharts visualizations, global filters, exception UI
    │   ├── services/ & hooks/         # Typed Axios + TanStack React Query data layer
    │   ├── store/                     # Zustand global filter & exception auth stores
    │   └── config/navigation.ts       # Sidebar navigation taxonomy
    ├── 🐳 Dockerfile
    ├── 🌐 nginx.conf
    └── 📦 package.json                # React 19, Vite 8, TypeScript 6, Tailwind 4, Recharts 3
```

</details>

---

## 💻 Control Tower Workspace (12 Views)

All views live inside a unified React + TypeScript planning workspace ([`navigation.ts`](frontend/src/config/navigation.ts)) backed by FastAPI + DuckDB/Parquet/SQLite queries:

| Section | View | Route | Focus |
| :--- | :--- | :--- | :--- |
| **🏠 Overview** | **Executive Overview** | `/` | Portfolio-wide demand, revenue, KPI comparisons & planning intelligence |
| **🔎 Data Intelligence** | **Data Health** | `/data-health` | Data quality scorecards, validation checks & audited cleaning ledger |
| | **Demand Explorer** | `/demand` | Historical demand patterns, seasonality & ordering-cycle analysis |
| | **Anomaly Monitor** | `/anomalies` | Classification of data errors vs real business events with evidence |
| | **Stockouts & Lost Sales** | `/stockouts` | Observed shipments vs reconstructed unconstrained demand |
| **📈 Forecast Intelligence** | **Forecast & Accuracy** | `/forecast` | Point & probabilistic quantile forecasts (`P10`/`P50`/`P90`) & backtest metrics |
| | **Macro Lead / Lag** | `/macro-drivers` | Macroeconomic correlations, lead/lag matrices & driver stability |
| | **Product Lifecycle** | `/lifecycle` | Product launches, predecessor replacements & end-of-life exposure |
| **🎛️ Planning & Decisions** | **What-if Simulation** | `/simulation` | Direct demand shocks & frozen-model macroeconomic scenario simulation |
| | **Procurement Plan** | `/procurement` | Planner-supplied lead-time procurement & uncertainty safety buffers |
| | **Planner Exceptions** | `/exceptions` | Prioritized exception queue with authenticated audit trail & case resolution |
| **📥 Resources** | **Data Downloads** | `/downloads` | Export cleaned datasets, forecast intervals & validated submission CSVs |

---

## ⚡ Quick Start

### 📋 Prerequisites
- **Python 3.11** and **Node.js 24**
- Place the **7 original competition CSVs** inside `backend/data/raw/`:
  `train.csv` · `test.csv` · `sku_master.csv` · `events_calendar.csv` · `inventory_stockouts.csv` · `macro_indicators.csv` · `sample_submission.csv`

> [!WARNING]
> **Keep private data, tokens, and generated artifacts outside Git.**  
> Never commit `backend/data/raw/`, `backend/outputs/`, `backend/logs/`, `.env` files, or competition predictions (`submission.csv`).

### 1️⃣ Install Dependencies (Windows PowerShell)

```powershell
# Backend virtual environment
cd backend
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.lock.txt

# Frontend dependencies
cd ../frontend
npm ci
cd ..
```

### 2️⃣ Run Pipeline Stages (Fresh Checkout Only)

> [!TIP]
> **Live Demo Rule:** Do **not** rerun completed stages during a live demonstration. Preserve existing `backend/outputs/` artifacts and the SQLite workflow database (`exception_workflow.sqlite3`). Only run the pipeline below on a fresh checkout without artifacts, verifying each stage manifest before proceeding.

<details>
<summary>🛠️ <strong>Stage-by-Stage Pipeline Commands (Click to expand)</strong></summary>

From `backend/`:

```powershell
.venv\Scripts\python.exe -m app.pipeline.ingestion.runner
.venv\Scripts\python.exe -m app.pipeline.cleaning.runner
.venv\Scripts\python.exe -m app.pipeline.anomalies.runner
.venv\Scripts\python.exe -m app.pipeline.features.runner
.venv\Scripts\python.exe -m app.pipeline.forecasting.reports --allow-provisional
.venv\Scripts\python.exe -m app.pipeline.forecasting.runner --allow-provisional
```

</details>

### 3️⃣ Launch the Control Tower

<table>
<tr>
<th width="50%">💻 Local Windows Workspace</th>
<th width="50%">🐳 Docker Compose (Optional)</th>
</tr>
<tr>
<td>

From the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/start-local.ps1
```

- 🖥️ **Dashboard:** `http://127.0.0.1:5173`
- 📚 **API Docs (Swagger):** `http://127.0.0.1:8000/docs`
- 🔐 **Auth Token:** Generated & copied to your clipboard automatically (**do not share**)
- ℹ️ Reuses or checks ports `8000` and `5173`

</td>
<td>

Set a local token (`>= 32` printable non-space characters):

```powershell
$env:CELERIS_EXCEPTION_TOKEN = "your-32+-char-local-exception-token"
docker compose up --build
```

- 🖥️ **Dashboard:** `http://127.0.0.1:8080`
- 🔌 Mounts `./backend/data`, `./backend/outputs`, `./backend/logs`
- ℹ️ Requires network access to install pinned dependencies during image build

</td>
</tr>
</table>

---

## 📊 Measured Development Run (November 28, 2026)

<details open>
<summary>📈 <strong>Pipeline Scale, Evaluation & Database Metrics</strong></summary>

| Stage / Dimension | Measured Result |
| :--- | :--- |
| 📁 **Source Ingestion** | `7` source files · `313,085` source records |
| 🧹 **Sales Cleaning** | `248,248` historical sales records → `235,034` eligible transactions (`3,682` duplicates removed, `9,532` unresolved) |
| 🚨 **Stockout Reconstruction** | `4,760` confirmed stockouts · net comparable demand adjustment `+89,964` units |
| 🧬 **Feature Engineering** | `1,962,576` training feature rows across `56` partitions · `146` features · `5` rolling evaluation folds |
| 🎯 **Inference Scope** | `58,219` inference keys preserved (`595` unique SKUs × `6` regions, `Nov 2026 – May 2028`) |
| 🛡️ **Exception Engine** | `386,068` cases/observations across `70,135` analytical groups · `4` high-priority, `0` critical (`5/6` sources collected; procurement not selected) |
| 🗄️ **SQLite Workflow Store** | WAL mode + priority-aware composite indexes · integrity & FK checks passed · size `1,211.70 MiB` → `1,304.36 MiB` (`+7.65%`) |

</details>

### 📉 Forecast Evaluation (Holdout Fold)

| Metric | Recorded Result | Notes |
| :--- | :---: | :--- |
| **Holdout WAPE** | `38.48%` | Configured threshold is `30.00%` |
| **Holdout Signed Bias** (`pred − actual`) | `+2.70%` | Within `±15.0%` review guard |
| **Holdout Evaluation Coverage** | `100%` | `55,448` scored observations |

> [!NOTE]
> The holdout WAPE exceeds the configured `30.00%` threshold and is **not** a leaderboard score. The existing forecast was retained for the submission-ready scope rather than retrained against the observed holdout.

<details>
<summary>⚡ <strong>Local Exception API Latency Benchmarks (Up to 346x Speedup)</strong></summary>

Measured warm sequential local HTTP latencies against the actual workflow database (`10` baseline requests; `50` optimized requests for case lists; `20` requests for remaining endpoints after restart):

| Exception Endpoint | Original Mean (ms) | Optimized Mean (ms) | Optimized P95 (ms) | Speedup |
| :--- | :---: | :---: | :---: | :---: |
| `Status` | `767.83` | `39.223` | `41.499` | **19.58×** |
| `Summary` | `1,431.83` | `4.138` | `5.291` | **346.02×** |
| `Cases (50 rows)` | `467.61` | `47.920` | `51.958` | **9.76×** |
| `Cases (500 rows)` | `549.99` | `99.274` | `141.680` | **5.54×** |
| `High-priority cases` | `363.87` | `3.857` | `4.677` | **94.35×** |
| `Demand anomaly cases` | `502.71` | `30.270` | `33.478` | **16.61×** |
| `Cases (offset 100,000)` | `1,049.47` | `57.239` | `65.753` | **18.33×** |
| `Run history` | `770.21` | `38.817` | `45.012` | **19.84×** |

*Note: These are warm local HTTP measurements, not a production load test. Cold-cache requests and post-mutation summary recalculations are more expensive, and cache invalidation assumes writes flow through the application's audited mutation contract.*

</details>

---

## 🧪 Verification & Testing

| Suite | Recorded Result | Command |
| :--- | :---: | :--- |
| 🐍 **Backend Regression (`pytest`)** | **1,357 passed** *(incl. 380 exception & 9 cache tests; 1 Starlette deprecation warning)* | `cd backend && .venv\Scripts\python.exe -m pytest tests -q --tb=short` |
| ⚛️ **Frontend Build (`tsc -b && vite build`)** | **Passed** *(2,944 modules transformed)* | `cd frontend && npm ci && npm run build` |
| 🧹 **Frontend Lint (`eslint`)** | **Passed** *(manual browser acceptance pending)* | `cd frontend && npm run lint` |

<details>
<summary>🎬 <strong>6-Step Live Demonstration Walkthrough</strong></summary>

1. **Executive & Data Health:** Open the dashboard (`http://127.0.0.1:5173`) and inspect executive KPIs, cleaning audit lineage, and demand history.
2. **Anomalies, Forecasts & Lifecycle:** Review anomaly evidence, forecast accuracy metrics, lifecycle exposure, and stockout recovery charts.
3. **What-if & Macro Simulation:** Inspect scenario controls; clearly distinguish unavailable macro inputs from zero values.
4. **Procurement Intelligence:** Review planner-supplied inventory input requirements (no genuine inventory plan was selected in the measured run).
5. **Planner Exceptions:** Authenticate locally with the clipboard token and inspect the summary, high-priority filter, case evidence, and audit history without mutating the snapshot.
6. **Data Downloads:** Inspect downloadable artifacts and the validated forecast CSV; confirm clean browser console and network behavior.

</details>

---

## 📦 Submission & Validation

The frozen submission artifact (`submission.csv`) is **generated output kept outside Git** and delivered separately through the authorized competition channel.

<details>
<summary>✅ <strong>Frozen Submission Fingerprint & Revalidation Script</strong></summary>

| Metric | Recorded Value |
| :--- | :--- |
| **Schema** | `Date,SKU_ID,Region,Units_Sold_Forecast` |
| **Prediction Rows** | `58,219` (`595` unique SKUs · `6` regions · `Nov 2026 – May 2028`) |
| **Total Predicted Units** | `2,769,453` (`4,466` zero predictions) |
| **File Size** | `1,888,268` bytes |
| **SHA-256** | `46c3c57402a1737a95fa9a31d8be741e02a43177c9b65091c515a77379ddc6aa` |

Verify hash from the repository root:

```powershell
(Get-FileHash submission.csv -Algorithm SHA256).Hash
```

Validate any exported prediction CSV against `test.csv` (checks exact normalized keys, rejects duplicates/NaNs/negatives/non-integers, preserves original `test.csv` order, never overwrites existing output):

```powershell
python scripts/validate_submission.py backend/data/raw/test.csv PATH_TO_PREDICTIONS.csv submission.revalidated.csv
```

</details>

---

## 🚧 Known Limitations & Release Status

- **Provisional prototype:** Historical availability, event contracts, lifecycle contracts, and stockout source coverage remain unverified; unknown demand remains unknown.
- **Macro simulation availability:** No macro features were selected in the measured feature run, so macro simulation may be unavailable depending on feature artifacts.
- **Planner-supplied procurement:** Procurement inputs must be supplied by a planner; automatic purchase orders, automatic inventory actions, and automatic forecast mutations remain disabled.
- **Holdout accuracy & security:** Holdout WAPE (`38.48%`) exceeds the configured `30.00%` threshold; the local bearer mechanism is for local demonstration only (not production authentication).
- **Acceptance status:** Final browser acceptance, container deployment acceptance, concurrent-write scalability, external leaderboard scores, and competition acceptance are not yet established.

### 🔖 Release Checkpoints
- `v1.0.0-hackathon` (`9ea05d4`) — Release documentation & submission freeze
- `03d14d0` — Revision-aware exception summary caching & invalidation tests
- `c78dc67` — Bounded immutable publication metadata projections
- `a911e42` — Priority-aware composite SQLite indexes for exception pagination
