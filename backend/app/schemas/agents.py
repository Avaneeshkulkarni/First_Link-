from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict


class AgentEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    node_name: str
    event_type: str
    tool_name: str | None
    input_summary: dict
    output_summary: dict
    evidence_refs: list
    duration_ms: float
    created_at: datetime


class AgentRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    triggered_by: UUID | None
    status: str
    current_node: str
    checkpoint_id: str
    state_snapshot: dict
    started_at: datetime
    finished_at: datetime | None
    error_message: str | None
    events: list[AgentEventResponse] = []


class AgentResumeRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    comments: str = ""
