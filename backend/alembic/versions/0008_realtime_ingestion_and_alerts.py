"""Add multi-incident geo-bounds, observation provenance/dedupe, data_source health, and alerts.

Revision ID: 0008_realtime_ingestion_and_alerts
Revises: 0007_scenarios
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0008_realtime_ingestion_and_alerts"
down_revision = "0007_scenarios"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("incidents", sa.Column("center_lat", sa.Float(), nullable=True))
    op.add_column("incidents", sa.Column("center_lon", sa.Float(), nullable=True))
    op.add_column("incidents", sa.Column("bbox_json", sa.JSON(), nullable=True))
    op.add_column("incidents", sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.false()))

    op.add_column("data_sources", sa.Column("refresh_interval_minutes", sa.Integer(), nullable=False, server_default="60"))
    op.add_column("data_sources", sa.Column("connector_status", sa.String(length=32), nullable=False, server_default="unconfigured"))
    op.add_column("data_sources", sa.Column("last_error", sa.Text(), nullable=True))
    op.add_column("data_sources", sa.Column("consecutive_failures", sa.Integer(), nullable=False, server_default="0"))

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.add_column("hazard_observations", sa.Column("ingested_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    else:
        op.add_column("hazard_observations", sa.Column("ingested_at", sa.DateTime(timezone=True), nullable=True))
        op.execute("UPDATE hazard_observations SET ingested_at = observed_at WHERE ingested_at IS NULL")
    op.add_column("hazard_observations", sa.Column("geographic_coverage", sa.String(length=200), nullable=False, server_default=""))
    op.add_column("hazard_observations", sa.Column("dedupe_key", sa.String(length=128), nullable=True))
    op.create_index("ix_hazard_observations_dedupe_key", "hazard_observations", ["dedupe_key"])
    with op.batch_alter_table("hazard_observations") as batch_op:
        batch_op.create_unique_constraint("uq_obs_incident_dedupe", ["incident_id", "dedupe_key"])

    op.create_table(
        "alerts",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="warning"),
        sa.Column("alert_type", sa.String(length=64), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=True),
        sa.Column("threshold_value", sa.Float(), nullable=True),
        sa.Column("is_acknowledged", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("triggered_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_alerts_organization_id", "alerts", ["organization_id"])
    op.create_index("ix_alerts_incident_id", "alerts", ["incident_id"])


def downgrade() -> None:
    op.drop_table("alerts")
    with op.batch_alter_table("hazard_observations") as batch_op:
        batch_op.drop_constraint("uq_obs_incident_dedupe", type_="unique")
    op.drop_index("ix_hazard_observations_dedupe_key", table_name="hazard_observations")
    op.drop_column("hazard_observations", "dedupe_key")
    op.drop_column("hazard_observations", "geographic_coverage")
    op.drop_column("hazard_observations", "ingested_at")
    op.drop_column("data_sources", "consecutive_failures")
    op.drop_column("data_sources", "last_error")
    op.drop_column("data_sources", "connector_status")
    op.drop_column("data_sources", "refresh_interval_minutes")
    op.drop_column("incidents", "is_demo")
    op.drop_column("incidents", "bbox_json")
    op.drop_column("incidents", "center_lon")
    op.drop_column("incidents", "center_lat")
