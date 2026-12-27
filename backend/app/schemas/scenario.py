from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class ScenarioSimulateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str = ""
    closed_road_names: list[str] = Field(default_factory=list)
    warehouse_stock_loss_pct: float = Field(ge=0.0, le=100.0, default=0.0)
    unavailable_vehicle_count: int = Field(ge=0, default=0)
    demand_multiplier: float = Field(ge=0.5, le=5.0, default=1.0)
    shelter_full_extra_tents: int = Field(ge=0, default=0)


class ScenarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    base_plan_id: UUID | None
    name: str
    description: str
    perturbations_json: dict
    comparison_metrics_json: dict
    simulated_plan_json: dict
    created_at: datetime
