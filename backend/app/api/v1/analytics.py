from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.incident import FieldReport, Incident
from app.models.intelligence import DemandForecast, ImpactAssessment
from app.models.logistics import Inventory, Warehouse
from app.models.operations import Allocation, ResponsePlan

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/incidents/{incident_id}/summary")
def get_incident_analytics_summary(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    inc = db.scalar(
        select(Incident).where(
            Incident.id == incident_id, Incident.organization_id == current_user.organization_id
        )
    )
    if not inc:
        raise AppError(
            code="INCIDENT_NOT_FOUND",
            message="Incident not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    assessments = db.scalars(select(ImpactAssessment).where(ImpactAssessment.incident_id == inc.id)).all()
    forecasts = db.scalars(select(DemandForecast).where(DemandForecast.incident_id == inc.id)).all()
    inv_rows = db.scalars(
        select(Inventory).join(Warehouse).where(Warehouse.organization_id == current_user.organization_id)
    ).all()
    latest_plan = db.scalar(
        select(ResponsePlan)
        .where(ResponsePlan.incident_id == inc.id)
        .order_by(ResponsePlan.created_at.desc())
    )
    allocs = (
        db.scalars(select(Allocation).where(Allocation.response_plan_id == latest_plan.id)).all()
        if latest_plan
        else []
    )
    reports = db.scalars(
        select(FieldReport).where(FieldReport.incident_id == inc.id).order_by(FieldReport.reported_at.desc())
    ).all()

    timeline = [
        {"timestamp": inc.started_at.isoformat(), "event": f"Incident created: {inc.title}", "type": "incident"}
    ]
    for r in reports[:10]:
        timeline.append(
            {"timestamp": r.reported_at.isoformat(), "event": f"Field report: {r.title}", "type": "field_report"}
        )
    if latest_plan:
        timeline.append(
            {
                "timestamp": latest_plan.created_at.isoformat(),
                "event": f"Response plan ({latest_plan.optimizer_mode}): {latest_plan.status}",
                "type": "response_plan",
            }
        )

    return {
        "incident_id": str(inc.id),
        "population_affected": sum(a.affected_population for a in assessments),
        "high_risk_population": sum(a.high_risk_population for a in assessments),
        "total_demand": sum(f.quantity_required for f in forecasts),
        "resources_available": sum(i.quantity_available for i in inv_rows),
        "resources_allocated": sum(a.quantity_allocated for a in allocs),
        "demand_fulfillment_pct": latest_plan.fulfillment_pct if latest_plan else 0.0,
        "unmet_critical_demand": latest_plan.unmet_critical_demand if latest_plan else 0,
        "estimated_delivery_time_min": latest_plan.estimated_time_min if latest_plan else 0.0,
        "transportation_distance_km": latest_plan.total_distance_km if latest_plan else 0.0,
        "vehicle_utilization_pct": latest_plan.vehicle_utilization_pct if latest_plan else 0.0,
        "timeline": timeline,
    }
