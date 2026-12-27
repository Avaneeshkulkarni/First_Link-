"""Add agent_runs and agent_events tables.

Revision ID: 0006_agent_orchestration
Revises: 0005_logistics_optimization
Create Date: 2026-12-27
"""

from alembic import op
import sqlalchemy as sa

from app.models.base import GUID

revision = "0006_agent_orchestration"
down_revision = "0005_logistics_optimization"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agent_runs",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("incident_id", GUID(), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("triggered_by", GUID(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="running"),
        sa.Column("current_node", sa.String(length=64), nullable=False, server_default="situation_agent"),
        sa.Column("checkpoint_id", sa.String(length=128), nullable=False),
        sa.Column("state_snapshot", sa.JSON(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_agent_runs_incident_id", "agent_runs", ["incident_id"])
    op.create_index("ix_agent_runs_status", "agent_runs", ["status"])

    op.create_table(
        "agent_events",
        sa.Column("id", GUID(), primary_key=True, nullable=False),
        sa.Column("agent_run_id", GUID(), sa.ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_name", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False, server_default="node_completed"),
        sa.Column("tool_name", sa.String(length=100), nullable=True),
        sa.Column("input_summary", sa.JSON(), nullable=False),
        sa.Column("output_summary", sa.JSON(), nullable=False),
        sa.Column("evidence_refs", sa.JSON(), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_agent_events_agent_run_id", "agent_events", ["agent_run_id"])


def downgrade() -> None:
    op.drop_table("agent_events")
    op.drop_table("agent_runs")
