from uuid import UUID
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import PaginationParams, get_current_user, require_roles
from app.api.v1.analytics import get_incident_analytics_summary
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.governance import AuditLog
from app.models.incident import Incident
from app.models.intelligence import HazardObservation

router = APIRouter(prefix="/reports", tags=["Reports & Audit"])


@router.get("/incidents/{incident_id}/sitrep")
def get_situation_report(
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
    obs = db.scalars(select(HazardObservation).where(HazardObservation.incident_id == inc.id)).all()
    analytics = get_incident_analytics_summary(incident_id, current_user, db)
    return {
        "incident": {
            "id": str(inc.id),
            "title": inc.title,
            "disaster_type": inc.disaster_type,
            "region_name": inc.region_name,
            "severity": inc.severity,
            "status": inc.status,
        },
        "provenance": {
            "observation_count": len(obs),
            "data_origins": sorted({o.data_origin for o in obs}),
        },
        "analytics": analytics,
    }


@router.get("/audit-logs")
def list_audit_logs(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_roles("admin", "commander")),
    db: Session = Depends(get_db),
) -> list[dict]:
    logs = db.scalars(
        select(AuditLog)
        .where(AuditLog.organization_id == current_user.organization_id)
        .order_by(AuditLog.created_at.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()
    return [
        {
            "id": str(l.id),
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "details": l.details,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
