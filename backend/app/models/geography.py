import uuid
from sqlalchemy import Float, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import GUID, TimestampMixin, new_uuid


class Area(Base, TimestampMixin):
    __tablename__ = "areas"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    admin_level: Mapped[str] = mapped_column(String(50), nullable=False, default="taluka")
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("areas.id", ondelete="SET NULL"), nullable=True
    )
    population: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    households: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    vulnerable_population: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    centroid_lat: Mapped[float] = mapped_column(Float, nullable=False)
    centroid_lon: Mapped[float] = mapped_column(Float, nullable=False)
    boundary_geojson: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    shelters: Mapped[list["Shelter"]] = relationship("Shelter", back_populates="area")


class Shelter(Base, TimestampMixin):
    __tablename__ = "shelters"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    area_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("areas.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    current_occupancy: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    lat: Mapped[float] = mapped_column(Float, nullable=False)
    lon: Mapped[float] = mapped_column(Float, nullable=False)

    area: Mapped["Area"] = relationship("Area", back_populates="shelters")


class RoadSegment(Base, TimestampMixin):
    __tablename__ = "road_segments"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    osm_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    road_class: Mapped[str] = mapped_column(String(50), nullable=False, default="secondary")
    from_node: Mapped[str] = mapped_column(String(100), nullable=False)
    to_node: Mapped[str] = mapped_column(String(100), nullable=False)
    length_m: Mapped[float] = mapped_column(Float, nullable=False, default=1000.0)
    max_speed_kmh: Mapped[float] = mapped_column(Float, nullable=False, default=40.0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="open")
    flood_threshold_m: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    geom_geojson: Mapped[dict] = mapped_column(JSON, nullable=False)
