"""Store the default Assistant agent in its own Workspace."""
from alembic import op
import sqlalchemy as sa

revision = "workspace_assistant"
down_revision = "task_tags"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "workspace_assistant_settings",
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), primary_key=True),
        sa.Column("agent_id", sa.String(36)),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "agent_id"], ["organization_agents.workspace_id", "organization_agents.id"],
                                name="fk_workspace_assistant_agent_scope"),
    )


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM workspace_assistant_settings WHERE agent_id IS NOT NULL LIMIT 1")):
        raise RuntimeError("Workspace assistant defaults exist. Restore the matching backup before downgrading.")
    op.drop_table("workspace_assistant_settings")
