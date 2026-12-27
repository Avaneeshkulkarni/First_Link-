from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict

OptimizerMode = Literal["ortools", "nearest", "priority", "static"]


class OptimizeRequest(BaseModel):
    mode: OptimizerMode = "ortools"
    plan_name: str | None = None


class AllocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    warehouse_id: UUID
    warehouse_name: str | None = None
    area_id: UUID
    area_name: str | None = None
    commodity_id: UUID
    commodity_name: str | None = None
    quantity_allocated: int
    priority_tier: str


class DeliveryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    vehicle_id: UUID | None
    warehouse_id: UUID
    destination_area_id: UUID
    route_json: dict
    distance_km: float
    eta_minutes: float
    status: str
    cargo_json: dict


class ResponsePlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    plan_name: str
    status: str
    optimizer_mode: str
    objective_value: float
    fulfillment_pct: float
    unmet_critical_demand: int
    total_distance_km: float
    estimated_time_min: float
    vehicle_utilization_pct: float
    execution_time_ms: float
    is_feasible: bool
    infeasibility_reason: str | None
    created_at: datetime
    allocations: list[AllocationResponse] = []
    deliveries: list[DeliveryResponse] = []


class StrategyComparisonItem(BaseModel):
    mode: str
    fulfillment_pct: float
    unmet_critical_demand: int
    total_distance_km: float
    estimated_time_min: float
    vehicle_utilization_pct: float
    execution_time_ms: float
    is_feasible: bool
    route_feasibility_note: str


class ApprovalDecisionRequest(BaseModel):
    comments: str = ""


class ApprovalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    response_plan_id: UUID
    requested_by: UUID | None
    reviewer_id: UUID | None
    decision: str
    comments: str
    decided_at: datetime | None
