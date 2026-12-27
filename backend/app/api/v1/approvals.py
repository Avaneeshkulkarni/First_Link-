from datetime import UTC, datetime
from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.incident import Incident
from app.models.operations import Allocation, Approval, ResponsePlan
from app.schemas.logistics import InventoryTransactionCreateRequest
from app.schemas.optimization import ApprovalDecisionRequest, ApprovalResponse
from app.services.auth_service import record_audit_log
from app.services.inventory_service import apply_inventory_transaction

router = APIRouter(prefix="/approvals", tags=["Human-in-the-Loop Approvals"])


@router.get("/pending", response_model=list[ApprovalResponse])
def list_pending_approvals(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ApprovalResponse]:
    rows = db.scalars(
        select(Approval)
        .join(ResponsePlan)
        .join(Incident)
        .where(
            Incident.organization_id == current_user.organization_id,
            Approval.decision == "pending",
        )
        .order_by(Approval.created_at.desc())
    ).all()
    return [ApprovalResponse.model_validate(a) for a in rows]


@router.post("/{plan_id}/submit", response_model=ApprovalResponse, status_code=201)
def submit_for_approval(
    plan_id: UUID,
    current_user: User = Depends(require_roles("admin", "commander", "logistics_officer", "analyst")),
    db: Session = Depends(get_db),
) -> ApprovalResponse:
    plan = _get_org_plan(db, current_user.organization_id, plan_id)
    plan.status = "pending_approval"
    approval = Approval(
        response_plan_id=plan.id,
        requested_by=current_user.id,
        decision="pending",
    )
    db.add(approval)
    db.commit()
    db.refresh(approval)
    return ApprovalResponse.model_validate(approval)


@router.post("/{plan_id}/approve", response_model=ApprovalResponse)
def approve_plan(
    plan_id: UUID,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(require_roles("admin", "commander")),
    db: Session = Depends(get_db),
) -> ApprovalResponse:
    return _decide(db, current_user, plan_id, "approved", payload.comments)


@router.post("/{plan_id}/reject", response_model=ApprovalResponse)
def reject_plan(
    plan_id: UUID,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(require_roles("admin", "commander")),
    db: Session = Depends(get_db),
) -> ApprovalResponse:
    return _decide(db, current_user, plan_id, "rejected", payload.comments)


def _decide(
    db: Session, actor: User, plan_id: UUID, decision: str, comments: str
) -> ApprovalResponse:
    plan = _get_org_plan(db, actor.organization_id, plan_id)
    approval = db.scalar(
        select(Approval)
        .where(Approval.response_plan_id == plan.id, Approval.decision == "pending")
        .order_by(Approval.created_at.desc())
    )
    if not approval:
        approval = Approval(response_plan_id=plan.id, requested_by=actor.id)
        db.add(approval)

    approval.reviewer_id = actor.id
    approval.decision = decision
    approval.comments = comments
    approval.decided_at = datetime.now(UTC)
    plan.status = "approved" if decision == "approved" else "rejected"

    if decision == "approved":
        allocs = db.scalars(select(Allocation).where(Allocation.response_plan_id == plan.id)).all()
        for alloc in allocs:
            if alloc.quantity_allocated > 0:
                apply_inventory_transaction(
                    db,
                    actor,
                    InventoryTransactionCreateRequest(
                        warehouse_id=alloc.warehouse_id,
                        commodity_id=alloc.commodity_id,
                        tx_type="reserve",
                        quantity=alloc.quantity_allocated,
                        reference_type="response_plan",
                        reference_id=str(plan.id),
                        notes=f"Auto-reserved on plan approval ({plan.plan_name})",
                    ),
                )

    record_audit_log(
        db=db,
        organization_id=actor.organization_id,
        user_id=actor.id,
        action=f"plan.{decision}",
        resource_type="response_plan",
        resource_id=str(plan.id),
        details={"comments": comments},
    )
    db.commit()
    db.refresh(approval)
    return ApprovalResponse.model_validate(approval)


def _get_org_plan(db: Session, org_id: UUID, plan_id: UUID) -> ResponsePlan:
    plan = db.scalar(
        select(ResponsePlan)
        .join(Incident)
        .where(ResponsePlan.id == plan_id, Incident.organization_id == org_id)
    )
    if not plan:
        raise AppError(
            code="PLAN_NOT_FOUND",
            message="Response plan not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return plan
