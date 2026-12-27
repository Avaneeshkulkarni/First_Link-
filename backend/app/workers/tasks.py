from uuid import UUID
from sqlalchemy import select
from app.core.database import SessionLocal
from app.ingestion.pipeline import ingest_incident_sources
from app.models.auth import User
from app.models.incident import Incident
from app.services.optimization_service import run_and_save_optimization
from app.workers.celery_app import celery_app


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
