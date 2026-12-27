from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.runner import resume_agent_workflow, start_agent_workflow
from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.agents import AgentRun
from app.models.auth import User
from app.models.incident import Incident
from app.schemas.agents import AgentResumeRequest, AgentRunResponse

router = APIRouter(prefix="/agents", tags=["AI Agent Operations"])


@router.post("/incidents/{incident_id}/run", response_model=AgentRunResponse, status_code=201)
def run_agents_for_incident(
    incident_id: UUID,
    current_user: User = Depends(require_roles("admin", "commander", "analyst", "logistics_officer")),
    db: Session = Depends(get_db),
) -> AgentRunResponse:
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
    run = start_agent_workflow(db, current_user, inc)
    return AgentRunResponse.model_validate(run)


@router.get("/runs", response_model=list[AgentRunResponse])
def list_agent_runs(
    incident_id: UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[AgentRunResponse]:
    q = (
        select(AgentRun)
        .join(Incident)
        .options(joinedload(AgentRun.events))
        .where(Incident.organization_id == current_user.organization_id)
    )
    if incident_id:
        q = q.where(AgentRun.incident_id == incident_id)
    runs = db.scalars(q.order_by(AgentRun.started_at.desc()).limit(20)).unique().all()
    return [AgentRunResponse.model_validate(r) for r in runs]


@router.get("/runs/{run_id}", response_model=AgentRunResponse)
def get_agent_run(
    run_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AgentRunResponse:
    run = db.scalar(
        select(AgentRun)
        .join(Incident)
        .options(joinedload(AgentRun.events))
        .where(AgentRun.id == run_id, Incident.organization_id == current_user.organization_id)
    )
    if not run:
        raise AppError(
            code="AGENT_RUN_NOT_FOUND",
            message="Agent run not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return AgentRunResponse.model_validate(run)


@router.post("/runs/{run_id}/resume", response_model=AgentRunResponse)
def resume_agent_run(
    run_id: UUID,
    payload: AgentResumeRequest,
    current_user: User = Depends(require_roles("admin", "commander")),
    db: Session = Depends(get_db),
) -> AgentRunResponse:
    run = resume_agent_workflow(db, current_user, run_id, payload.decision, payload.comments)
    return AgentRunResponse.model_validate(run)
