"""Add incident_workflows table for end-to-end automated response orchestration.

Revision ID: 0010_incident_orchestration
Revises: 0009_continuous_monitoring_and_states
Create Date: 2026-12-28
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0010_incident_orchestration"
down_revision = "0009_continuous_monitoring_and_states"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "incident_workflows",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("organization_id", GUID(), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("region_id", GUID(), sa.ForeignKey("monitored_regions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("workflow_version", sa.String(length=32), nullable=False, server_default="v1"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
        sa.Column("current_stage", sa.String(length=64), nullable=False, server_default="detection"),
        sa.Column("stages_json", sa.JSON(), nullable=False),
        sa.Column("agent_run_id", GUID(), sa.ForeignKey("agent_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("response_plan_id", GUID(), sa.ForeignKey("response_plans.id", ondelete="SET NULL"), nullable=True),
        sa.Column("is_simulated", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("incident_id", "workflow_version", name="uq_incident_workflow_version"),
    )
    op.create_index("ix_incident_workflows_organization_id", "incident_workflows", ["organization_id"])
    op.create_index("ix_incident_workflows_incident_id", "incident_workflows", ["incident_id"])
    op.create_index("ix_incident_workflows_status", "incident_workflows", ["status"])


def downgrade() -> None:
    op.drop_table("incident_workflows")
