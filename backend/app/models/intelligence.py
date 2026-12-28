import uuid
from datetime import UTC, datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import GUID, TimestampMixin, new_uuid


class DataSource(Base, TimestampMixin):
    __tablename__ = "data_sources"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False, index=True)
    dataset: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    update_frequency: Mapped[str] = mapped_column(String(64), nullable=False)
    geographic_coverage: Mapped[str] = mapped_column(String(150), nullable=False)
    license: Mapped[str] = mapped_column(String(100), nullable=False)
    auth_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    freshness_status: Mapped[str] = mapped_column(String(32), nullable=False, default="stale")
    refresh_interval_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    connector_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unconfigured")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class HazardObservation(Base, TimestampMixin):
    __tablename__ = "hazard_observations"
    __table_args__ = (UniqueConstraint("incident_id", "dedupe_key", name="uq_obs_incident_dedupe"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    disaster_type: Mapped[str] = mapped_column(String(32), nullable=False, default="flood")
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    data_origin: Mapped[str] = mapped_column(String(32), nullable=False, default="synthetic_demo")
    observation_layer: Mapped[str] = mapped_column(String(32), nullable=False, default="observed")
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.8)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False
    )
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False
    )
    geographic_coverage: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    dedupe_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    geom_geojson: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    source: Mapped["DataSource | None"] = relationship("DataSource")


class ImpactAssessment(Base, TimestampMixin):
    __tablename__ = "impact_assessments"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    area_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("areas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assessment_type: Mapped[str] = mapped_column(String(32), nullable=False, default="predicted")
    affected_population: Mapped[int] = mapped_column(nullable=False, default=0)
    high_risk_population: Mapped[int] = mapped_column(nullable=False, default=0)
    flooded_area_sqkm: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    road_disruption_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.75)
    data_quality_flag: Mapped[str] = mapped_column(String(32), nullable=False, default="synthetic_demo")
    model_version: Mapped[str] = mapped_column(String(64), nullable=False, default="spatial-v1")
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False
    )

    area = relationship("Area")


class DemandForecast(Base, TimestampMixin):
    __tablename__ = "demand_forecasts"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    area_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("areas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    commodity_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("commodities.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    forecast_type: Mapped[str] = mapped_column(String(32), nullable=False, default="baseline")
    quantity_required: Mapped[int] = mapped_column(nullable=False, default=0)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    confidence_interval_low: Mapped[int] = mapped_column(nullable=False, default=0)
    confidence_interval_high: Mapped[int] = mapped_column(nullable=False, default=0)
    model_run_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    generated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False
    )

    area = relationship("Area")
    commodity = relationship("Commodity")


class Alert(Base, TimestampMixin):
    __tablename__ = "alerts"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=True, index=True
    )
    region_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("monitored_regions.id", ondelete="CASCADE"), nullable=True, index=True
    )
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="warning")
    alert_type: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    threshold_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    dedupe_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    triggered_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False
    )


class MonitoredRegion(Base, TimestampMixin):
    __tablename__ = "monitored_regions"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    region_code: Mapped[str] = mapped_column(String(64), nullable=False, default="IN")
    center_lat: Mapped[float] = mapped_column(Float, nullable=False)
    center_lon: Mapped[float] = mapped_column(Float, nullable=False)
    elevation_m: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    is_coastal: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    slope_susceptibility: Mapped[float] = mapped_column(Float, nullable=False, default=0.2)
    population: Mapped[int] = mapped_column(Integer, nullable=False, default=250000)
    disaster_state: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN", index=True)
    active_incident_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_monitored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EnvironmentalObservation(Base, TimestampMixin):
    __tablename__ = "environmental_observations"
    __table_args__ = (UniqueConstraint("region_id", "dedupe_key", name="uq_env_region_dedupe"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    region_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("monitored_regions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    source_name: Mapped[str] = mapped_column(String(120), nullable=False)
    data_origin: Mapped[str] = mapped_column(String(32), nullable=False, default="live")
    metric_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.85)
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False
    )
    ingested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False
    )
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(128), nullable=True, index=True)
    raw_payload: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)


class RiskAssessment(Base, TimestampMixin):
    __tablename__ = "risk_assessments"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    region_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("monitored_regions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    hazard_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False, default="low")
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    trend: Mapped[str] = mapped_column(String(32), nullable=False, default="stable")
    is_developing_threat: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    classification: Mapped[str] = mapped_column(String(32), nullable=False, default="model_predicted_risk")
    contributing_factors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False, default="")
    recommended_actions: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    assessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), server_default=func.now(), nullable=False
    )
