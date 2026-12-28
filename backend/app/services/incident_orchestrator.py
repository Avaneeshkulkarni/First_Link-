from datetime import UTC, datetime
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.runner import resume_agent_workflow, start_agent_workflow
from app.models.auth import User
from app.models.geography import Area
from app.models.incident import Incident, IncidentArea
from app.models.intelligence import MonitoredRegion, RiskAssessment
from app.models.logistics import Commodity
from app.models.operations import Allocation, Approval, IncidentWorkflow, ResponsePlan
from app.schemas.logistics import InventoryTransactionCreateRequest
from app.services.auth_service import record_audit_log
from app.services.demand_service import generate_demand_forecasts
from app.services.impact_service import run_spatial_impact_assessment
from app.services.inventory_service import apply_inventory_transaction
from app.services.optimization_service import run_and_save_optimization
from app.services.ws_manager import ws_manager

STAGE_ORDER = [
    "detection",
    "impact_assessment",
    "demand_forecasting",
    "logistics_optimization",
    "agent_orchestration",
    "human_approval",
]


def _default_stages() -> dict:
    return {
        stage: {"status": "pending", "started_at": None, "finished_at": None, "error": None, "summary": {}}
        for stage in STAGE_ORDER
    }


def _mark_stage(wf: IncidentWorkflow, stage: str, status: str, summary: dict | None = None, error: str | None = None) -> None:
    stages = dict(wf.stages_json or _default_stages())
    entry = dict(stages.get(stage, {}))
    now_iso = datetime.now(UTC).isoformat()
    if status == "running" and not entry.get("started_at"):
        entry["started_at"] = now_iso
    if status in ("completed", "failed", "blocked_missing_data", "awaiting_approval"):
        entry["finished_at"] = now_iso
    entry["status"] = status
    entry["error"] = error
    if summary is not None:
        entry["summary"] = summary
    stages[stage] = entry
    wf.stages_json = stages
    wf.current_stage = stage


def ensure_incident_for_region(
    db: Session,
    region: MonitoredRegion,
    hazard_type: str,
    severity: str = "high",
    risk_score: float = 0.0,
) -> Incident:
    """Idempotently find or create an active incident for (region, hazard_type)."""
    if region.active_incident_id:
        existing = db.scalar(select(Incident).where(Incident.id == region.active_incident_id))
        if existing and existing.status != "closed":
            return existing

    existing_by_region = db.scalar(
        select(Incident).where(
            Incident.organization_id == region.organization_id,
            Incident.region_name == region.name,
            Incident.disaster_type == hazard_type,
            Incident.status != "closed",
            Incident.is_demo.is_(region.is_simulated),
        )
    )
    if existing_by_region:
        region.active_incident_id = existing_by_region.id
        db.commit()
        return existing_by_region

    prefix = "[SIMULATED] " if region.is_simulated else ""
    inc = Incident(
        organization_id=region.organization_id,
        disaster_type=hazard_type,
        title=f"{prefix}{region.name} {hazard_type.replace('_', ' ').title()} Response",
        region_name=region.name,
        severity=severity,
        status="active",
        description=f"Automatically created from regional risk escalation (score {risk_score}/100).",
        center_lat=region.center_lat,
        center_lon=region.center_lon,
        bbox_json=[
            round(region.center_lon - 0.15, 4),
            round(region.center_lat - 0.15, 4),
            round(region.center_lon + 0.15, 4),
            round(region.center_lat + 0.15, 4),
        ],
        is_demo=region.is_simulated,
        metadata_json={
            "source": "risk_engine",
            "region_id": str(region.id),
            "risk_score": risk_score,
            "is_simulated": region.is_simulated,
        },
    )
    db.add(inc)
    db.flush()

    if region.population > 0:
        area = Area(
            name=f"{region.name} Zone",
            admin_level="district",
            population=region.population,
            households=region.population // 5,
            vulnerable_population=int(region.population * 0.18),
            centroid_lat=region.center_lat,
            centroid_lon=region.center_lon,
        )
        db.add(area)
        db.flush()
        db.add(
            IncidentArea(
                incident_id=inc.id,
                area_id=area.id,
                impact_status="high_risk",
                observed_severity=severity,
            )
        )

    region.active_incident_id = inc.id
    db.commit()
    db.refresh(inc)
    return inc


def orchestrate_incident_workflow(
    db: Session,
    incident: Incident,
    actor: User | None = None,
    region: MonitoredRegion | None = None,
    demand_model: str = "baseline",
    retry_from_stage: str | None = None,
) -> IncidentWorkflow:
    """Central idempotent orchestrator connecting Detection -> Impact -> Demand -> OR-Tools -> LangGraph -> HITL."""
    if actor is None:
        actor = db.scalar(
            select(User).where(User.organization_id == incident.organization_id, User.is_active.is_(True))
        )

    wf = db.scalar(
        select(IncidentWorkflow).where(
            IncidentWorkflow.incident_id == incident.id,
            IncidentWorkflow.workflow_version == "v1",
        )
    )
    if not wf:
        wf = IncidentWorkflow(
            organization_id=incident.organization_id,
            incident_id=incident.id,
            region_id=region.id if region else None,
            workflow_version="v1",
            status="running",
            current_stage="detection",
            stages_json=_default_stages(),
            is_simulated=incident.is_demo,
        )
        db.add(wf)
        db.commit()
        db.refresh(wf)
    elif wf.status in ("awaiting_approval", "completed") and not retry_from_stage:
        return wf

    wf.status = "running"
    wf.error_message = None
    db.commit()

    def _should_run(stage: str) -> bool:
        if retry_from_stage and STAGE_ORDER.index(stage) < STAGE_ORDER.index(retry_from_stage):
            return False
        st = (wf.stages_json or {}).get(stage, {}).get("status")
        return st != "completed" or (retry_from_stage == stage)

    # 1. Detection Stage
    if _should_run("detection"):
        _mark_stage(wf, "detection", "running")
        db.commit()
        latest_risk = None
        if wf.region_id:
            latest_risk = db.scalar(
                select(RiskAssessment)
                .where(RiskAssessment.region_id == wf.region_id)
                .order_by(RiskAssessment.assessed_at.desc())
            )
        _mark_stage(
            wf,
            "detection",
            "completed",
            summary={
                "disaster_type": incident.disaster_type,
                "severity": incident.severity,
                "is_simulated": incident.is_demo,
                "risk_score": latest_risk.risk_score if latest_risk else None,
            },
        )
        db.commit()

    # 2. Spatial Impact Assessment Stage
    if _should_run("impact_assessment"):
        _mark_stage(wf, "impact_assessment", "running")
        db.commit()
        links = db.scalars(
            select(IncidentArea).options(joinedload(IncidentArea.area)).where(IncidentArea.incident_id == incident.id)
        ).all()
        valid_pop = sum(l.area.population for l in links if l.area)
        if not links or valid_pop <= 0:
            msg = "Insufficient geographic or population data (no linked areas with population > 0)."
            _mark_stage(wf, "impact_assessment", "blocked_missing_data", error=msg)
            wf.status = "blocked_missing_data"
            wf.error_message = msg
            db.commit()
            return wf

        try:
            assessments = run_spatial_impact_assessment(db, incident)
            _mark_stage(
                wf,
                "impact_assessment",
                "completed",
                summary={
                    "areas_assessed": len(assessments),
                    "affected_population": sum(a.affected_population for a in assessments),
                    "high_risk_population": sum(a.high_risk_population for a in assessments),
                },
            )
            db.commit()
        except Exception as exc:
            _mark_stage(wf, "impact_assessment", "failed", error=str(exc))
            wf.status = "failed"
            wf.error_message = str(exc)
            db.commit()
            return wf

    # 3. Demand Forecasting Stage
    if _should_run("demand_forecasting"):
        _mark_stage(wf, "demand_forecasting", "running")
        db.commit()
        commodities = db.scalars(select(Commodity)).all()
        if not commodities:
            msg = "No relief commodities registered in catalog."
            _mark_stage(wf, "demand_forecasting", "blocked_missing_data", error=msg)
            wf.status = "blocked_missing_data"
            wf.error_message = msg
            db.commit()
            return wf

        try:
            forecasts = generate_demand_forecasts(db, incident, model_type=demand_model, horizon_days=3)
            _mark_stage(
                wf,
                "demand_forecasting",
                "completed",
                summary={
                    "model_type": demand_model,
                    "forecast_items": len(forecasts),
                    "total_units_required": sum(f.quantity_required for f in forecasts),
                },
            )
            db.commit()
        except Exception as exc:
            _mark_stage(wf, "demand_forecasting", "failed", error=str(exc))
            wf.status = "failed"
            wf.error_message = str(exc)
            db.commit()
            return wf

    # 4. Logistics Optimization Stage (OR-Tools)
    if _should_run("logistics_optimization"):
        _mark_stage(wf, "logistics_optimization", "running")
        db.commit()
        try:
            plan = run_and_save_optimization(
                db, actor, incident, mode="ortools", plan_name=f"Auto-Orchestrated Plan ({incident.title})"
            )
            wf.response_plan_id = plan.id
            _mark_stage(
                wf,
                "logistics_optimization",
                "completed",
                summary={
                    "plan_id": str(plan.id),
                    "fulfillment_pct": plan.fulfillment_pct,
                    "unmet_critical_demand": plan.unmet_critical_demand,
                    "is_feasible": plan.is_feasible,
                    "infeasibility_reason": plan.infeasibility_reason,
                },
            )
            db.commit()
        except Exception as exc:
            _mark_stage(wf, "logistics_optimization", "failed", error=str(exc))
            wf.status = "failed"
            wf.error_message = str(exc)
            db.commit()
            return wf

    # 5. LangGraph 8-Agent Orchestration Stage
    if _should_run("agent_orchestration"):
        _mark_stage(wf, "agent_orchestration", "running")
        db.commit()
        try:
            agent_run = start_agent_workflow(db, actor, incident)
            wf.agent_run_id = agent_run.id
            plan_id_str = (agent_run.state_snapshot or {}).get("optimization_plan_id")
            if plan_id_str:
                wf.response_plan_id = UUID(plan_id_str)
            _mark_stage(
                wf,
                "agent_orchestration",
                "completed",
                summary={
                    "agent_run_id": str(agent_run.id),
                    "verification_passed": (agent_run.state_snapshot or {}).get("verification_passed"),
                    "verification_issues": (agent_run.state_snapshot or {}).get("verification_issues", []),
                },
            )
            db.commit()
        except Exception as exc:
            _mark_stage(wf, "agent_orchestration", "failed", error=str(exc))
            wf.status = "failed"
            wf.error_message = str(exc)
            db.commit()
            return wf

    # 6. Human Approval Gate
    _mark_stage(
        wf,
        "human_approval",
        "awaiting_approval",
        summary={"response_plan_id": str(wf.response_plan_id) if wf.response_plan_id else None},
    )
    wf.status = "awaiting_approval"
    db.commit()
    db.refresh(wf)

    ws_manager.broadcast_sync(
        str(incident.id),
        {"type": "workflow_awaiting_approval", "incident_id": str(incident.id), "workflow_id": str(wf.id)},
    )
    return wf


def decide_workflow_approval(
    db: Session, actor: User, incident_id: UUID, decision: str, comments: str = ""
) -> IncidentWorkflow:
    wf = db.scalar(
        select(IncidentWorkflow).where(
            IncidentWorkflow.incident_id == incident_id,
            IncidentWorkflow.organization_id == actor.organization_id,
            IncidentWorkflow.workflow_version == "v1",
        )
    )
    if not wf:
        raise ValueError("Incident workflow not found")

    if wf.agent_run_id:
        resume_agent_workflow(db, actor, wf.agent_run_id, decision, comments)

    if wf.response_plan_id:
        plan = db.scalar(select(ResponsePlan).where(ResponsePlan.id == wf.response_plan_id))
        if plan:
            plan.status = decision
            if decision == "approved" and not wf.is_simulated:
                allocs = db.scalars(select(Allocation).where(Allocation.response_plan_id == plan.id)).all()
                for alloc in allocs:
                    if alloc.quantity_allocated > 0:
                        try:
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
                                    notes=f"Reserved via Incident Workflow approval",
                                ),
                            )
                        except Exception:
                            pass

    _mark_stage(
        wf,
        "human_approval",
        "completed",
        summary={"decision": decision, "comments": comments, "reviewer": actor.email},
    )
    wf.status = "completed"
    wf.finished_at = datetime.now(UTC)
    record_audit_log(
        db=db,
        organization_id=actor.organization_id,
        user_id=actor.id,
        action=f"workflow.{decision}",
        resource_type="incident_workflow",
        resource_id=str(wf.id),
        details={"incident_id": str(incident_id), "comments": comments},
    )
    db.commit()
    db.refresh(wf)
    return wf
