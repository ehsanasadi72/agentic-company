"""Remember the exact task attention cue each operator has read."""
from alembic import op
import sqlalchemy as sa

revision = "task_attention_reads"
down_revision = "model_prompt_skills"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("task_attention_reads",
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=False),
        sa.Column("principal_id", sa.String(64), nullable=False),
        sa.Column("cue", sa.String(64), nullable=False),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("workspace_id", "task_id", "principal_id"),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                                name="fk_attention_read_task_scope", ondelete="CASCADE"))


def downgrade():
    op.drop_table("task_attention_reads")
