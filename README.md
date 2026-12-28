# DisasterMind

**Continuous Multi-Hazard Environmental Intelligence & Emergency Response Platform**

DisasterMind is an extensible disaster intelligence and emergency logistics coordination platform. It combines continuous environmental monitoring (Open-Meteo Weather, Open-Meteo GloFAS Flood API, and Copernicus EMS RSS), multi-hazard risk assessment, geospatial impact assessment, ML demand forecasting, Google OR-Tools logistics optimization, and an 8-agent LangGraph orchestration pipeline with mandatory human-in-the-loop approval.

---

## Automated Response Workflow

```mermaid
flowchart LR
  A["External Feeds / Simulator\n(Open-Meteo, GloFAS, Copernicus)"] --> B["Risk Engine\n(NORMAL / WARNING / ACTIVE_INCIDENT / UNKNOWN)"]
  B -->|ACTIVE_INCIDENT| C["Incident Orchestrator\n(Deduplicated Incident)"]
  C --> D["Spatial Impact Assessment"]
  D --> E["ML Demand Forecasting\n(Baseline / XGBoost / LightGBM)"]
  E --> F["OR-Tools Logistics Optimization"]
  F --> G["LangGraph 8-Agent Pipeline"]
  G --> H["Human Commander Approval"]
```

- When observations are missing or older than 2 hours, regions report **`UNKNOWN`** (never silently defaulting to `LOW` or `NORMAL`).
- Forecasts (e.g. next-24h precipitation, GloFAS forecast discharge) are explicitly tagged `forecast` and never presented as observed emergencies.
- Simulated data is isolated and tagged `SIMULATED`; resetting simulation data removes only simulator-created records while preserving the Maharashtra demo and live data.

---

## Real vs. Simulated Data Sources

| Component / Feed | Status in Repo | Data Classification | Notes |
| --- | --- | --- | --- |
| **Open-Meteo Weather API** | Live HTTP connector | `live` / `forecast` | Computes true `(now-24h, now]`, `(now-72h, now]`, and `(now, now+24h]` windows using hourly timestamps and `utc_offset_seconds`. Preserves real `0.0` values and skips `None`. |
| **Open-Meteo GloFAS Flood API** | Live HTTP connector | `live` / `forecast` / `historical` | Separates observed vs. forecast `river_discharge` by date and compares against a same-season historical baseline from 1 year ago. |
| **Copernicus EMS Rapid Mapping RSS** | Live HTTP connector | `live` | Filters activations matching the monitored region (`copernicus_ems_regional_activations`) and labels the full feed count as `copernicus_ems_global_activations`. |
| **IMD / CWC** | Configurable connector | `unconfigured` unless URL set | Status is reported as `unconfigured` when `IMD_ENDPOINT_URL` / `CWC_ENDPOINT_URL` are unset; never fabricates observations. |
| **Maharashtra Flood Demo** | Seeded demo | `synthetic_demo` | Loaded manually from the Live GIS Map for Sangli–Kolhapur demonstration; preserved across simulator resets. |
| **Disaster Simulator** | Isolated simulation | `simulated` | Injects synthetic observations to exercise `WARNING` → `ACTIVE_INCIDENT` → full orchestration → `RECOVERY`. |
| **ML Demand Models** | Trained on synthetic data | `synthetic_demo` / `model_predicted_risk` | Baseline, XGBoost, and LightGBM models produce estimates with confidence intervals, not confirmed field requirements. |

---

## Prerequisites

- **Python 3.12+** (tested on Python 3.13)
- **Node.js 20+** (tested on Node v22)
- **Git**
- *(Optional for background scheduling & PostGIS)* **Docker Desktop** (PostgreSQL + PostGIS, Redis, Celery Worker, Celery Beat, MinIO)

---

## Option 1: Local Development Setup (No Docker / No Redis Required)

### 1. Clone the Repository
```powershell
git clone https://github.com/Avaneeshkulkarni/First_Link-.git
cd First_Link-
```

### 2. Backend Setup (Windows PowerShell)
```powershell
cd backend

# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install core, dev, ML, and LangGraph dependencies
pip install -e ".[dev,ml,agents]"

# 3. Create backend/.env for local SQLite development
@"
APP_NAME=DisasterMind
APP_ENV=development
DEBUG=true
DATABASE_URL=sqlite+pysqlite:///./disastermind.db
JWT_SECRET_KEY=dev-local-secret-change-in-production-32chars
LLM_PROVIDER=mock
"@ | Out-File -FilePath .env -Encoding utf8

# 4. Run database migrations
alembic upgrade head

# 5. Start the FastAPI server
uvicorn app.main:app --reload --port 8000
```

> **Linux / macOS**: Replace `.\.venv\Scripts\Activate.ps1` with `source .venv/bin/activate`.

Verify the backend at **http://127.0.0.1:8000/health** or **http://127.0.0.1:8000/api/v1/docs**.

### 3. Frontend Setup (Second Terminal)
```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

### 4. Using Local Mode Without Redis / Celery
1. On `/login`, register an organization and admin user (or sign in to an existing account).
2. Because Redis and Celery Beat are not running in local SQLite mode, click **Sync Live Monitoring** on the Dashboard (`/`) to manually seed default monitored Indian regions and ingest live Open-Meteo, GloFAS, and Copernicus EMS data.
3. The Dashboard automatically refreshes every **60 seconds** and displays data age alongside **`LIVE`**, **`SIMULATED`**, or **`STALE`** badges.
4. To test the end-to-end automated pipeline without a real disaster, open **Simulator** (`/simulator`) to inject a simulated scenario, or open **Live GIS Map** (`/map`) and click **Load Maharashtra Flood Demo**.

---

## Option 2: Full Stack with Docker Compose (PostGIS + Redis + Celery Beat)

```powershell
Copy-Item .env.example .env
# Edit .env and set a strong JWT_SECRET_KEY
docker compose up --build -d
docker compose exec backend alembic upgrade head
```

This starts `postgres` (PostGIS), `redis`, `minio`, `backend`, `worker`, `beat` (15-minute scheduled ingestion of `app.workers.tasks.run_continuous_monitoring_cycle`), and `frontend`.

- **Frontend**: http://localhost:5173
- **Backend API Docs**: http://localhost:8000/api/v1/docs
- **MinIO Console**: http://localhost:9001

---

## Running Tests & Builds

```powershell
# Backend unit & integration tests
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend production build
cd ..\frontend
npm run build
```
