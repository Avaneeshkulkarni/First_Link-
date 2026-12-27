from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

DisasterType = Literal["flood", "cyclone", "earthquake", "wildfire"]
SeverityLevel = Literal["low", "moderate", "high", "critical"]
IncidentStatus = Literal["active", "monitoring", "contained", "closed"]


class AreaCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    admin_level: str = Field(default="taluka", max_length=50)
    parent_id: UUID | None = None
    population: int = Field(ge=0, default=0)
    households: int = Field(ge=0, default=0)
    vulnerable_population: int = Field(ge=0, default=0)
    centroid_lat: float = Field(ge=-90, le=90)
    centroid_lon: float = Field(ge=-180, le=180)
    boundary_geojson: dict | None = None


class AreaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    admin_level: str
    parent_id: UUID | None
    population: int
    households: int
    vulnerable_population: int
    centroid_lat: float
    centroid_lon: float
    boundary_geojson: dict | None


class IncidentAreaLinkRequest(BaseModel):
    area_id: UUID
    impact_status: Literal["affected", "high_risk", "evacuated", "cleared"] = "affected"
    observed_severity: SeverityLevel = "moderate"


class IncidentAreaResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    incident_id: UUID
    area_id: UUID
    impact_status: str
    observed_severity: str
    area: AreaResponse | None = None


class IncidentCreateRequest(BaseModel):
    disaster_type: DisasterType = "flood"
    title: str = Field(min_length=3, max_length=255)
    region_name: str = Field(min_length=2, max_length=150)
    severity: SeverityLevel = "high"
    description: str = ""
    center_lat: float | None = Field(default=None, ge=-90, le=90)
    center_lon: float | None = Field(default=None, ge=-180, le=180)
    bbox_json: list[float] | None = None
    is_demo: bool = False
    metadata_json: dict = Field(default_factory=dict)


class IncidentUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=255)
    severity: SeverityLevel | None = None
    status: IncidentStatus | None = None
    description: str | None = None


class IncidentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    disaster_type: str
    title: str
    region_name: str
    severity: str
    status: str
    description: str
    center_lat: float | None
    center_lon: float | None
    bbox_json: list[float] | None
    is_demo: bool
    started_at: datetime
    closed_at: datetime | None
    metadata_json: dict
    created_at: datetime


class FieldReportCreateRequest(BaseModel):
    incident_id: UUID
    area_id: UUID | None = None
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=3)
    report_type: Literal["situation", "road_closure", "shelter_need", "medical", "infrastructure"] = "situation"
    urgency: SeverityLevel = "high"
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)


class FieldReportVerifyRequest(BaseModel):
    verification_status: Literal["pending", "verified", "disputed", "rejected"]


class FieldReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organization_id: UUID
    incident_id: UUID
    area_id: UUID | None
    reporter_id: UUID | None
    title: str
    description: str
    report_type: str
    urgency: str
    verification_status: str
    lat: float | None
    lon: float | None
    reported_at: datetime
