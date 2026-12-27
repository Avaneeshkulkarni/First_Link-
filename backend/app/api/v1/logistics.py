from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.api.v1.optimization import _serialize_plan
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.incident import Incident
from app.models.operations import Allocation, ResponsePlan
from app.schemas.optimization import ResponsePlanResponse

router = APIRouter(prefix="/logistics", tags=["Logistics & Response Plans"])


@router.get("/plans", response_model=list[ResponsePlanResponse])
def list_response_plans(
    incident_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ResponsePlanResponse]:
    q = (
        select(ResponsePlan)
        .join(Incident)
        .options(
            joinedload(ResponsePlan.allocations).joinedload(Allocation.warehouse),
            joinedload(ResponsePlan.allocations).joinedload(Allocation.area),
            joinedload(ResponsePlan.allocations).joinedload(Allocation.commodity),
            joinedload(ResponsePlan.deliveries),
        )
        .where(Incident.organization_id == current_user.organization_id)
    )
    if incident_id:
        q = q.where(ResponsePlan.incident_id == incident_id)
    plans = db.scalars(q.order_by(ResponsePlan.created_at.desc()).limit(25)).unique().all()
    return [_serialize_plan(p) for p in plans]


@router.get("/plans/{plan_id}", response_model=ResponsePlanResponse)
def get_response_plan(
    plan_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ResponsePlanResponse:
    plan = db.scalar(
        select(ResponsePlan)
        .join(Incident)
        .options(
            joinedload(ResponsePlan.allocations).joinedload(Allocation.warehouse),
            joinedload(ResponsePlan.allocations).joinedload(Allocation.area),
            joinedload(ResponsePlan.allocations).joinedload(Allocation.commodity),
            joinedload(ResponsePlan.deliveries),
        )
        .where(ResponsePlan.id == plan_id, Incident.organization_id == current_user.organization_id)
    )
    if not plan:
        raise AppError(
            code="PLAN_NOT_FOUND",
            message="Response plan not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return _serialize_plan(plan)
