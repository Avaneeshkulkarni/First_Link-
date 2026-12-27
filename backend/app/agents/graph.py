import time
from uuid import UUID

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.llm_provider import get_llm_provider
from app.agents.state import AgentState
from app.models.agents import AgentEvent
from app.models.auth import User
from app.models.incident import FieldReport, Incident
from app.models.intelligence import DataSource, HazardObservation
from app.models.logistics import Inventory, Vehicle, Warehouse
from app.models.operations import Approval, ResponsePlan
from app.services.demand_service import generate_demand_forecasts
from app.services.gis_service import evaluate_road_accessibility
from app.services.impact_service import run_spatial_impact_assessment
from app.services.optimization_service import run_and_save_optimization

_CHECKPOINTER = MemorySaver()


def _log_event(
    db: Session,
    run_id: str,
    node_name: str,
    tool_name: str,
    input_summary: dict,
    output_summary: dict,
    evidence_refs: list[str],
    t0: float,
) -> None:
    db.add(
        AgentEvent(
            agent_run_id=UUID(run_id),
            node_name=node_name,
            event_type="node_completed",
            tool_name=tool_name,
            input_summary=input_summary,
            output_summary=output_summary,
            evidence_refs=evidence_refs,
            duration_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
    )
    db.commit()


def build_disaster_graph(db: Session):
    llm = get_llm_provider()

    def situation_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        inc_id = UUID(state["incident_id"])
        obs = db.scalars(select(HazardObservation).where(HazardObservation.incident_id == inc_id)).all()
        reports = db.scalars(select(FieldReport).where(FieldReport.incident_id == inc_id)).all()
        sources = db.scalars(select(DataSource)).all()

        origins = sorted({o.data_origin for o in obs})
        stale_sources = [s.name for s in sources if s.freshness_status == "stale"]
        ctx = {
            "observation_count": len(obs),
            "field_report_count": len(reports),
            "data_origins": origins,
            "stale_sources": stale_sources,
        }
        summary = llm.summarize_situation(ctx)
        report = {**ctx, "summary": summary}
        _log_event(
            db,
            state["run_id"],
            "situation_agent",
            "fetch_hazard_observations_and_reports",
            {"incident_id": state["incident_id"]},
            report,
            [f"obs:{o.id}" for o in obs[:5]] + [f"report:{r.id}" for r in reports[:5]],
            t0,
        )
        return {
            "situation_report": report,
            "evidence_trail": state.get("evidence_trail", []) + [f"situation:{len(obs)}_obs"],
        }

    def impact_assessment_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        inc = db.scalar(select(Incident).where(Incident.id == UUID(state["incident_id"])))
        assessments = run_spatial_impact_assessment(db, inc)
        summary = {
            "areas_assessed": len(assessments),
            "total_affected_population": sum(a.affected_population for a in assessments),
            "total_high_risk_population": sum(a.high_risk_population for a in assessments),
            "data_quality_flags": sorted({a.data_quality_flag for a in assessments}),
        }
        _log_event(
            db,
            state["run_id"],
            "impact_assessment_agent",
            "run_spatial_impact_assessment",
            {"incident_id": state["incident_id"]},
            summary,
            [f"impact:{a.id}" for a in assessments],
            t0,
        )
        return {"impact_summary": summary}

    def demand_forecasting_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        inc = db.scalar(select(Incident).where(Incident.id == UUID(state["incident_id"])))
        forecasts = generate_demand_forecasts(db, inc, model_type="baseline", horizon_days=3)
        summary = {
            "forecast_items": len(forecasts),
            "total_units_required": sum(f.quantity_required for f in forecasts),
            "forecast_type": forecasts[0].forecast_type if forecasts else "none",
        }
        _log_event(
            db,
            state["run_id"],
            "demand_forecasting_agent",
            "generate_demand_forecasts",
            {"model_type": "baseline", "horizon_days": 3},
            summary,
            [f"forecast:{f.id}" for f in forecasts[:5]],
            t0,
        )
        return {"demand_summary": summary}

    def resource_management_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        org_id = UUID(state["organization_id"])
        whs = db.scalars(select(Warehouse).where(Warehouse.organization_id == org_id, Warehouse.status == "operational")).all()
        inv = db.scalars(select(Inventory).join(Warehouse).where(Warehouse.organization_id == org_id)).all()
        vehs = db.scalars(select(Vehicle).where(Vehicle.organization_id == org_id, Vehicle.status == "available")).all()
        summary = {
            "operational_warehouses": len(whs),
            "total_available_units": sum(i.quantity_available for i in inv),
            "available_vehicles": len(vehs),
        }
        _log_event(
            db,
            state["run_id"],
            "resource_management_agent",
            "query_warehouse_inventory_and_vehicles",
            {"organization_id": state["organization_id"]},
            summary,
            [f"warehouse:{w.id}" for w in whs],
            t0,
        )
        return {"resource_summary": summary}

    def route_intelligence_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        acc = evaluate_road_accessibility(db, UUID(state["incident_id"]))
        blocked = [r.name for r in acc if not r.is_accessible]
        summary = {
            "total_segments": len(acc),
            "blocked_segments": blocked,
            "passable_count": len(acc) - len(blocked),
        }
        _log_event(
            db,
            state["run_id"],
            "route_intelligence_agent",
            "evaluate_road_accessibility",
            {"incident_id": state["incident_id"]},
            summary,
            [f"road:{r.id}" for r in acc],
            t0,
        )
        return {"route_summary": summary}

    def logistics_optimization_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        inc = db.scalar(select(Incident).where(Incident.id == UUID(state["incident_id"])))
        actor = db.scalar(select(User).where(User.id == UUID(state["user_id"])))
        plan = run_and_save_optimization(
            db, actor, inc, mode="ortools", plan_name=f"Agent OR-Tools Plan ({inc.title})"
        )
        out = {
            "plan_id": str(plan.id),
            "fulfillment_pct": plan.fulfillment_pct,
            "unmet_critical_demand": plan.unmet_critical_demand,
            "is_feasible": plan.is_feasible,
        }
        _log_event(
            db,
            state["run_id"],
            "logistics_optimization_agent",
            "run_and_save_optimization",
            {"mode": "ortools"},
            out,
            [f"plan:{plan.id}"],
            t0,
        )
        return {"optimization_plan_id": str(plan.id)}

    def verification_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        plan = db.scalar(select(ResponsePlan).where(ResponsePlan.id == UUID(state["optimization_plan_id"])))
        issues: list[str] = []
        if not plan.is_feasible:
            issues.append(plan.infeasibility_reason or "Plan has unmet critical demand")
        if "synthetic_demo" in state.get("situation_report", {}).get("data_origins", []):
            issues.append("Underlying observations include synthetic_demo data")

        plan.status = "pending_approval"
        db.add(
            Approval(
                response_plan_id=plan.id,
                requested_by=UUID(state["user_id"]),
                decision="pending",
            )
        )
        db.commit()

        passed = bool(plan.is_feasible)
        out = {
            "verification_passed": passed,
            "issues_flagged": issues,
            "submitted_for_approval": True,
        }
        _log_event(
            db,
            state["run_id"],
            "verification_agent",
            "verify_plan_and_submit_hitl",
            {"plan_id": str(plan.id)},
            out,
            [f"plan:{plan.id}"],
            t0,
        )
        return {
            "verification_passed": passed,
            "verification_issues": issues,
            "approval_status": "pending",
        }

    def response_coordinator_agent(state: AgentState) -> AgentState:
        t0 = time.perf_counter()
        plan = db.scalar(select(ResponsePlan).where(ResponsePlan.id == UUID(state["optimization_plan_id"])))
        brief = llm.generate_executive_brief(
            {
                "optimization_plan_id": str(plan.id),
                "fulfillment_pct": plan.fulfillment_pct,
                "approval_status": state.get("approval_status", "approved"),
            }
        )
        _log_event(
            db,
            state["run_id"],
            "response_coordinator_agent",
            "publish_executive_brief",
            {"approval_status": state.get("approval_status")},
            {"final_brief": brief},
            [f"plan:{plan.id}"],
            t0,
        )
        return {"final_brief": brief}

    builder = StateGraph(AgentState)
    builder.add_node("situation_agent", situation_agent)
    builder.add_node("impact_assessment_agent", impact_assessment_agent)
    builder.add_node("demand_forecasting_agent", demand_forecasting_agent)
    builder.add_node("resource_management_agent", resource_management_agent)
    builder.add_node("route_intelligence_agent", route_intelligence_agent)
    builder.add_node("logistics_optimization_agent", logistics_optimization_agent)
    builder.add_node("verification_agent", verification_agent)
    builder.add_node("response_coordinator_agent", response_coordinator_agent)

    builder.add_edge(START, "situation_agent")
    builder.add_edge("situation_agent", "impact_assessment_agent")
    builder.add_edge("impact_assessment_agent", "demand_forecasting_agent")
    builder.add_edge("demand_forecasting_agent", "resource_management_agent")
    builder.add_edge("resource_management_agent", "route_intelligence_agent")
    builder.add_edge("route_intelligence_agent", "logistics_optimization_agent")
    builder.add_edge("logistics_optimization_agent", "verification_agent")
    builder.add_edge("verification_agent", "response_coordinator_agent")
    builder.add_edge("response_coordinator_agent", END)

    return builder.compile(
        checkpointer=_CHECKPOINTER,
        interrupt_before=["response_coordinator_agent"],
    )
