from datetime import UTC, datetime
from uuid import UUID
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import PaginationParams, get_current_user, require_roles
from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.auth import User
from app.models.geography import Area
from app.models.incident import FieldReport, Incident, IncidentArea
from app.schemas.common import PaginatedResponse
from app.schemas.disaster import (
    FieldReportCreateRequest,
    FieldReportResponse,
    FieldReportVerifyRequest,
    IncidentAreaLinkRequest,
    IncidentAreaResponse,
    IncidentCreateRequest,
    IncidentResponse,
    IncidentUpdateRequest,
)
from app.services.auth_service import record_audit_log

router = APIRouter(prefix="/incidents", tags=["Incidents & Field Reports"])


@router.get("", response_model=PaginatedResponse[IncidentResponse])
def list_incidents(
    disaster_type: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[IncidentResponse]:
    q = select(Incident).where(Incident.organization_id == current_user.organization_id)
    if disaster_type:
        q = q.where(Incident.disaster_type == disaster_type)
    if status_filter:
        q = q.where(Incident.status == status_filter)

    total = db.scalar(select(func.count()).select_from(q.subquery())) or 0
    items = db.scalars(
        q.order_by(Incident.started_at.desc()).offset(pagination.offset).limit(pagination.page_size)
    ).all()
    return PaginatedResponse(
        items=[IncidentResponse.model_validate(i) for i in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post("", response_model=IncidentResponse, status_code=201)
def create_incident(
    payload: IncidentCreateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> IncidentResponse:
    bbox = payload.bbox_json
    if not bbox and payload.center_lat is not None and payload.center_lon is not None:
        bbox = [
            round(payload.center_lon - 0.15, 4),
            round(payload.center_lat - 0.15, 4),
            round(payload.center_lon + 0.15, 4),
            round(payload.center_lat + 0.15, 4),
        ]
    inc = Incident(
        organization_id=current_user.organization_id,
        disaster_type=payload.disaster_type,
        title=payload.title,
        region_name=payload.region_name,
        severity=payload.severity,
        description=payload.description,
        center_lat=payload.center_lat,
        center_lon=payload.center_lon,
        bbox_json=bbox,
        is_demo=payload.is_demo,
        metadata_json=payload.metadata_json,
    )
    db.add(inc)
    db.flush()
    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="incidents.create",
        resource_type="incident",
        resource_id=str(inc.id),
        details={"title": inc.title, "disaster_type": inc.disaster_type, "severity": inc.severity},
    )
    db.commit()
    db.refresh(inc)
    return IncidentResponse.model_validate(inc)


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IncidentResponse:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    return IncidentResponse.model_validate(inc)


@router.patch("/{incident_id}", response_model=IncidentResponse)
def update_incident(
    incident_id: UUID,
    payload: IncidentUpdateRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> IncidentResponse:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    if payload.title is not None:
        inc.title = payload.title
    if payload.severity is not None:
        inc.severity = payload.severity
    if payload.description is not None:
        inc.description = payload.description
    if payload.status is not None:
        inc.status = payload.status
        if payload.status == "closed" and inc.closed_at is None:
            inc.closed_at = datetime.now(UTC)

    record_audit_log(
        db=db,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        action="incidents.update",
        resource_type="incident",
        resource_id=str(inc.id),
        details=payload.model_dump(exclude_none=True),
    )
    db.commit()
    db.refresh(inc)
    return IncidentResponse.model_validate(inc)


@router.post("/{incident_id}/areas", response_model=IncidentAreaResponse, status_code=201)
def link_incident_area(
    incident_id: UUID,
    payload: IncidentAreaLinkRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> IncidentAreaResponse:
    _get_org_incident(db, current_user.organization_id, incident_id)
    area = db.scalar(select(Area).where(Area.id == payload.area_id))
    if not area:
        raise AppError(
            code="AREA_NOT_FOUND",
            message="Geographic area not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    existing = db.scalar(
        select(IncidentArea).where(
            IncidentArea.incident_id == incident_id, IncidentArea.area_id == payload.area_id
        )
    )
    if existing:
        existing.impact_status = payload.impact_status
        existing.observed_severity = payload.observed_severity
        link = existing
    else:
        link = IncidentArea(
            incident_id=incident_id,
            area_id=payload.area_id,
            impact_status=payload.impact_status,
            observed_severity=payload.observed_severity,
        )
        db.add(link)
    db.commit()
    hydrated = db.scalar(
        select(IncidentArea).options(joinedload(IncidentArea.area)).where(IncidentArea.id == link.id)
    )
    return IncidentAreaResponse.model_validate(hydrated)


@router.get("/{incident_id}/areas", response_model=list[IncidentAreaResponse])
def list_incident_areas(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[IncidentAreaResponse]:
    _get_org_incident(db, current_user.organization_id, incident_id)
    links = db.scalars(
        select(IncidentArea)
        .options(joinedload(IncidentArea.area))
        .where(IncidentArea.incident_id == incident_id)
    ).all()
    return [IncidentAreaResponse.model_validate(l) for l in links]


@router.get("/{incident_id}/field-reports", response_model=list[FieldReportResponse])
def list_incident_field_reports(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FieldReportResponse]:
    _get_org_incident(db, current_user.organization_id, incident_id)
    reports = db.scalars(
        select(FieldReport)
        .where(FieldReport.incident_id == incident_id)
        .order_by(FieldReport.reported_at.desc())
    ).all()
    return [FieldReportResponse.model_validate(r) for r in reports]


@router.post("/field-reports", response_model=FieldReportResponse, status_code=201)
def create_field_report(
    payload: FieldReportCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FieldReportResponse:
    _get_org_incident(db, current_user.organization_id, payload.incident_id)
    report = FieldReport(
        organization_id=current_user.organization_id,
        incident_id=payload.incident_id,
        area_id=payload.area_id,
        reporter_id=current_user.id,
        title=payload.title,
        description=payload.description,
        report_type=payload.report_type,
        urgency=payload.urgency,
        lat=payload.lat,
        lon=payload.lon,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return FieldReportResponse.model_validate(report)


@router.patch("/field-reports/{report_id}/verify", response_model=FieldReportResponse)
def verify_field_report(
    report_id: UUID,
    payload: FieldReportVerifyRequest,
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> FieldReportResponse:
    report = db.scalar(
        select(FieldReport).where(
            FieldReport.id == report_id,
            FieldReport.organization_id == current_user.organization_id,
        )
    )
    if not report:
        raise AppError(
            code="FIELD_REPORT_NOT_FOUND",
            message="Field report not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    report.verification_status = payload.verification_status
    db.commit()
    db.refresh(report)
    return FieldReportResponse.model_validate(report)


def _get_org_incident(db: Session, org_id: UUID, incident_id: UUID) -> Incident:
    inc = db.scalar(
        select(Incident).where(Incident.id == incident_id, Incident.organization_id == org_id)
    )
    if not inc:
        raise AppError(
            code="INCIDENT_NOT_FOUND",
            message="Incident not found in your organization",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    return inc
