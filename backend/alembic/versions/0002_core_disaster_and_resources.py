"""Core disaster, area, warehouse, inventory, vehicle, shelter, and field report tables.

Revision ID: 0002_core_disaster_and_resources
Revises: 0001_initial_auth_and_audit
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0002_core_disaster_and_resources"
down_revision = "0001_initial_auth_and_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "areas",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("admin_level", sa.String(length=50), nullable=False, server_default="taluka"),
        sa.Column("parent_id", GUID(), sa.ForeignKey("areas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("population", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("households", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("vulnerable_population", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("centroid_lat", sa.Float(), nullable=False),
        sa.Column("centroid_lon", sa.Float(), nullable=False),
        sa.Column("boundary_geojson", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_areas_name", "areas", ["name"])

    op.create_table(
        "shelters",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("area_id", GUID(), sa.ForeignKey("areas.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="100"),
        sa.Column("current_occupancy", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_shelters_organization_id", "shelters", ["organization_id"])
    op.create_index("ix_shelters_area_id", "shelters", ["area_id"])

    op.create_table(
        "incidents",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("disaster_type", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("region_name", sa.String(length=150), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False, server_default="high"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_incidents_organization_id", "incidents", ["organization_id"])
    op.create_index("ix_incidents_disaster_type", "incidents", ["disaster_type"])
    op.create_index("ix_incidents_status", "incidents", ["status"])

    op.create_table(
        "incident_areas",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("area_id", GUID(), sa.ForeignKey("areas.id", ondelete="CASCADE"), nullable=False),
        sa.Column("impact_status", sa.String(length=32), nullable=False, server_default="affected"),
        sa.Column("observed_severity", sa.String(length=32), nullable=False, server_default="moderate"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("incident_id", "area_id", name="uq_incident_area"),
    )
    op.create_index("ix_incident_areas_incident_id", "incident_areas", ["incident_id"])
    op.create_index("ix_incident_areas_area_id", "incident_areas", ["area_id"])

    op.create_table(
        "field_reports",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("area_id", GUID(), sa.ForeignKey("areas.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reporter_id", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("report_type", sa.String(length=50), nullable=False, server_default="situation"),
        sa.Column("urgency", sa.String(length=32), nullable=False, server_default="high"),
        sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("lat", sa.Float(), nullable=True),
        sa.Column("lon", sa.Float(), nullable=True),
        sa.Column("reported_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_field_reports_organization_id", "field_reports", ["organization_id"])
    op.create_index("ix_field_reports_incident_id", "field_reports", ["incident_id"])

    op.create_table(
        "warehouses",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("capacity_tons", sa.Float(), nullable=False, server_default="500"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="operational"),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lon", sa.Float(), nullable=False),
        sa.Column("address", sa.String(length=300), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_warehouses_organization_id", "warehouses", ["organization_id"])
    op.create_index("ix_warehouses_code", "warehouses", ["code"])

    op.create_table(
        "commodities",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("code", sa.String(length=50), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("unit", sa.String(length=32), nullable=False),
        sa.Column("weight_kg_per_unit", sa.Float(), nullable=False, server_default="1"),
        sa.Column("volume_m3_per_unit", sa.Float(), nullable=False, server_default="0.01"),
        sa.Column("is_critical", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_commodities_code", "commodities", ["code"], unique=True)

    op.create_table(
        "inventory",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("warehouse_id", GUID(), sa.ForeignKey("warehouses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("commodity_id", GUID(), sa.ForeignKey("commodities.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("quantity_available", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("quantity_reserved", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("reorder_threshold", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("warehouse_id", "commodity_id", name="uq_warehouse_commodity"),
        sa.CheckConstraint("quantity_available >= 0", name="ck_inventory_available_non_negative"),
        sa.CheckConstraint("quantity_reserved >= 0", name="ck_inventory_reserved_non_negative"),
    )
    op.create_index("ix_inventory_warehouse_id", "inventory", ["warehouse_id"])
    op.create_index("ix_inventory_commodity_id", "inventory", ["commodity_id"])

    op.create_table(
        "inventory_transactions",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("inventory_id", GUID(), sa.ForeignKey("inventory.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tx_type", sa.String(length=32), nullable=False),
        sa.Column("quantity_delta", sa.Integer(), nullable=False),
        sa.Column("balance_after", sa.Integer(), nullable=False),
        sa.Column("reference_type", sa.String(length=64), nullable=False, server_default="manual"),
        sa.Column("reference_id", sa.String(length=100), nullable=True),
        sa.Column("performed_by", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_inventory_transactions_inventory_id", "inventory_transactions", ["inventory_id"])

    op.create_table(
        "vehicles",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("warehouse_id", GUID(), sa.ForeignKey("warehouses.id", ondelete="SET NULL"), nullable=True),
        sa.Column("registration_no", sa.String(length=64), nullable=False),
        sa.Column("vehicle_type", sa.String(length=50), nullable=False),
        sa.Column("capacity_kg", sa.Float(), nullable=False, server_default="5000"),
        sa.Column("capacity_m3", sa.Float(), nullable=False, server_default="20"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="available"),
        sa.Column("current_lat", sa.Float(), nullable=True),
        sa.Column("current_lon", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_vehicles_organization_id", "vehicles", ["organization_id"])
    op.create_index("ix_vehicles_registration_no", "vehicles", ["registration_no"], unique=True)
    op.create_index("ix_vehicles_status", "vehicles", ["status"])


def downgrade() -> None:
    op.drop_table("vehicles")
    op.drop_table("inventory_transactions")
    op.drop_table("inventory")
    op.drop_table("commodities")
    op.drop_table("warehouses")
    op.drop_table("field_reports")
    op.drop_table("incident_areas")
    op.drop_table("incidents")
    op.drop_table("shelters")
    op.drop_table("areas")
