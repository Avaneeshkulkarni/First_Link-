import uuid
from datetime import UTC, datetime
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import GUID, TimestampMixin, new_uuid


class ResponsePlan(Base, TimestampMixin):
    __tablename__ = "response_plans"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft", index=True)
    optimizer_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="ortools")
    objective_value: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    fulfillment_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    unmet_critical_demand: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    estimated_time_min: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    vehicle_utilization_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    execution_time_ms: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    is_feasible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    infeasibility_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )

    allocations: Mapped[list["Allocation"]] = relationship(
        "Allocation", back_populates="response_plan", cascade="all, delete-orphan"
    )
    deliveries: Mapped[list["Delivery"]] = relationship(
        "Delivery", back_populates="response_plan", cascade="all, delete-orphan"
    )
    approvals: Mapped[list["Approval"]] = relationship(
        "Approval", back_populates="response_plan", cascade="all, delete-orphan"
    )


class Allocation(Base, TimestampMixin):
    __tablename__ = "allocations"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    response_plan_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("response_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    area_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("areas.id", ondelete="RESTRICT"), nullable=False
    )
    commodity_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("commodities.id", ondelete="RESTRICT"), nullable=False
    )
    quantity_allocated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    priority_tier: Mapped[str] = mapped_column(String(32), nullable=False, default="high")

    response_plan: Mapped["ResponsePlan"] = relationship("ResponsePlan", back_populates="allocations")
    warehouse = relationship("Warehouse")
    area = relationship("Area")
    commodity = relationship("Commodity")


class Delivery(Base, TimestampMixin):
    __tablename__ = "deliveries"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    response_plan_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("response_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True
    )
    warehouse_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    destination_area_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("areas.id", ondelete="RESTRICT"), nullable=False
    )
    route_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    eta_minutes: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="planned")
    cargo_json: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)

    response_plan: Mapped["ResponsePlan"] = relationship("ResponsePlan", back_populates="deliveries")
    vehicle = relationship("Vehicle")
    warehouse = relationship("Warehouse")
    destination_area = relationship("Area")


class Approval(Base, TimestampMixin):
    __tablename__ = "approvals"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=new_uuid)
    response_plan_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("response_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    requested_by: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    decision: Mapped[str] = mapped_column(String(32), nullable=False, default="pending", index=True)
    comments: Mapped[str] = mapped_column(Text, nullable=False, default="")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    response_plan: Mapped["ResponsePlan"] = relationship("ResponsePlan", back_populates="approvals")
