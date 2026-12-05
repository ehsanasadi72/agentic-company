"""Immutable native change provenance for evaluated Skill improvements."""
from alembic import op
import sqlalchemy as sa

revision = "0134_improvement_changes"
down_revision = "0133_conversation_compactions"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("skill_improvement_changes",
        sa.Column("improvement_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("change_id", sa.String(36), nullable=False),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("revision_id", sa.String(36), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("review_sha256", sa.String(64), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("suite_sha256", sa.String(64), nullable=False),
        sa.Column("candidate_tree_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "change_id", name="uq_improvement_native_change"),
        sa.UniqueConstraint("workspace_id", "revision_id", name="uq_improvement_native_revision"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_improvement_change_request"),
        sa.ForeignKeyConstraint(["improvement_id"], ["skill_improvements.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "change_id"],
                                ["workspace_config_changes.workspace_id", "workspace_config_changes.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "slug", "revision_id"],
                                ["skill_revisions.workspace_id", "skill_revisions.slug", "skill_revisions.id"]))
    op.create_index("ix_skill_improvement_changes_workspace_id", "skill_improvement_changes", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM skill_improvement_changes LIMIT 1")).first() is not None:
        raise RuntimeError("Refusing to discard evaluated improvement change provenance")
    op.drop_index("ix_skill_improvement_changes_workspace_id", table_name="skill_improvement_changes")
    op.drop_table("skill_improvement_changes")
