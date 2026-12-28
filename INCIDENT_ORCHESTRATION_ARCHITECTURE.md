# DisasterMind — Incident Orchestration Architecture

## End-to-End Automated Pipeline
```text
MonitoredRegion Risk Escalation / Simulation
  ├── state == WARNING -> Record Developing Threat + Alert (No Incident, No Stock Reserve)
  └── state == ACTIVE_INCIDENT
        -> ensure_incident_for_region() [Idempotent]
        -> IncidentWorkflow (v1, unique per incident_id)
            1. detection
            2. impact_assessment (run_spatial_impact_assessment; blocks if population == 0)
            3. demand_forecasting (generate_demand_forecasts: baseline | xgboost | lightgbm)
            4. logistics_optimization (OR-Tools GLOP + NetworkX closures; records infeasibility)
            5. agent_orchestration (LangGraph 8-agent graph; pauses before response_coordinator)
            6. human_approval (Commander/Admin HITL -> reserves stock & completes)
```

## Database Changes
- Migration [0010_incident_orchestration.py](file:///c:/Users/avane/OneDrive/Desktop/Projects/First_Link/backend/alembic/versions/0010_incident_orchestration.py) adds `incident_workflows` with `UniqueConstraint("incident_id", "workflow_version")` and per-stage JSON state (`stages_json`).

## API Endpoints Added
- `GET /api/v1/incidents/{incident_id}/workspace` — Unified 10-section incident workspace payload.
- `POST /api/v1/incidents/{incident_id}/orchestrate` — Idempotent orchestration & `retry_from_stage` support.
- `POST /api/v1/incidents/{incident_id}/workflow/decide` — Commander/Admin HITL approval/rejection.
