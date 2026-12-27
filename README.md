# DisasterMind

**Multi-Disaster AI Intelligence and Emergency Response Platform**

DisasterMind is an extensible, AI-powered disaster intelligence and emergency logistics coordination platform. It combines geospatial flood intelligence, deterministic ML demand forecasting, Google OR-Tools logistics optimization, and a LangGraph multi-agent orchestration layer with mandatory human-in-the-loop approval.

## Architecture Overview
- **Backend**: Python 3.12+, FastAPI, SQLAlchemy 2, GeoAlchemy2, Alembic, PostgreSQL + PostGIS (or SQLite for local dev), Redis, Celery
- **AI / ML / Optimization**: Scikit-learn, XGBoost, LightGBM, Shapely, NetworkX, Google OR-Tools, MLflow, LangGraph
- **Frontend**: JavaScript (ES6+), React 18, Vite, Tailwind CSS, Zustand, React Router, Axios, Leaflet, Recharts

---

## Prerequisites
- **Python 3.12+** (tested on Python 3.13)
- **Node.js 20+** (tested on Node v22)
- **Git**
- *(Optional for full containerized stack)* **Docker Desktop** (PostgreSQL + PostGIS, Redis, MinIO)

---

## Option 1: Local Development Setup (Recommended — No Docker Required)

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

# 4. Run database migrations (creates disastermind.db with all tables)
alembic upgrade head

# 5. Start the FastAPI server
uvicorn app.main:app --reload --port 8000
```

> **Linux / macOS**: Replace `.\.venv\Scripts\Activate.ps1` with `source .venv/bin/activate`, and create `backend/.env` with `cat << 'EOF' > .env`.

Verify the backend is running by opening **http://127.0.0.1:8000/health** (should return `{"status":"ok", ...}`) or **http://127.0.0.1:8000/api/v1/docs**.

### 3. Frontend Setup (Open a Second Terminal)
```powershell
cd frontend
npm install
npm run dev
```

Open **http://localhost:5173** in your browser.

### 4. First-Time Login & Demo Data
1. On `/login`, click **Register Organization** to create your organization and admin account (a fresh database has no users).
2. After signing in, open **Live GIS Map** (`/map`) and click **Load Maharashtra Flood Demo** to seed the Kolhapur–Sangli flood scenario (`synthetic_demo` tagged).
3. You can then run **Impact Assessment**, **Demand Forecast** (`Baseline`, `XGBoost`, or `LightGBM`), **Logistics Optimization** (`OR-Tools`), **AI Agents** (8-agent LangGraph pipeline + Human Approval), and **Scenario Simulator**.

---

## Option 2: Full Stack with Docker Compose (PostgreSQL + PostGIS + Redis + MinIO)

```powershell
Copy-Item .env.example .env
# Edit .env and set a strong JWT_SECRET_KEY
docker compose up --build -d
docker compose exec backend alembic upgrade head
```

- **Frontend**: http://localhost:5173
- **Backend API Docs**: http://localhost:8000/api/v1/docs
- **MinIO Console**: http://localhost:9001

---

## Running Tests & Builds

```powershell
# Backend integration tests (Phases 1–8)
cd backend
.\.venv\Scripts\pytest.exe -v

# Frontend production build
cd frontend
npm run build
```

---

## Troubleshooting Common Setup Errors

| Error | Cause | Fix |
| :--- | :--- | :--- |
| **`Network Error` on Login/Register** | FastAPI backend is not running on port `8000`. | Start `uvicorn app.main:app --reload --port 8000` in `backend/` and verify `http://127.0.0.1:8000/health`. |
| **`500` or `503 DATABASE_UNAVAILABLE`** | `backend/.env` is missing (defaults to PostgreSQL on port `5432`) or migrations haven't run. | Create `backend/.env` with `DATABASE_URL=sqlite+pysqlite:///./disastermind.db` and run `alembic upgrade head`. |
| **`No module named ortools` / `langgraph` / `xgboost`** | Installed without optional dependency groups. | Run `pip install -e ".[dev,ml,agents]"` inside `backend/.venv`. |
| **PowerShell script execution blocked on `Activate.ps1`** | Windows ExecutionPolicy restricts `.ps1` scripts. | Run binaries directly without activating: `.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000`. |
