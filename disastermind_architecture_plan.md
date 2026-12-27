# DisasterMind — Technical Architecture & Implementation Plan

## 1. Workspace & Environment Inspection

Inspection of `c:\Users\avane\OneDrive\Desktop\Projects\First_Link` and local runtime tooling yielded:

| Check | Result | Implication |
| :--- | :--- | :--- |
| Workspace contents | Empty directory | Clean slate; we will initialize Git, backend, frontend, ML, and infra from scratch. |
| Git repository | None (`No git repo`) | Initialize `git` in Phase 1 with `.gitignore` covering `.env`, `node_modules`, `.venv`, model artifacts, and raster caches. |
| Python | `Python 3.13.7` | Modern runtime; note that some geospatial/ML wheels (`rasterio`, `geopandas`, `ortools`, `xgboost`, `lightgbm`) require careful version pinning on Python 3.13 Windows vs. Linux Docker containers. |
| Node.js | `v22.14.0` | Ready for Vite + React (JavaScript ES6+) + Vitest. |
| Docker | Not found on `PATH` | Either Docker Desktop is not installed/running or not on `PATH`. We will provide `docker-compose.yml` for containerized PostgreSQL/PostGIS, Redis, MinIO, MLflow, backend, Celery worker, and frontend, **plus** documented native/fallback local execution instructions if Docker is unavailable during early phases. |

---

## 2. Final Technical Architecture

DisasterMind uses a **Modular Monolith** backend with **independently executable Celery workers**, a **React + Vite (JavaScript ES6+)** GIS command-center frontend, and **PostgreSQL + PostGIS** as the single source of truth.

```mermaid
flowchart TB
    subgraph Client["Frontend (React 18 + Vite + JS ES6+ + Tailwind + Zustand)"]
        UI["17 Command Center Pages"]
        Map["MapLibre GL / React Leaflet GIS"]
        Charts["Recharts Analytics"]
        WS["WebSocket / Polling Client"]
    end

    subgraph API["FastAPI Modular Monolith (/api/v1)"]
        Auth["Auth & RBAC (JWT + Org Isolation)"]
        Routers["17 Versioned REST Routers + WS"]
        DisasterReg["Disaster Module Registry (Flood | Cyclone | Earthquake | Wildfire)"]
        SimEngine["Scenario Simulator (Isolated Snapshot/Rollback)"]
    end

    subgraph Engines["Deterministic & AI Engines"]
        GIS["GIS Engine (GeoPandas, Shapely, Rasterio, NetworkX)"]
        ML["ML Engine (Baseline, XGBoost, LightGBM + MLflow)"]
        Opt["Optimization Engine (Google OR-Tools + NetworkX)"]
        Agents["LangGraph Multi-Agent Orchestrator (8 Agents + HITL)"]
        LLM["Configurable LLM Provider Interface"]
    end

    subgraph Async["Background Processing & Data"]
        Celery["Celery Workers (Ingestion, ML, Optimization, Agents)"]
        Redis[("Redis (Broker, Cache, PubSub)")]
        PG[("PostgreSQL + PostGIS")]
        S3[("S3-Compatible Storage (MinIO / AWS S3)")]
        MLflow[("MLflow Tracking Server")]
    end

    Client -->|HTTPS / WSS| API
    API --> DisasterReg
    API --> SimEngine
    API -->|Enqueue| Redis
    Redis --> Celery
    Celery --> GIS
    Celery --> ML
    Celery --> Opt
    Celery --> Agents
    Agents --> LLM
    Agents -->|Deterministic Tool Calls| GIS
    Agents -->|Deterministic Tool Calls| ML
    Agents -->|Deterministic Tool Calls| Opt
    API --> PG
    Celery --> PG
    GIS --> S3
    ML --> MLflow
    ML --> S3
```

### Core Architectural Principles
1. **Strict Separation of Concerns**:
   - **LLMs never perform arithmetic, inventory mutations, or routing/allocation math.** They interpret reports, coordinate workflows, synthesize provenance, and explain trade-offs via structured tool calls.
   - **Deterministic Engines** (`GIS`, `ML`, `OR-Tools`) own all exposure, demand, accessibility, and allocation calculations.
2. **Human-in-the-Loop (HITL) Safety**:
   - No operational response plan, stock allocation, or vehicle dispatch is executed automatically. LangGraph pauses at an explicit approval checkpoint (`approvals` table) requiring an authorized officer's sign-off.
3. **Simulation Isolation**:
   - Scenario simulations clone relevant incident/inventory/network state into an in-memory or ephemeral transaction context (`scenarios` table stores parameters + diff results) and **never** mutate live `inventory`, `vehicles`, or `incidents`.
4. **Provenance & Synthetic-vs-Observed Transparency**:
   - Every observation, impact estimate, and demand forecast carries `data_source_type` (`observed`, `forecast`, `synthetic_demo`), `source_name`, `observed_at`, `ingested_at`, and `confidence_score`.
5. **Disaster Extensibility**:
   - Shared platform services (incidents, areas, warehouses, inventory, vehicles, optimization, approvals, analytics) are disaster-agnostic. Disaster-specific logic lives behind `BaseDisasterModule` plugins registered at startup.

---

## 3. Detailed Project Directory Structure

```text
DisasterMind/
├── .github/
│   └── workflows/
│       ├── backend-ci.yml
│       └── frontend-ci.yml
├── docs/
│   ├── architecture.md
│   ├── api-conventions.md
│   ├── datasets-maharashtra.md
│   └── deployment-aws.md
├── infra/
│   ├── docker/
│   │   ├── backend.Dockerfile
│   │   ├── worker.Dockerfile
│   │   └── frontend.Dockerfile
│   ├── nginx/
│   │   └── default.conf
│   └── aws/
│       └── ecs-terraform-notes.md
├── backend/
│   ├── alembic/
│   │   ├── versions/
│   │   └── env.py
│   ├── alembic.ini
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py                      # FastAPI app factory, lifespan, middleware
│   │   ├── core/
│   │   │   ├── config.py                # Pydantic Settings (env vars)
│   │   │   ├── database.py              # Async/Sync SQLAlchemy + PostGIS session
│   │   │   ├── security.py              # JWT, password hashing (bcrypt/argon2), RBAC
│   │   │   ├── logging.py               # Structured JSON logging + correlation IDs
│   │   │   ├── exceptions.py            # Consistent error envelope & handlers
│   │   │   └── storage.py               # S3/MinIO client abstraction
│   │   ├── models/                      # SQLAlchemy ORM + GeoAlchemy2 models
│   │   │   ├── __init__.py
│   │   │   ├── auth.py                  # organizations, users, roles
│   │   │   ├── geography.py             # areas, shelters, road_segments
│   │   │   ├── incident.py              # incidents, incident_areas, hazard_observations, field_reports
│   │   │   ├── intelligence.py          # impact_assessments, demand_forecasts, data_sources
│   │   │   ├── logistics.py             # warehouses, commodities, inventory, inventory_transactions, vehicles
│   │   │   ├── operations.py            # response_plans, allocations, deliveries, approvals
│   │   │   ├── agents.py                # agent_runs, agent_events
│   │   │   └── governance.py            # scenarios, audit_logs
│   │   ├── schemas/                     # Pydantic v2 request/response schemas
│   │   ├── api/
│   │   │   ├── deps.py                  # Auth, org-isolation, DB, pagination deps
│   │   │   └── v1/
│   │   │       ├── router.py            # Aggregates all 17 routers
│   │   │       ├── auth.py
│   │   │       ├── users.py
│   │   │       ├── incidents.py
│   │   │       ├── disaster_modules.py
│   │   │       ├── geospatial.py
│   │   │       ├── impact.py
│   │   │       ├── demand.py
│   │   │       ├── warehouses.py
│   │   │       ├── inventory.py
│   │   │       ├── vehicles.py
│   │   │       ├── logistics.py
│   │   │       ├── optimization.py
│   │   │       ├── agents.py
│   │   │       ├── scenarios.py
│   │   │       ├── approvals.py
│   │   │       ├── analytics.py
│   │   │       └── reports.py
│   │   ├── disaster_modules/            # Extensible disaster plugin architecture
│   │   │   ├── base.py                  # BaseDisasterModule ABC & contracts
│   │   │   ├── registry.py              # Module registration & lookup
│   │   │   ├── flood/                   # FIRST COMPLETE IMPLEMENTATION
│   │   │   │   ├── module.py
│   │   │   │   ├── ingestion.py         # IMD, CWC, NASA GPM, Copernicus GFM adapters
│   │   │   │   ├── exposure.py          # Flood depth/extent + WorldPop intersection
│   │   │   │   ├── accessibility.py     # Road inundation & bridge closure rules
│   │   │   │   └── demand_rules.py      # Flood-specific commodity multipliers
│   │   │   ├── cyclone/                 # Contract stub (Phase 8+ ready)
│   │   │   ├── earthquake/              # Contract stub (Phase 8+ ready)
│   │   │   └── wildfire/                # Contract stub (Phase 8+ ready)
│   │   ├── services/                    # Business logic & deterministic services
│   │   │   ├── incident_service.py
│   │   │   ├── inventory_service.py     # Transactional locking, no negative stock
│   │   │   ├── gis_service.py           # PostGIS, GeoPandas, Shapely, Rasterio
│   │   │   ├── routing_service.py       # NetworkX weighted road graph & accessibility
│   │   │   ├── optimization_service.py  # Google OR-Tools VRP/LP/MIP + baselines
│   │   │   ├── scenario_service.py      # Isolated what-if simulation & plan diffing
│   │   │   └── analytics_service.py
│   │   ├── ml/                          # ML pipelines & model registry
│   │   │   ├── features/                # Feature engineering (spatial + temporal)
│   │   │   ├── demand/
│   │   │   │   ├── baseline.py          # Transparent rule/linear baseline
│   │   │   │   ├── gbm_forecaster.py    # XGBoost / LightGBM multi-commodity model
│   │   │   │   └── evaluate.py          # MAE, RMSE, MAPE, MLflow logging
│   │   │   └── accessibility/
│   │   │       └── road_risk_model.py   # Road flood-risk classifier
│   │   ├── agents/                      # LangGraph Multi-Agent System
│   │   │   ├── state.py                 # Typed AgentState & checkpoint schema
│   │   │   ├── llm_provider.py          # Configurable LLM interface (OpenAI/Gemini/Anthropic/Mock)
│   │   │   ├── tools/                   # Structured backend tool wrappers
│   │   │   ├── nodes/                   # 8 specialized agent nodes
│   │   │   ├── graph.py                 # LangGraph StateGraph + HITL interrupt
│   │   │   └── runner.py                # Execution, retry, event logging
│   │   └── workers/                     # Celery app & tasks
│   │       ├── celery_app.py
│   │       └── tasks.py
│   └── tests/
│       ├── conftest.py
│       ├── unit/
│       ├── integration/
│       └── benchmarks/                  # Optimizer comparison (Nearest, Priority, Static, Dynamic)
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api/                         # Axios client, interceptors, endpoint modules
│       ├── store/                       # Zustand stores (auth, incident, map, theme, ui)
│       ├── hooks/
│       ├── components/
│       │   ├── layout/                  # Command shell, sidebar, topbar, theme toggle
│       │   ├── map/                     # MapLibre/Leaflet layers, controls, legends
│       │   ├── charts/                  # Recharts wrappers
│       │   └── common/                  # Tables, badges, provenance tags, empty/error states
│       ├── pages/                       # All 17 required pages
│       └── tests/                       # Vitest component & store tests
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 4. Core Database Schema & Entity Relationships

All tables use `UUID` primary keys, `created_at` / `updated_at` timestamps, and `organization_id` foreign keys where multi-tenant/org-level isolation applies. Geospatial columns use **PostGIS** (`SRID 4326` for storage/GeoJSON, `SRID 32643` / UTM 43N or `geography` cast for accurate distance/area calculations in Maharashtra).

### Entity-Relationship Overview

```mermaid
erDiagram
    organizations ||--o{ users : employs
    roles ||--o{ users : assigned
    organizations ||--o{ incidents : owns
    organizations ||--o{ warehouses : operates
    organizations ||--o{ vehicles : owns

    incidents ||--o{ incident_areas : affects
    areas ||--o{ incident_areas : mapped_to
    incidents ||--o{ hazard_observations : records
    incidents ||--o{ field_reports : receives
    incidents ||--o{ impact_assessments : generates
    incidents ||--o{ demand_forecasts : requires
    incidents ||--o{ response_plans : coordinates
    incidents ||--o{ agent_runs : executes
    incidents ||--o{ scenarios : simulates

    warehouses ||--o{ inventory : stores
    commodities ||--o{ inventory : tracked_in
    inventory ||--o{ inventory_transactions : logs

    response_plans ||--o{ allocations : contains
    response_plans ||--o{ deliveries : dispatches
    response_plans ||--o{ approvals : requires
    warehouses ||--o{ allocations : sources
    areas ||--o{ allocations : targets
    commodities ||--o{ allocations : allocates
    vehicles ||--o{ deliveries : executes

    agent_runs ||--o{ agent_events : emits
```

### Schema Highlights & Constraints

1. **Identity & RBAC**:
   - `organizations (id, name, slug, region_code, is_active)`
   - `roles (id, name, permissions_json)` — e.g., `admin`, `commander`, `logistics_officer`, `analyst`, `field_responder`, `viewer`.
   - `users (id, organization_id FK, role_id FK, email UNIQUE, password_hash, full_name, is_active)`
2. **Geography & Infrastructure**:
   - `areas (id, name, admin_level, parent_id FK, population, households, vulnerable_population, geom GEOMETRY(MultiPolygon, 4326), centroid GEOMETRY(Point, 4326))` — GIST index on `geom`, `centroid`.
   - `shelters (id, organization_id FK, area_id FK, name, capacity, current_occupancy, status, geom GEOMETRY(Point, 4326))`
   - `road_segments` (supporting table for GIS/NetworkX): `(id, osm_id, name, road_class, length_m, max_speed_kmh, status, flood_threshold_m, geom GEOMETRY(LineString, 4326))`
3. **Incidents & Observations**:
   - `incidents (id, organization_id FK, disaster_type, title, region_name, severity, status, started_at, closed_at, bounding_geom GEOMETRY(Polygon, 4326), metadata_json)`
   - `incident_areas (id, incident_id FK, area_id FK, impact_status, observed_severity, UNIQUE(incident_id, area_id))`
   - `hazard_observations (id, incident_id FK, disaster_type, source_id FK, data_origin ENUM('observed','forecast','synthetic_demo'), metric_name, metric_value, unit, confidence, observed_at, geom GEOMETRY(Geometry, 4326), raw_payload JSONB)`
   - `field_reports (id, incident_id FK, area_id FK, reporter_id FK, title, description, report_type, urgency, verification_status, geom GEOMETRY(Point, 4326), attachments_json, reported_at)`
4. **Intelligence & Forecasting**:
   - `impact_assessments (id, incident_id FK, area_id FK, assessment_type ENUM('observed','predicted','synthetic_demo'), affected_population, high_risk_population, flooded_area_sqkm, road_disruption_pct, confidence_score, data_quality_flag, model_version, assessed_at)`
   - `demand_forecasts (id, incident_id FK, area_id FK, commodity_id FK, forecast_type ENUM('baseline','ml_xgboost','ml_lightgbm','synthetic_demo'), quantity_required, unit, priority_score, confidence_interval_low, confidence_interval_high, model_run_id, generated_at)`
5. **Logistics & Inventory (Transactional Safeguards)**:
   - `warehouses (id, organization_id FK, name, code, capacity_tons, status, geom GEOMETRY(Point, 4326))`
   - `commodities (id, code UNIQUE, name, category, unit, weight_kg_per_unit, volume_m3_per_unit, is_critical)`
   - `inventory (id, warehouse_id FK, commodity_id FK, quantity_available, quantity_reserved, reorder_threshold, CHECK (quantity_available >= 0), CHECK (quantity_reserved >= 0), UNIQUE(warehouse_id, commodity_id))`
   - `inventory_transactions (id, inventory_id FK, tx_type ENUM('inbound','outbound','reserve','release','adjustment'), quantity_delta, balance_after, reference_type, reference_id, performed_by FK, notes, created_at)` — All stock mutations use `SELECT ... FOR UPDATE` row locks.
   - `vehicles (id, organization_id FK, warehouse_id FK, registration_no UNIQUE, vehicle_type, capacity_kg, capacity_m3, status ENUM('available','dispatched','maintenance','unavailable'), current_geom GEOMETRY(Point, 4326))`
6. **Plans, Optimization & Approvals**:
   - `response_plans (id, incident_id FK, plan_name, status ENUM('draft','pending_approval','approved','rejected','executing','completed'), optimizer_mode, objective_value, fulfillment_pct, unmet_critical_demand, total_distance_km, estimated_time_min, is_feasible, infeasibility_reason, created_by FK, agent_run_id FK)`
   - `allocations (id, response_plan_id FK, warehouse_id FK, area_id FK, commodity_id FK, quantity_allocated, priority_tier)`
   - `deliveries (id, response_plan_id FK, vehicle_id FK, warehouse_id FK, destination_area_id FK, route_geom GEOMETRY(LineString, 4326), distance_km, eta_minutes, status, cargo_json)`
   - `approvals (id, response_plan_id FK, requested_by FK, reviewer_id FK, decision ENUM('pending','approved','rejected'), comments, decided_at)`
7. **Agents, Scenarios & Auditing**:
   - `agent_runs (id, incident_id FK, triggered_by FK, status ENUM('running','waiting_approval','completed','failed'), current_node, checkpoint_id, state_snapshot JSONB, started_at, finished_at, error_message)`
   - `agent_events (id, agent_run_id FK, node_name, event_type, tool_name, input_summary JSONB, output_summary JSONB, evidence_refs JSONB, duration_ms, created_at)`
   - `scenarios (id, incident_id FK, base_plan_id FK, name, description, perturbations_json, comparison_metrics_json, simulated_plan_json, created_by FK)`
   - `audit_logs (id, organization_id FK, user_id FK, action, resource_type, resource_id, details_json, ip_address, created_at)`
   - `data_sources` (registry table): `(id, name, dataset, url, update_frequency, geographic_coverage, license, auth_required, last_synced_at, freshness_status)`

---

## 5. API Contracts (`/api/v1/`)

Standard conventions:
- **Response Envelope**: Direct typed JSON for resources; paginated lists return `{ "items": [...], "total": int, "page": int, "page_size": int }`.
- **Error Format**: `{ "error": { "code": "INSUFFICIENT_INVENTORY", "message": "...", "details": {...}, "request_id": "..." } }`.
- **Auth**: `Authorization: Bearer <JWT>`, organization scoping enforced in `get_current_org_user` dependency.
- **Async Jobs**: Long-running optimization/agent tasks return `202 Accepted` with `job_id` / `run_id` and stream progress via WebSocket (`/api/v1/ws/runs/{run_id}`) with polling fallback (`GET /api/v1/agents/runs/{run_id}`).

| Router Prefix | Key Endpoints |
| :--- | :--- |
| `/auth` | `POST /login`, `POST /refresh`, `POST /logout`, `GET /me` |
| `/users` | `GET /`, `POST /`, `PATCH /{id}`, `GET /roles`, `GET /organizations` |
| `/incidents` | `GET /`, `POST /`, `GET /{id}`, `PATCH /{id}`, `GET /{id}/timeline`, `POST /{id}/areas` |
| `/disaster-modules` | `GET /` (list registered modules + capabilities), `GET /{type}/schema`, `POST /{type}/sync-sources` |
| `/geospatial` | `GET /areas` (GeoJSON), `GET /incidents/{id}/layers` (observed/predicted flood, roads, shelters, warehouses), `GET /roads/accessibility` |
| `/impact` | `POST /incidents/{id}/assess`, `GET /incidents/{id}/assessments` |
| `/demand` | `POST /incidents/{id}/forecast`, `GET /incidents/{id}/forecasts`, `GET /models/metrics` |
| `/warehouses` | `GET /`, `POST /`, `GET /{id}`, `PATCH /{id}` |
| `/inventory` | `GET /`, `POST /transactions` (atomic stock in/out/reserve), `GET /transactions` |
| `/vehicles` | `GET /`, `POST /`, `PATCH /{id}`, `PATCH /{id}/status` |
| `/logistics` | `GET /plans`, `GET /plans/{id}`, `GET /deliveries`, `PATCH /deliveries/{id}/status` |
| `/optimization` | `POST /incidents/{id}/optimize` (supports `ortools`, `nearest`, `priority`, `static`), `POST /plans/compare` |
| `/agents` | `POST /incidents/{id}/run`, `GET /runs/{run_id}`, `GET /runs/{run_id}/events`, `POST /runs/{run_id}/resume` |
| `/scenarios` | `POST /incidents/{id}/simulate`, `GET /incidents/{id}/scenarios`, `GET /{scenario_id}/diff` |
| `/approvals` | `GET /pending`, `POST /{plan_id}/approve`, `POST /{plan_id}/reject` |
| `/analytics` | `GET /incidents/{id}/summary`, `GET /benchmarks` (optimizer comparison metrics) |
| `/reports` | `GET /incidents/{id}/sitrep` (JSON/Markdown/PDF-ready data), `GET /audit-logs` |

---

## 6. Disaster-Specific Module Interfaces

To support **Floods** first and **Cyclones, Earthquakes, Wildfires** later without rewriting core services, we define an Abstract Base Class in `backend/app/disaster_modules/base.py`:

```python
class BaseDisasterModule(ABC):
    disaster_type: str  # "flood" | "cyclone" | "earthquake" | "wildfire"
    version: str

    @abstractmethod
    def get_data_sources(self) -> list[DataSourceSpec]: ...

    @abstractmethod
    async def ingest_observations(self, incident_id: UUID, params: dict) -> IngestionResult: ...

    @abstractmethod
    def compute_hazard_exposure(self, incident_id: UUID, areas_gdf: GeoDataFrame, observations: list) -> ExposureResult: ...

    @abstractmethod
    def assess_road_accessibility(self, roads_gdf: GeoDataFrame, observations: list) -> RoadAccessibilityResult: ...

    @abstractmethod
    def get_demand_modifiers(self, severity: str, exposure: ExposureResult) -> dict[str, float]: ...
```

- **`FloodModule` (Phase 3–4)**: Implements rainfall/river-gauge/flood-extent ingestion, depth-based population exposure, road inundation thresholds (`flood_depth_m > road.flood_threshold_m` → impassable), and water/food/medical/shelter modifiers.
- **`CycloneModule`, `EarthquakeModule`, `WildfireModule`**: Registered as capability stubs declaring their future `DataSourceSpec` and returning `501 Not Implemented` cleanly if invoked before their phase.

---

## 7. Multi-Agent Workflow & Tool Contracts (LangGraph)

### Workflow Graph
```text
[Situation Agent] -> [Impact Assessment Agent] -> [Demand Forecasting Agent]
        -> [Resource Management Agent] -> [Route Intelligence Agent]
        -> [Logistics Optimization Agent] -> [Verification Agent]
        -> (HITL Interrupt: Human Approval) -> [Response Coordinator Agent]
```

### Agent Roles & Deterministic Tooling

| Agent | Role | Backing Tools (Deterministic) |
| :--- | :--- | :--- |
| 1. **Situation Agent** | Aggregates weather, river/flood observations, field reports; flags stale/conflicting data. | `fetch_hazard_observations`, `fetch_field_reports`, `check_data_freshness` |
| 2. **Impact Assessment Agent** | Runs spatial exposure & identifies high-risk settlements. | `run_gis_exposure_analysis`, `get_high_risk_areas` |
| 3. **Demand Forecasting Agent** | Forecasts commodity needs & distinguishes baseline vs. ML vs. synthetic. | `run_demand_forecast`, `get_forecast_confidence` |
| 4. **Resource Management Agent** | Queries warehouse stock, reservations, and available vehicles. | `query_warehouse_inventory`, `query_available_vehicles` |
| 5. **Route Intelligence Agent** | Evaluates flooded roads/bridges and computes passable shortest paths. | `evaluate_road_accessibility`, `compute_network_routes` |
| 6. **Logistics Optimization Agent** | Invokes OR-Tools solver; reports allocations or infeasibility. | `run_ortools_optimizer`, `run_baseline_comparison` |
| 7. **Verification Agent** | Audits constraint satisfaction, evidence grounding, and data-quality flags. | `verify_plan_constraints`, `audit_evidence_provenance` |
| 8. **Response Coordinator Agent** | Generates executive brief & waits for human approval before plan activation. | `submit_plan_for_approval`, `publish_response_plan` |

- **Checkpointing & Retries**: LangGraph `StateGraph` uses PostgreSQL-backed checkpointer; transient tool errors retry up to 3 times with exponential backoff; every node entry/exit and tool call writes to `agent_events`.

---

## 8. External Datasets & Integration Feasibility (Maharashtra Floods)

We adopt a **simulation-first** architecture paired with real adapters where APIs are open and reliable. Synthetic data is **always** tagged `synthetic_demo`.

| Source | Dataset | Access & Auth | Format | Update Freq | Feasibility & Strategy |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **OpenStreetMap** | Maharashtra roads, bridges, hospitals, shelters | Overpass API / Geofabrik (Free, no key) | PBF / GeoJSON | Continuous | **High** — Download Maharashtra PBF/GeoJSON extract into PostGIS + NetworkX graph. |
| **WorldPop** | 100m / 1km population rasters (India) | WorldPop REST / Direct GeoTIFF (Free, CC-BY-4.0) | GeoTIFF | Annual | **High** — Pre-load Maharashtra population raster into S3/local cache for `rasterio` zonal stats. |
| **HDX (Humanitarian Data Exchange)** | India admin boundaries (Districts/Talukas/Villages) | CKAN API (Free, public datasets) | Shapefile / GeoJSON | Periodic | **High** — Seed `areas` table for Maharashtra districts/talukas. |
| **NASA GPM (IMERG)** | Global precipitation | NASA Earthdata (Free account + token) | NetCDF / GeoTIFF | 30-min / Daily | **Medium** — Implement adapter with Earthdata token; fallback to cached/synthetic rainfall when offline. |
| **Copernicus GFM / EMS** | Satellite flood extent | Copernicus Data Space / EMS Rapid Mapping (Free auth / RSS) | GeoTIFF / GeoJSON | Event-driven | **Medium** — Implement GeoJSON/GeoTIFF importer + EMS activation feed parser; no live guarantee between events. |
| **IMD (India Met. Dept.)** | District rainfall warnings & forecasts | Public web/API endpoints (rate-limited, schema changes) | JSON / HTML / XML | 3-hourly / Daily | **Low–Medium** — Build resilient adapter with schema validation + graceful fallback to `synthetic_demo`. |
| **CWC (Central Water Commission)** | River gauge water levels & flood forecasts | India-WRIS / CWC portal (No stable public REST API) | HTML / JSON scrapes | Hourly | **Low** — Treat as manual/CSV/scheduled import adapter + `data_sources` staleness tracking; never assume 24/7 API uptime. |

---

## 9. Phased Implementation Roadmap

1. **Phase 1: Foundation & Auth**
   - Initialize Git, `backend/` (FastAPI + SQLAlchemy + Alembic + PostgreSQL/PostGIS), `frontend/` (Vite + React + Tailwind + Router + Zustand), `docker-compose.yml`, `.env.example`.
   - Implement JWT auth, RBAC, organization isolation, healthchecks, and Pytest/Vitest harnesses.
2. **Phase 2: Core Disaster & Resource Management**
   - Implement `incidents`, `areas`, `warehouses`, `commodities`, `inventory` (with atomic `SELECT FOR UPDATE` transactions), `vehicles`, `field_reports`, and corresponding React pages.
3. **Phase 3: GIS & Maharashtra Flood Intelligence**
   - Load Maharashtra admin boundaries, OSM road network, WorldPop raster, and `data_sources` registry.
   - Build `FloodModule` ingestion adapters, PostGIS spatial queries, and interactive MapLibre/Leaflet command map.
4. **Phase 4: ML Intelligence & MLflow**
   - Implement spatial exposure engine, road accessibility risk model, transparent baseline demand forecaster, and XGBoost/LightGBM demand models tracked in MLflow.
5. **Phase 5: Logistics Optimization Engine**
   - Build NetworkX shortest-path matrix + Google OR-Tools multi-commodity VRP/allocation solver + baseline comparators (Nearest, Priority, Static, Dynamic).
6. **Phase 6: LangGraph Multi-Agent System**
   - Implement 8 agents, structured backend tools, `agent_runs`/`agent_events` logging, verification gate, and HITL `approvals` workflow + WebSocket/polling UI.
7. **Phase 7: Scenario Simulator**
   - Implement isolated what-if perturbations (bridge closure, 30% stock loss, new village affected, vehicle unavailable, severity spike, shelter full) and side-by-side plan comparison.
8. **Phase 8: Productization & Hardening**
   - Complete Analytics & Reports, Audit Logs, rate limiting, full integration & benchmark test suite, and AWS deployment documentation.

---

## 10. Technical Risks & Mitigation Strategies

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Docker missing on local Windows PATH** | Cannot spin up PostGIS/Redis/MinIO via Compose immediately. | Provide `docker-compose.yml` for standard environments **plus** instructions for local PostgreSQL+PostGIS/Memurai-Redis or installing Docker Desktop before Phase 1 DB migration. |
| **Python 3.13 binary wheel gaps** (`rasterio`, `ortools`, `shapely`) | `pip install` build failures on Windows. | Pin compatible wheel versions in `pyproject.toml`; run heavy GIS/ML workers inside Python 3.12 Linux Docker containers in production/CI. |
| **External India weather/river APIs (IMD/CWC) instability** | Ingestion failures during live demos or incidents. | Simulation-first design with `data_sources` health/staleness tracking and explicit `synthetic_demo` fallback. |
| **LLM non-determinism or hallucinated numbers** | Unsafe or invalid relief allocations. | Strict separation: LLM only calls deterministic tools and summarizes verified outputs; `Verification Agent` + HITL approval gate block unverified plans. |
| **Infeasible optimization scenarios** | Solver crashes or returns silent empty plans when demand > supply or roads are cut. | Soft-constraint slack variables for unmet critical demand + explicit `is_feasible` / `infeasibility_reason` diagnostics. |
