from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.incident import Incident
from app.models.intelligence import ImpactAssessment
from app.schemas.ml import ImpactAssessmentResponse
from app.services.impact_service import run_spatial_impact_assessment

router = APIRouter(prefix="/impact", tags=["Impact Assessment"])


@router.post("/incidents/{incident_id}/assess", response_model=list[ImpactAssessmentResponse])
def assess_incident_impact(
    incident_id: UUID,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> list[ImpactAssessmentResponse]:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    run_spatial_impact_assessment(db, inc)
    return list_incident_assessments(incident_id, current_user, db)


@router.get("/incidents/{incident_id}/assessments", response_model=list[ImpactAssessmentResponse])
def list_incident_assessments(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ImpactAssessmentResponse]:
    _get_org_incident(db, current_user.organization_id, incident_id)
    rows = db.scalars(
        select(ImpactAssessment)
        .options(joinedload(ImpactAssessment.area))
        .where(ImpactAssessment.incident_id == incident_id)
        .order_by(ImpactAssessment.affected_population.desc())
    ).all()
    return [
        ImpactAssessmentResponse(
            id=r.id,
            incident_id=r.incident_id,
            area_id=r.area_id,
            area_name=r.area.name if r.area else None,
            assessment_type=r.assessment_type,
            affected_population=r.affected_population,
            high_risk_population=r.high_risk_population,
            flooded_area_sqkm=r.flooded_area_sqkm,
            road_disruption_pct=r.road_disruption_pct,
            confidence_score=r.confidence_score,
            data_quality_flag=r.data_quality_flag,
            model_version=r.model_version,
            assessed_at=r.assessed_at,
        )
        for r in rows
    ]


def _get_org_incident(db: Session, org_id: UUID, incident_id: UUID) -> Incident:
    inc = db.scalar(select(Incident).where(Incident.id == incident_id, Incident.organization_id == org_id))
    if not inc:
        raise AppError(
            code="INCIDENT_NOT_FOUND",
            message="Incident not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return inc
