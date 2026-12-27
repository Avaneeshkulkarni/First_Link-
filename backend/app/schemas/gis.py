from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field


class DataSourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    dataset: str
    url: str
    update_frequency: str
    geographic_coverage: str
    license: str
    auth_required: bool
    last_synced_at: datetime | None
    freshness_status: str


class HazardObservationCreateRequest(BaseModel):
    disaster_type: str = "flood"
    source_name: str | None = None
    data_origin: Literal["observed", "forecast", "synthetic_demo"] = "observed"
    observation_layer: Literal["observed", "predicted"] = "observed"
    metric_name: str = Field(min_length=2, max_length=100)
    metric_value: float
    unit: str = Field(min_length=1, max_length=32)
    confidence: float = Field(ge=0.0, le=1.0, default=0.85)
    geom_geojson: dict | None = None
    raw_payload: dict = Field(default_factory=dict)


class HazardObservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    disaster_type: str
    source_id: UUID | None
    data_origin: str
    observation_layer: str
    metric_name: str
    metric_value: float
    unit: str
    confidence: float
    observed_at: datetime
    geom_geojson: dict | None


class RoadSegmentAccessibility(BaseModel):
    id: UUID
    name: str
    road_class: str
    length_m: float
    flood_threshold_m: float
    observed_flood_depth_m: float
    is_accessible: bool
    reason: str
    geom_geojson: dict


class SeedMaharashtraResponse(BaseModel):
    incident_id: UUID
    areas_created: int
    warehouses_created: int
    shelters_created: int
    roads_created: int
    observations_created: int
    data_origin: str = "synthetic_demo"
