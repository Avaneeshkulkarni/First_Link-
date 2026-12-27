"""Add impact_assessments and demand_forecasts tables.

Revision ID: 0004_impact_and_demand_ml
Revises: 0003_gis_and_flood_intelligence
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0004_impact_and_demand_ml"
down_revision = "0003_gis_and_flood_intelligence"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "impact_assessments",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("area_id", GUID(), sa.ForeignKey("areas.id", ondelete="CASCADE"), nullable=False),
        sa.Column("assessment_type", sa.String(length=32), nullable=False, server_default="predicted"),
        sa.Column("affected_population", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("high_risk_population", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("flooded_area_sqkm", sa.Float(), nullable=False, server_default="0"),
        sa.Column("road_disruption_pct", sa.Float(), nullable=False, server_default="0"),
        sa.Column("confidence_score", sa.Float(), nullable=False, server_default="0.75"),
        sa.Column("data_quality_flag", sa.String(length=32), nullable=False, server_default="synthetic_demo"),
        sa.Column("model_version", sa.String(length=64), nullable=False, server_default="spatial-v1"),
        sa.Column("assessed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_impact_assessments_incident_id", "impact_assessments", ["incident_id"])
    op.create_index("ix_impact_assessments_area_id", "impact_assessments", ["area_id"])

    op.create_table(
        "demand_forecasts",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("area_id", GUID(), sa.ForeignKey("areas.id", ondelete="CASCADE"), nullable=False),
        sa.Column("commodity_id", GUID(), sa.ForeignKey("commodities.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("forecast_type", sa.String(length=32), nullable=False, server_default="baseline"),
        sa.Column("quantity_required", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("priority_score", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("confidence_interval_low", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confidence_interval_high", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("model_run_id", sa.String(length=128), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_demand_forecasts_incident_id", "demand_forecasts", ["incident_id"])
    op.create_index("ix_demand_forecasts_area_id", "demand_forecasts", ["area_id"])
    op.create_index("ix_demand_forecasts_commodity_id", "demand_forecasts", ["commodity_id"])


def downgrade() -> None:
    op.drop_table("demand_forecasts")
    op.drop_table("impact_assessments")
