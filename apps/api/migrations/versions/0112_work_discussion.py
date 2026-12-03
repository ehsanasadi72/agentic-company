"""Preserve versioned human Task discussion and tombstone history."""
from alembic import op
import sqlalchemy as sa

revision = "work_discussion"
down_revision = "agent_model_presets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "work_discussion_revisions",
        sa.Column("comment_id", sa.String(36), primary_key=True),
        sa.Column("version", sa.Integer(), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=False),
        sa.Column("author_principal_id", sa.String(64), nullable=False),
        sa.Column("author_name", sa.String(120), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("artifact_id", sa.String(36), nullable=True),
        sa.Column("artifact_sha256", sa.String(64), nullable=True),
        sa.Column("tombstone", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                                name="fk_discussion_task_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "artifact_id"], ["managed_artifacts.workspace_id", "managed_artifacts.id"],
                                name="fk_discussion_artifact_scope"),
        sa.UniqueConstraint("workspace_id", "task_id", "author_principal_id", "request_id",
                            name="uq_discussion_request"),
        sa.CheckConstraint("version >= 1", name="ck_discussion_version"),
        sa.CheckConstraint("(artifact_id IS NULL AND artifact_sha256 IS NULL) OR "
                           "(artifact_id IS NOT NULL AND artifact_sha256 IS NOT NULL)",
                           name="ck_discussion_artifact_pair"),
        sa.CheckConstraint("(tombstone AND body = '' AND artifact_id IS NULL) OR "
                           "(NOT tombstone AND length(body) BETWEEN 1 AND 4000)",
                           name="ck_discussion_body"),
    )
    op.create_index("ix_discussion_task_cursor", "work_discussion_revisions",
                    ["workspace_id", "task_id", "version", "created_at", "comment_id"])


def downgrade() -> None:
    table = sa.table("work_discussion_revisions", sa.column("comment_id", sa.String(36)))
    if op.get_bind().scalar(sa.select(sa.func.count()).select_from(table)):
        raise RuntimeError("Cannot discard recorded work discussion history")
    op.drop_table("work_discussion_revisions")
