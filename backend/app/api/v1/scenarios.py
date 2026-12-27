from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.governance import Scenario
from app.models.incident import Incident
from app.schemas.scenario import ScenarioResponse, ScenarioSimulateRequest
from app.services.scenario_service import run_isolated_scenario

router = APIRouter(prefix="/scenarios", tags=["Scenario Simulator"])


@router.post("/incidents/{incident_id}/simulate", response_model=ScenarioResponse, status_code=201)
def simulate_scenario(
    incident_id: UUID,
    payload: ScenarioSimulateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst", "logistics_officer")),
    db: Session = Depends(get_db),
) -> ScenarioResponse:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    scenario = run_isolated_scenario(db, current_user, inc, payload)
    return ScenarioResponse.model_validate(scenario)


@router.get("/incidents/{incident_id}", response_model=list[ScenarioResponse])
def list_scenarios(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ScenarioResponse]:
    _get_org_incident(db, current_user.organization_id, incident_id)
    rows = db.scalars(
        select(Scenario)
        .where(Scenario.incident_id == incident_id)
        .order_by(Scenario.created_at.desc())
    ).all()
    return [ScenarioResponse.model_validate(s) for s in rows]


def _get_org_incident(db: Session, org_id: UUID, incident_id: UUID) -> Incident:
    inc = db.scalar(select(Incident).where(Incident.id == incident_id, Incident.organization_id == org_id))
    if not inc:
        raise AppError(
            code="INCIDENT_NOT_FOUND",
            message="Incident not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return inc
