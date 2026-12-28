# DisasterMind — Testing & Verification Report

**Date**: 2026-12-28  
**Backend Test Command**: `cd backend && .\.venv\Scripts\pytest.exe -v`  
**Frontend Build Command**: `cd frontend && npm run build`

## Automated Test Results
- **Backend (`pytest`)**: **12 passed, 0 failed** in `79.01s`.
- **Alembic Migrations**: `alembic upgrade head` succeeded cleanly from `0001_initial_auth_and_audit` through `0009_continuous_monitoring_and_states` on SQLite.
- **Frontend (`vite build`)**: Production bundle built cleanly (`dist/` generated in `90s`).

## Continuous Monitoring & Lifecycle Scenarios Verified (`test_continuous_monitoring_and_lifecycle.py`)
1. **Test 1 — Normal Monitoring**: Seeded 4 real Indian regions (`is_simulated=False`), synced mocked Open-Meteo, GloFAS, and Copernicus feeds, and verified `24` multi-hazard `RiskAssessment` rows (`4 regions x 6 hazards`) and dashboard overview KPIs with zero active incidents.
2. **Test 2 — Developing Threat**: Triggered `increasing_rainfall` simulation (`NORMAL -> WARNING`), verified region flagged under `developing_threats` and `Alert` generated.
3. **Test 3 — Active Disaster**: Registered real warehouse & stock, triggered `flood` simulation (`ACTIVE_INCIDENT`), executed LangGraph 8-agent pipeline (`waiting_approval`), and approved via RBAC-protected `/agents/runs/{id}/resume` (`completed`).
4. **Test 4 — Failure Handling**: Simulated `httpx.TimeoutException` on Open-Meteo & GloFAS; verified `connector_status == "unavailable"` with zero fabricated observations.
5. **Test 5 — Recovery & Isolated Reset**: Transitioned simulated regions to `RECOVERY`, then ran `POST /monitoring/simulate/reset` and verified all 4 real monitored regions remained intact.

## Starting Services & Testing Manually
1. **Backend**: `cd backend && .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000`
2. **Frontend**: `cd frontend && npm run dev`
3. **Normal Monitoring**: Sign in at `http://localhost:5173/login` (`admin@mhsdma.gov.in` / `DisasterMind@123`) and click **Sync Live Monitoring** on the Dashboard.
4. **Disaster Simulation**: Open **Scenario Sim** (`/scenarios`), select a preset (`Increasing Rainfall`, `Flood`, `Cyclone`, `Landslide`, `Recovery`), click **Trigger Simulation**, and click **Reset Sim** to clear simulated data without affecting real regions.
