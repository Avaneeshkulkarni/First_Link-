from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.incident import Incident
from app.models.intelligence import DemandForecast
from app.schemas.ml import DemandForecastRequest, DemandForecastResponse
from app.services.demand_service import generate_demand_forecasts, get_cached_model_metrics

router = APIRouter(prefix="/demand", tags=["Demand Forecasting"])


@router.post("/incidents/{incident_id}/forecast", response_model=list[DemandForecastResponse])
def forecast_incident_demand(
    incident_id: UUID,
    payload: DemandForecastRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst", "logistics_officer")),
    db: Session = Depends(get_db),
) -> list[DemandForecastResponse]:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    generate_demand_forecasts(db, inc, model_type=payload.model_type, horizon_days=payload.horizon_days)
    return list_incident_forecasts(incident_id, current_user, db)


@router.get("/incidents/{incident_id}/forecasts", response_model=list[DemandForecastResponse])
def list_incident_forecasts(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DemandForecastResponse]:
    _get_org_incident(db, current_user.organization_id, incident_id)
    rows = db.scalars(
        select(DemandForecast)
        .options(joinedload(DemandForecast.area), joinedload(DemandForecast.commodity))
        .where(DemandForecast.incident_id == incident_id)
        .order_by(DemandForecast.priority_score.desc())
    ).all()
    return [
        DemandForecastResponse(
            id=r.id,
            incident_id=r.incident_id,
            area_id=r.area_id,
            area_name=r.area.name if r.area else None,
            commodity_id=r.commodity_id,
            commodity_code=r.commodity.code if r.commodity else None,
            commodity_name=r.commodity.name if r.commodity else None,
            forecast_type=r.forecast_type,
            quantity_required=r.quantity_required,
            unit=r.unit,
            priority_score=r.priority_score,
            confidence_interval_low=r.confidence_interval_low,
            confidence_interval_high=r.confidence_interval_high,
            model_run_id=r.model_run_id,
            generated_at=r.generated_at,
        )
        for r in rows
    ]


@router.get("/models/metrics")
def list_model_metrics(_: User = Depends(get_current_user)) -> list[dict]:
    return get_cached_model_metrics()


def _get_org_incident(db: Session, org_id: UUID, incident_id: UUID) -> Incident:
    inc = db.scalar(select(Incident).where(Incident.id == incident_id, Incident.organization_id == org_id))
    if not inc:
        raise AppError(
            code="INCIDENT_NOT_FOUND",
            message="Incident not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return inc
