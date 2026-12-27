from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict


class ImpactAssessmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    area_id: UUID
    area_name: str | None = None
    assessment_type: str
    affected_population: int
    high_risk_population: int
    flooded_area_sqkm: float
    road_disruption_pct: float
    confidence_score: float
    data_quality_flag: str
    model_version: str
    assessed_at: datetime


class DemandForecastRequest(BaseModel):
    model_type: Literal["baseline", "xgboost", "lightgbm"] = "baseline"
    horizon_days: int = 3


class DemandForecastResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    area_id: UUID
    area_name: str | None = None
    commodity_id: UUID
    commodity_code: str | None = None
    commodity_name: str | None = None
    forecast_type: str
    quantity_required: int
    unit: str
    priority_score: float
    confidence_interval_low: int
    confidence_interval_high: int
    model_run_id: str | None
    generated_at: datetime
