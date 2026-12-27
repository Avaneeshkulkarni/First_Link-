from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.incident import Incident
from app.schemas.optimization import (
    AllocationResponse,
    DeliveryResponse,
    OptimizeRequest,
    ResponsePlanResponse,
    StrategyComparisonItem,
)
from app.services.optimization_service import (
    compare_optimization_strategies,
    run_and_save_optimization,
)

router = APIRouter(prefix="/optimization", tags=["Logistics Optimization"])


@router.post("/incidents/{incident_id}/optimize", response_model=ResponsePlanResponse, status_code=201)
def optimize_incident_logistics(
    incident_id: UUID,
    payload: OptimizeRequest,
    current_user: User = Depends(require_roles("admin", "commander", "logistics_officer")),
    db: Session = Depends(get_db),
) -> ResponsePlanResponse:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    plan = run_and_save_optimization(
        db, current_user, inc, mode=payload.mode, plan_name=payload.plan_name
    )
    return _serialize_plan(plan)


@router.post("/incidents/{incident_id}/compare", response_model=list[StrategyComparisonItem])
def compare_strategies(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[StrategyComparisonItem]:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    return compare_optimization_strategies(db, current_user.organization_id, inc)


def _serialize_plan(plan) -> ResponsePlanResponse:
    return ResponsePlanResponse(
        id=plan.id,
        incident_id=plan.incident_id,
        plan_name=plan.plan_name,
        status=plan.status,
        optimizer_mode=plan.optimizer_mode,
        objective_value=plan.objective_value,
        fulfillment_pct=plan.fulfillment_pct,
        unmet_critical_demand=plan.unmet_critical_demand,
        total_distance_km=plan.total_distance_km,
        estimated_time_min=plan.estimated_time_min,
        vehicle_utilization_pct=plan.vehicle_utilization_pct,
        execution_time_ms=plan.execution_time_ms,
        is_feasible=plan.is_feasible,
        infeasibility_reason=plan.infeasibility_reason,
        created_at=plan.created_at,
        allocations=[
            AllocationResponse(
                id=a.id,
                warehouse_id=a.warehouse_id,
                warehouse_name=a.warehouse.name if a.warehouse else None,
                area_id=a.area_id,
                area_name=a.area.name if a.area else None,
                commodity_id=a.commodity_id,
                commodity_name=a.commodity.name if a.commodity else None,
                quantity_allocated=a.quantity_allocated,
                priority_tier=a.priority_tier,
            )
            for a in plan.allocations
        ],
        deliveries=[DeliveryResponse.model_validate(d) for d in plan.deliveries],
    )


def _get_org_incident(db: Session, org_id: UUID, incident_id: UUID) -> Incident:
    inc = db.scalar(select(Incident).where(Incident.id == incident_id, Incident.organization_id == org_id))
    if not inc:
        raise AppError(
            code="INCIDENT_NOT_FOUND",
            message="Incident not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return inc
