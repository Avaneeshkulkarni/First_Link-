"""Add monitored_regions, environmental_observations, risk_assessments, warehouse contacts, and alert extensions.

Revision ID: 0009_continuous_monitoring_and_states
Revises: 0008_realtime_ingestion_and_alerts
Create Date: 2026-12-28
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0009_continuous_monitoring_and_states"
down_revision = "0008_realtime_ingestion_and_alerts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("warehouses", sa.Column("contact_name", sa.String(length=120), nullable=False, server_default=""))
    op.add_column("warehouses", sa.Column("contact_phone", sa.String(length=50), nullable=False, server_default=""))
    op.add_column("warehouses", sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("warehouses", sa.Column("is_sample", sa.Boolean(), nullable=False, server_default=sa.false()))

    op.create_table(
        "monitored_regions",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("region_code", sa.String(length=64), nullable=False, server_default="IN"),
        sa.Column("center_lat", sa.Float(), nullable=False),
        sa.Column("center_lon", sa.Float(), nullable=False),
        sa.Column("elevation_m", sa.Float(), nullable=False, server_default="100"),
        sa.Column("is_coastal", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("slope_susceptibility", sa.Float(), nullable=False, server_default="0.2"),
        sa.Column("population", sa.Integer(), nullable=False, server_default="250000"),
        sa.Column("disaster_state", sa.String(length=32), nullable=False, server_default="NORMAL"),
        sa.Column("active_incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_monitored_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_monitored_regions_organization_id", "monitored_regions", ["organization_id"])
    op.create_index("ix_monitored_regions_disaster_state", "monitored_regions", ["disaster_state"])

    op.create_table(
        "environmental_observations",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("region_id", GUID(), sa.ForeignKey("monitored_regions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", GUID(), sa.ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_name", sa.String(length=120), nullable=False),
        sa.Column("data_origin", sa.String(length=32), nullable=False, server_default="live"),
        sa.Column("metric_name", sa.String(length=100), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.85"),
        sa.Column("observed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("ingested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("dedupe_key", sa.String(length=128), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("region_id", "dedupe_key", name="uq_env_region_dedupe"),
    )
    op.create_index("ix_environmental_observations_region_id", "environmental_observations", ["region_id"])
    op.create_index("ix_environmental_observations_metric_name", "environmental_observations", ["metric_name"])

    op.create_table(
        "risk_assessments",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("region_id", GUID(), sa.ForeignKey("monitored_regions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hazard_type", sa.String(length=32), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False, server_default="low"),
        sa.Column("risk_score", sa.Float(), nullable=False, server_default="0"),
        sa.Column("trend", sa.String(length=32), nullable=False, server_default="stable"),
        sa.Column("is_developing_threat", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("classification", sa.String(length=32), nullable=False, server_default="model_predicted_risk"),
        sa.Column("contributing_factors", sa.JSON(), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False, server_default=""),
        sa.Column("recommended_actions", sa.JSON(), nullable=False),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("assessed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_risk_assessments_organization_id", "risk_assessments", ["organization_id"])
    op.create_index("ix_risk_assessments_region_id", "risk_assessments", ["region_id"])

    with op.batch_alter_table("alerts") as batch_op:
        batch_op.alter_column("incident_id", existing_type=GUID(), nullable=True)
        batch_op.add_column(sa.Column("region_id", GUID(), nullable=True))
        batch_op.add_column(sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch_op.add_column(sa.Column("dedupe_key", sa.String(length=128), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("alerts") as batch_op:
        batch_op.drop_column("dedupe_key")
        batch_op.drop_column("is_simulated")
        batch_op.drop_column("region_id")
        batch_op.alter_column("incident_id", existing_type=GUID(), nullable=False)

    op.drop_table("risk_assessments")
    op.drop_table("environmental_observations")
    op.drop_table("monitored_regions")
    op.drop_column("warehouses", "is_sample")
    op.drop_column("warehouses", "is_verified")
    op.drop_column("warehouses", "contact_phone")
    op.drop_column("warehouses", "contact_name")
