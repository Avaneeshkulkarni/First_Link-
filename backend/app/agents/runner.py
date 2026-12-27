from datetime import UTC, datetime
from uuid import UUID, uuid4
from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.agents.graph import build_disaster_graph
from app.core.exceptions import AppError
from app.models.agents import AgentRun
from app.models.auth import User
from app.models.incident import Incident
from app.models.operations import Approval, ResponsePlan
from app.services.auth_service import record_audit_log


def start_agent_workflow(db: Session, actor: User, incident: Incident) -> AgentRun:
    checkpoint_id = f"run-{uuid4().hex}"
    run = AgentRun(
        incident_id=incident.id,
        triggered_by=actor.id,
        status="running",
        current_node="situation_agent",
        checkpoint_id=checkpoint_id,
        state_snapshot={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    graph = build_disaster_graph(db)
    config = {"configurable": {"thread_id": checkpoint_id}}
    initial_state = {
        "run_id": str(run.id),
        "incident_id": str(incident.id),
        "organization_id": str(actor.organization_id),
        "user_id": str(actor.id),
        "evidence_trail": [],
    }

    try:
        graph.invoke(initial_state, config=config)
        snapshot = graph.get_state(config)
        run.state_snapshot = dict(snapshot.values)
        run.current_node = "response_coordinator_agent"
        run.status = "waiting_approval"
        db.commit()
    except Exception as exc:
        run.status = "failed"
        run.error_message = str(exc)
        run.finished_at = datetime.now(UTC)
        db.commit()
        raise

    return _load_run(db, run.id)


def resume_agent_workflow(
    db: Session, actor: User, run_id: UUID, decision: str, comments: str = ""
) -> AgentRun:
    run = db.scalar(
        select(AgentRun)
        .join(Incident)
        .where(AgentRun.id == run_id, Incident.organization_id == actor.organization_id)
    )
    if not run:
        raise AppError(
            code="AGENT_RUN_NOT_FOUND",
            message="Agent run not found",
            status_code=status.HTTP_404_NOT_FOUND,
        )
    if run.status != "waiting_approval":
        raise AppError(
            code="INVALID_RUN_STATE",
            message=f"Agent run is '{run.status}', expected 'waiting_approval'",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    plan_id = run.state_snapshot.get("optimization_plan_id")
    if plan_id:
        plan = db.scalar(select(ResponsePlan).where(ResponsePlan.id == UUID(plan_id)))
        if plan:
            plan.status = decision
        approval = db.scalar(
            select(Approval)
            .where(Approval.response_plan_id == UUID(plan_id), Approval.decision == "pending")
            .order_by(Approval.created_at.desc())
        )
        if approval:
            approval.reviewer_id = actor.id
            approval.decision = decision
            approval.comments = comments
            approval.decided_at = datetime.now(UTC)

    record_audit_log(
        db=db,
        organization_id=actor.organization_id,
        user_id=actor.id,
        action=f"agent_run.{decision}",
        resource_type="agent_run",
        resource_id=str(run.id),
        details={"comments": comments, "plan_id": plan_id},
    )
    db.commit()

    graph = build_disaster_graph(db)
    config = {"configurable": {"thread_id": run.checkpoint_id}}
    existing_state = graph.get_state(config)
    if existing_state and existing_state.values:
        graph.update_state(config, {"approval_status": decision, "approval_comments": comments})
        graph.invoke(None, config=config)
        snapshot = graph.get_state(config)
        run.state_snapshot = dict(snapshot.values)
    else:
        # Restart-safe fallback: reconstruct from persisted DB state_snapshot
        from app.agents.graph import _log_event
        from app.agents.llm_provider import get_llm_provider
        import time

        t0 = time.perf_counter()
        llm = get_llm_provider()
        plan = db.scalar(select(ResponsePlan).where(ResponsePlan.id == UUID(plan_id))) if plan_id else None
        brief = llm.generate_executive_brief(
            {
                "optimization_plan_id": str(plan.id) if plan else "N/A",
                "fulfillment_pct": plan.fulfillment_pct if plan else 0.0,
                "approval_status": decision,
            }
        )
        _log_event(
            db,
            str(run.id),
            "response_coordinator_agent",
            "publish_executive_brief",
            {"approval_status": decision, "recovered_from_db": True},
            {"final_brief": brief},
            [f"plan:{plan.id}"] if plan else [],
            t0,
        )
        updated_snap = dict(run.state_snapshot or {})
        updated_snap.update({"approval_status": decision, "approval_comments": comments, "final_brief": brief})
        run.state_snapshot = updated_snap

    run.current_node = "completed"
    run.status = "completed"
    run.finished_at = datetime.now(UTC)
    db.commit()

    return _load_run(db, run.id)


def _load_run(db: Session, run_id: UUID) -> AgentRun:
    return db.scalar(
        select(AgentRun).options(joinedload(AgentRun.events)).where(AgentRun.id == run_id)
    )
