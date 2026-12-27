"""Add road_segments, data_sources, and hazard_observations tables.

Revision ID: 0003_gis_and_flood_intelligence
Revises: 0002_core_disaster_and_resources
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0003_gis_and_flood_intelligence"
down_revision = "0002_core_disaster_and_resources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "road_segments",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("osm_id", sa.String(length=64), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("road_class", sa.String(length=50), nullable=False, server_default="secondary"),
        sa.Column("from_node", sa.String(length=100), nullable=False),
        sa.Column("to_node", sa.String(length=100), nullable=False),
        sa.Column("length_m", sa.Float(), nullable=False, server_default="1000"),
        sa.Column("max_speed_kmh", sa.Float(), nullable=False, server_default="40"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("flood_threshold_m", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("geom_geojson", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_road_segments_osm_id", "road_segments", ["osm_id"])

    op.create_table(
        "data_sources",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("dataset", sa.String(length=200), nullable=False),
        sa.Column("url", sa.String(length=500), nullable=False),
        sa.Column("update_frequency", sa.String(length=64), nullable=False),
        sa.Column("geographic_coverage", sa.String(length=150), nullable=False),
        sa.Column("license", sa.String(length=100), nullable=False),
        sa.Column("auth_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("freshness_status", sa.String(length=32), nullable=False, server_default="stale"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_data_sources_name", "data_sources", ["name"], unique=True)

    op.create_table(
        "hazard_observations",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("disaster_type", sa.String(length=32), nullable=False, server_default="flood"),
        sa.Column("source_id", GUID(), sa.ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True),
        sa.Column("data_origin", sa.String(length=32), nullable=False, server_default="synthetic_demo"),
        sa.Column("observation_layer", sa.String(length=32), nullable=False, server_default="observed"),
        sa.Column("metric_name", sa.String(length=100), nullable=False),
        sa.Column("metric_value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.8"),
        sa.Column("observed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("geom_geojson", sa.JSON(), nullable=True),
        sa.Column("raw_payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_hazard_observations_incident_id", "hazard_observations", ["incident_id"])


def downgrade() -> None:
    op.drop_table("hazard_observations")
    op.drop_table("data_sources")
    op.drop_table("road_segments")
