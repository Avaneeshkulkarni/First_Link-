"""Add response_plans, allocations, deliveries, and approvals tables.

Revision ID: 0005_logistics_optimization
Revises: 0004_impact_and_demand_ml
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0005_logistics_optimization"
down_revision = "0004_impact_and_demand_ml"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "response_plans",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_name", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="draft"),
        sa.Column("optimizer_mode", sa.String(length=32), nullable=False, server_default="ortools"),
        sa.Column("objective_value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("fulfillment_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("unmet_critical_demand", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_distance_km", sa.Float(), nullable=False, server_default="0"),
        sa.Column("estimated_time_min", sa.Float(), nullable=False, server_default="0"),
        sa.Column("vehicle_utilization_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("execution_time_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("is_feasible", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("infeasibility_reason", sa.Text(), nullable=True),
        sa.Column("created_by", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_response_plans_incident_id", "response_plans", ["incident_id"])
    op.create_index("ix_response_plans_status", "response_plans", ["status"])

    op.create_table(
        "allocations",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("response_plan_id", GUID(), sa.ForeignKey("response_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("warehouse_id", GUID(), sa.ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("area_id", GUID(), sa.ForeignKey("areas.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("commodity_id", GUID(), sa.ForeignKey("commodities.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("quantity_allocated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("priority_tier", sa.String(length=32), nullable=False, server_default="high"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_allocations_response_plan_id", "allocations", ["response_plan_id"])

    op.create_table(
        "deliveries",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("response_plan_id", GUID(), sa.ForeignKey("response_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("vehicle_id", GUID(), sa.ForeignKey("vehicles.id", ondelete="SET NULL"), nullable=True),
        sa.Column("warehouse_id", GUID(), sa.ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("destination_area_id", GUID(), sa.ForeignKey("areas.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("route_json", sa.JSON(), nullable=False),
        sa.Column("distance_km", sa.Float(), nullable=False, server_default="0"),
        sa.Column("eta_minutes", sa.Float(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="planned"),
        sa.Column("cargo_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_deliveries_response_plan_id", "deliveries", ["response_plan_id"])

    op.create_table(
        "approvals",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("response_plan_id", GUID(), sa.ForeignKey("response_plans.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requested_by", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewer_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("decision", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("comments", sa.Text(), nullable=False, server_default=""),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_approvals_response_plan_id", "approvals", ["response_plan_id"])
    op.create_index("ix_approvals_decision", "approvals", ["decision"])


def downgrade() -> None:
    op.drop_table("approvals")
    op.drop_table("deliveries")
    op.drop_table("allocations")
    op.drop_table("response_plans")
