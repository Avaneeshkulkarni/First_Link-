from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    run_id: str
    incident_id: str
    organization_id: str
    user_id: str
    situation_report: dict[str, Any]
    impact_summary: dict[str, Any]
    demand_summary: dict[str, Any]
    resource_summary: dict[str, Any]
    route_summary: dict[str, Any]
    optimization_plan_id: str
    verification_passed: bool
    verification_issues: list[str]
    approval_status: str
    approval_comments: str
    final_brief: str
    evidence_trail: list[str]
