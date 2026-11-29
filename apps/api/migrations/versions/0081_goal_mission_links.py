"""Preserve the workspace-scoped relationship between a Goal and its Missions."""
from alembic import op
import sqlalchemy as sa

revision = "goal_mission_links"
down_revision = "mission_plan_model_runs"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "goal_mission_links",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("mission_id", sa.String(36), primary_key=True),
        sa.Column("goal_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36)),
        sa.Column("linked_by_principal_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "goal_id"], ["workspace_goals.workspace_id", "workspace_goals.id"],
                                name="fk_goal_mission_goal_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "mission_id"], ["missions.workspace_id", "missions.id"],
                                name="fk_goal_mission_mission_scope"),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_goal_mission_request"),
    )
    op.create_index("ix_goal_mission_links_goal", "goal_mission_links",
                    ["workspace_id", "goal_id", "created_at", "mission_id"])


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM goal_mission_links LIMIT 1")):
        raise RuntimeError("Goal Mission links exist. Restore the matching backup before downgrading.")
    op.drop_table("goal_mission_links")
