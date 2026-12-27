# DisasterMind

**Multi-Disaster AI Intelligence and Emergency Response Platform**

DisasterMind is an extensible, AI-powered disaster intelligence and emergency logistics coordination platform. It combines PostGIS geospatial intelligence, deterministic ML demand forecasting, Google OR-Tools logistics optimization, and a LangGraph multi-agent orchestration layer with mandatory human-in-the-loop approval.

## Architecture Overview
- **Backend**: Python 3.12+, FastAPI, SQLAlchemy 2, GeoAlchemy2, Alembic, PostgreSQL + PostGIS, Redis, Celery
- **AI / ML / Optimization**: Scikit-learn, XGBoost, LightGBM, GeoPandas, Shapely, NetworkX, Google OR-Tools, MLflow, LangGraph
- **Frontend**: JavaScript (ES6+), React, Vite, Tailwind CSS, Zustand, React Router, Axios, MapLibre GL / Leaflet, Recharts

## Quick Start (Docker)
1. Copy `.env.example` to `.env` and update secrets.
2. Start the stack:
   ```bash
   docker compose up --build
   ```
3. Run database migrations:
   ```bash
   docker compose exec backend alembic upgrade head
   ```

## Local Development (Without Docker)
### Backend
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

### Tests
- Backend: `cd backend && pytest`
- Frontend: `cd frontend && npm test`
