from uuid import UUID
from app.core.database import SessionLocal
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
