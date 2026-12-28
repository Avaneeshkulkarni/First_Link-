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
from app.models.intelligence import DemandForecast, HazardObservation, ImpactAssessment, MonitoredRegion, RiskAssessment
from app.models.logistics import Inventory, Warehouse
from app.models.agents import AgentRun
from app.models.operations import Allocation, Approval, IncidentWorkflow, ResponsePlan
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
from app.services.incident_orchestrator import decide_workflow_approval, orchestrate_incident_workflow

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


@router.get("/{incident_id}/workspace")
def get_incident_workspace(
    incident_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    wf = db.scalar(
        select(IncidentWorkflow).where(
            IncidentWorkflow.incident_id == inc.id, IncidentWorkflow.workflow_version == "v1"
        )
    )
    obs = db.scalars(
        select(HazardObservation)
        .where(HazardObservation.incident_id == inc.id)
        .order_by(HazardObservation.observed_at.desc())
        .limit(20)
    ).all()
    impacts = db.scalars(
        select(ImpactAssessment)
        .options(joinedload(ImpactAssessment.area))
        .where(ImpactAssessment.incident_id == inc.id)
    ).all()
    forecasts = db.scalars(
        select(DemandForecast)
        .options(joinedload(DemandForecast.area), joinedload(DemandForecast.commodity))
        .where(DemandForecast.incident_id == inc.id)
    ).all()
    inv_rows = db.scalars(
        select(Inventory)
        .join(Warehouse)
        .options(joinedload(Inventory.warehouse), joinedload(Inventory.commodity))
        .where(Warehouse.organization_id == current_user.organization_id)
    ).all()
    plan = (
        db.scalar(
            select(ResponsePlan)
            .options(
                joinedload(ResponsePlan.allocations).joinedload(Allocation.warehouse),
                joinedload(ResponsePlan.allocations).joinedload(Allocation.area),
                joinedload(ResponsePlan.allocations).joinedload(Allocation.commodity),
                joinedload(ResponsePlan.deliveries),
            )
            .where(ResponsePlan.id == wf.response_plan_id)
        )
        if wf and wf.response_plan_id
        else db.scalar(
            select(ResponsePlan)
            .options(
                joinedload(ResponsePlan.allocations).joinedload(Allocation.warehouse),
                joinedload(ResponsePlan.allocations).joinedload(Allocation.area),
                joinedload(ResponsePlan.allocations).joinedload(Allocation.commodity),
                joinedload(ResponsePlan.deliveries),
            )
            .where(ResponsePlan.incident_id == inc.id)
            .order_by(ResponsePlan.created_at.desc())
        )
    )
    agent_run = (
        db.scalar(
            select(AgentRun).options(joinedload(AgentRun.events)).where(AgentRun.id == wf.agent_run_id)
        )
        if wf and wf.agent_run_id
        else None
    )
    approval = (
        db.scalar(
            select(Approval)
            .where(Approval.response_plan_id == plan.id)
            .order_by(Approval.created_at.desc())
        )
        if plan
        else None
    )
    reports = db.scalars(
        select(FieldReport).where(FieldReport.incident_id == inc.id).order_by(FieldReport.reported_at.desc())
    ).all()

    return {
        "incident": IncidentResponse.model_validate(inc).model_dump(),
        "workflow": {
            "id": str(wf.id),
            "status": wf.status,
            "current_stage": wf.current_stage,
            "stages": wf.stages_json,
            "is_simulated": wf.is_simulated,
            "error_message": wf.error_message,
            "started_at": wf.started_at.isoformat(),
            "finished_at": wf.finished_at.isoformat() if wf.finished_at else None,
        }
        if wf
        else None,
        "observations": [
            {
                "id": str(o.id),
                "metric_name": o.metric_name,
                "metric_value": o.metric_value,
                "unit": o.unit,
                "data_origin": o.data_origin,
                "observed_at": o.observed_at.isoformat(),
            }
            for o in obs
        ],
        "impact_assessments": [
            {
                "id": str(a.id),
                "area_name": a.area.name if a.area else "Unknown",
                "affected_population": a.affected_population,
                "high_risk_population": a.high_risk_population,
                "flooded_area_sqkm": a.flooded_area_sqkm,
                "road_disruption_pct": a.road_disruption_pct,
                "data_quality_flag": a.data_quality_flag,
            }
            for a in impacts
        ],
        "demand_forecasts": [
            {
                "id": str(f.id),
                "area_name": f.area.name if f.area else "Unknown",
                "commodity_name": f.commodity.name if f.commodity else "Unknown",
                "quantity_required": f.quantity_required,
                "unit": f.unit,
                "forecast_type": f.forecast_type,
                "priority_score": f.priority_score,
            }
            for f in forecasts
        ],
        "inventory_summary": [
            {
                "warehouse_name": i.warehouse.name if i.warehouse else "Unknown",
                "is_verified": i.warehouse.is_verified if i.warehouse else True,
                "commodity_name": i.commodity.name if i.commodity else "Unknown",
                "quantity_available": i.quantity_available,
                "quantity_reserved": i.quantity_reserved,
            }
            for i in inv_rows
        ],
        "response_plan": {
            "id": str(plan.id),
            "plan_name": plan.plan_name,
            "status": plan.status,
            "fulfillment_pct": plan.fulfillment_pct,
            "unmet_critical_demand": plan.unmet_critical_demand,
            "total_distance_km": plan.total_distance_km,
            "is_feasible": plan.is_feasible,
            "infeasibility_reason": plan.infeasibility_reason,
            "allocations": [
                {
                    "warehouse_name": a.warehouse.name if a.warehouse else "Unknown",
                    "area_name": a.area.name if a.area else "Unknown",
                    "commodity_name": a.commodity.name if a.commodity else "Unknown",
                    "quantity_allocated": a.quantity_allocated,
                }
                for a in plan.allocations
            ],
            "deliveries": [
                {
                    "distance_km": d.distance_km,
                    "eta_minutes": d.eta_minutes,
                    "route_json": d.route_json,
                }
                for d in plan.deliveries
            ],
        }
        if plan
        else None,
        "agent_run": {
            "id": str(agent_run.id),
            "status": agent_run.status,
            "final_brief": (agent_run.state_snapshot or {}).get("final_brief"),
            "verification_issues": (agent_run.state_snapshot or {}).get("verification_issues", []),
            "events": [
                {"node_name": e.node_name, "tool_name": e.tool_name, "duration_ms": e.duration_ms}
                for e in agent_run.events
            ],
        }
        if agent_run
        else None,
        "approval": {
            "decision": approval.decision,
            "comments": approval.comments,
            "decided_at": approval.decided_at.isoformat() if approval.decided_at else None,
        }
        if approval
        else None,
        "timeline": [
            {"timestamp": inc.started_at.isoformat(), "event": f"Incident created: {inc.title}"}
        ]
        + [
            {"timestamp": r.reported_at.isoformat(), "event": f"Field report: {r.title}"}
            for r in reports[:10]
        ],
    }


@router.post("/{incident_id}/orchestrate")
def trigger_incident_orchestration(
    incident_id: UUID,
    demand_model: str = Query(default="baseline"),
    retry_from_stage: str | None = Query(default=None),
    current_user: User = Depends(require_roles("admin", "commander", "analyst")),
    db: Session = Depends(get_db),
) -> dict:
    inc = _get_org_incident(db, current_user.organization_id, incident_id)
    wf = orchestrate_incident_workflow(
        db, inc, actor=current_user, demand_model=demand_model, retry_from_stage=retry_from_stage
    )
    return {
        "workflow_id": str(wf.id),
        "status": wf.status,
        "current_stage": wf.current_stage,
        "stages": wf.stages_json,
    }


@router.post("/{incident_id}/workflow/decide")
def decide_incident_workflow(
    incident_id: UUID,
    decision: str = Query(..., pattern="^(approved|rejected)$"),
    comments: str = Query(default=""),
    current_user: User = Depends(require_roles("admin", "commander")),
    db: Session = Depends(get_db),
) -> dict:
    _get_org_incident(db, current_user.organization_id, incident_id)
    wf = decide_workflow_approval(db, current_user, incident_id, decision, comments)
    return {"workflow_id": str(wf.id), "status": wf.status, "current_stage": wf.current_stage}
