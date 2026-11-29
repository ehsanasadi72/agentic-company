"""Add Workspace outcomes and immutable reported measurements."""
from alembic import op
import sqlalchemy as sa

revision = "workspace_goals"
down_revision = "project_work_links"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "workspace_goals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("owner_principal_id", sa.String(64), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("metric_name", sa.String(120), nullable=False),
        sa.Column("metric_unit", sa.String(40), nullable=False),
        sa.Column("baseline_value", sa.Numeric(18, 4), nullable=False),
        sa.Column("target_value", sa.Numeric(18, 4), nullable=False),
        sa.Column("direction", sa.String(8), nullable=False),
        sa.Column("horizon_on", sa.Date(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_goal_scope_id"),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_goal_request"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_goal_workspace"),
        sa.CheckConstraint("direction IN ('increase','decrease')", name="ck_goal_direction"),
        sa.CheckConstraint("status IN ('active','archived')", name="ck_goal_status"),
        sa.CheckConstraint("(direction = 'increase' AND target_value > baseline_value) OR "
                           "(direction = 'decrease' AND target_value < baseline_value)",
                           name="ck_goal_target_direction"),
    )
    op.create_index("ix_workspace_goals_workspace_id", "workspace_goals", ["workspace_id"])
    op.create_table(
        "goal_observations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("goal_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("measured_value", sa.Numeric(18, 4), nullable=False),
        sa.Column("evidence_note", sa.String(1000), nullable=False),
        sa.Column("recorded_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "goal_id", "request_key", name="uq_goal_observation_request"),
        sa.ForeignKeyConstraint(["workspace_id", "goal_id"],
                                ["workspace_goals.workspace_id", "workspace_goals.id"],
                                name="fk_goal_observation_scope"),
    )
    op.create_index("ix_goal_observations_workspace_id", "goal_observations", ["workspace_id"])
    op.create_index("ix_goal_observations_goal_id", "goal_observations", ["goal_id"])


def downgrade():
    connection = op.get_bind()
    for table in ("goal_observations", "workspace_goals"):
        if connection.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Cannot downgrade while Goals or observations exist")
    op.drop_index("ix_goal_observations_goal_id", table_name="goal_observations")
    op.drop_index("ix_goal_observations_workspace_id", table_name="goal_observations")
    op.drop_table("goal_observations")
    op.drop_index("ix_workspace_goals_workspace_id", table_name="workspace_goals")
    op.drop_table("workspace_goals")
