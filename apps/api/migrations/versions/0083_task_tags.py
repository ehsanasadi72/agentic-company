"""Add scoped tags to existing business tasks."""
from alembic import op
import sqlalchemy as sa

revision = "task_tags"
down_revision = "project_advisory_budgets"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "task_tags",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("task_id", sa.String(36), primary_key=True),
        sa.Column("tag_key", sa.String(80), primary_key=True),
        sa.Column("label", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                                name="fk_task_tag_scope", ondelete="CASCADE"),
    )
    op.create_index("ix_task_tags_workspace_tag", "task_tags", ["workspace_id", "tag_key", "task_id"])


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM task_tags LIMIT 1")):
        raise RuntimeError("Task tags exist. Restore the matching backup before downgrading.")
    op.drop_table("task_tags")
