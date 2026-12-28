from uuid import UUID
from sqlalchemy import select
from app.core.database import SessionLocal
from app.ingestion.monitoring_providers import ingest_region_environment
from app.ingestion.pipeline import ingest_incident_sources
from app.models.auth import User
from app.models.incident import Incident
from app.models.intelligence import MonitoredRegion
from app.services.demand_service import generate_demand_forecasts
from app.services.incident_orchestrator import ensure_incident_for_region, orchestrate_incident_workflow
from app.services.optimization_service import run_and_save_optimization
from app.services.risk_engine import evaluate_region_risks
from app.workers.celery_app import celery_app


@celery_app.task(name="disastermind.orchestrate_incident", bind=True, max_retries=2, default_retry_delay=10)
def orchestrate_incident_task(
    self, incident_id: str, user_id: str | None = None, demand_model: str = "baseline", retry_from_stage: str | None = None
) -> dict:
    with SessionLocal() as db:
        inc = db.get(Incident, UUID(incident_id))
        if not inc:
            return {"status": "error", "reason": "Incident not found"}
        actor = db.get(User, UUID(user_id)) if user_id else None
        wf = orchestrate_incident_workflow(
            db, inc, actor=actor, demand_model=demand_model, retry_from_stage=retry_from_stage
        )
        return {"status": wf.status, "workflow_id": str(wf.id), "current_stage": wf.current_stage}


@celery_app.task(name="disastermind.monitor_all_regions")
def monitor_all_regions_task() -> dict:
    with SessionLocal() as db:
        regions = db.scalars(select(MonitoredRegion).where(MonitoredRegion.is_simulated.is_(False))).all()
        escalated = 0
        for reg in regions:
            ingest_region_environment(db, reg)
            risks = evaluate_region_risks(db, reg, is_simulated=False)
            if reg.disaster_state == "ACTIVE_INCIDENT" and risks:
                top = max(risks, key=lambda r: r.risk_score)
                inc = ensure_incident_for_region(db, reg, top.hazard_type, top.risk_level, top.risk_score)
                orchestrate_incident_workflow(db, inc, region=reg)
                escalated += 1
        return {"regions_monitored": len(regions), "escalated_incidents": escalated}


@celery_app.task(name="disastermind.optimize_incident")
def run_optimization_task(incident_id: str, user_id: str, mode: str = "ortools") -> dict:
    with SessionLocal() as db:
        inc = db.get(Incident, UUID(incident_id))
        actor = db.get(User, UUID(user_id))
        if not inc or not actor:
            return {"status": "error", "reason": "Incident or user not found"}
        plan = run_and_save_optimization(db, actor, inc, mode=mode)
        return {"status": "completed", "plan_id": str(plan.id), "fulfillment_pct": plan.fulfillment_pct}


@celery_app.task(name="disastermind.ingest_active_incidents")
def ingest_active_incidents_task() -> dict:
    with SessionLocal() as db:
        incidents = db.scalars(select(Incident).where(Incident.status == "active")).all()
        results = []
        for inc in incidents:
            results.append(ingest_incident_sources(db, inc))
        return {"incidents_processed": len(results), "results": results}
