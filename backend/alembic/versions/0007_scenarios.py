"""Add scenarios table for isolated what-if simulations.

Revision ID: 0007_scenarios
Revises: 0006_agent_orchestration
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0007_scenarios"
down_revision = "0006_agent_orchestration"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scenarios",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("base_plan_id", GUID(), sa.ForeignKey("response_plans.id", ondelete="SET NULL"), nullable=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("perturbations_json", sa.JSON(), nullable=False),
        sa.Column("comparison_metrics_json", sa.JSON(), nullable=False),
        sa.Column("simulated_plan_json", sa.JSON(), nullable=False),
        sa.Column("created_by", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_scenarios_incident_id", "scenarios", ["incident_id"])


def downgrade() -> None:
    op.drop_table("scenarios")
