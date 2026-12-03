"""Reviewed native configuration change requests bound to exact candidate trees."""
from alembic import op
import sqlalchemy as sa

revision = "0121_config_changes"
down_revision = "0120_config_repository"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("workspace_config_changes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("source_name", sa.String(63), nullable=False),
        sa.Column("target_name", sa.String(63), nullable=False),
        sa.Column("source_generation", sa.Integer(), nullable=False),
        sa.Column("target_generation", sa.Integer(), nullable=False),
        sa.Column("source_head", sa.String(36), nullable=False),
        sa.Column("target_head", sa.String(36)),
        sa.Column("base_commit_id", sa.String(36)),
        sa.Column("preview_sha256", sa.String(64), nullable=False),
        sa.Column("candidate_tree_json", sa.Text(), nullable=False),
        sa.Column("candidate_tree_sha256", sa.String(64), nullable=False),
        sa.Column("reason", sa.String(1000), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("merge_commit_id", sa.String(36)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_config_change_scope"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_config_change_request"),
        sa.ForeignKeyConstraint(["workspace_id", "source_name"], ["workspace_config_branches.workspace_id", "workspace_config_branches.name"],
                                name="fk_config_change_source"),
        sa.ForeignKeyConstraint(["workspace_id", "target_name"], ["workspace_config_branches.workspace_id", "workspace_config_branches.name"],
                                name="fk_config_change_target"),
        sa.ForeignKeyConstraint(["workspace_id", "source_head"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_change_source_head"),
        sa.ForeignKeyConstraint(["workspace_id", "target_head"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_change_target_head"),
        sa.ForeignKeyConstraint(["workspace_id", "base_commit_id"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_change_base"),
        sa.ForeignKeyConstraint(["workspace_id", "merge_commit_id"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_change_merge"),
        sa.CheckConstraint("source_name <> target_name", name="ck_config_change_branches"),
        sa.CheckConstraint("version >= 1 AND source_generation >= 1 AND target_generation >= 1", name="ck_config_change_versions"),
        sa.CheckConstraint("state IN ('open', 'approved', 'changes_required', 'merged')", name="ck_config_change_state"),
        sa.CheckConstraint("(state = 'merged' AND merge_commit_id IS NOT NULL) OR (state <> 'merged' AND merge_commit_id IS NULL)",
                           name="ck_config_change_result"))
    op.create_index("ix_workspace_config_changes_workspace_id", "workspace_config_changes", ["workspace_id"])
    op.create_table("workspace_config_reviews",
        sa.Column("change_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("reviewer", sa.String(64), nullable=False),
        sa.Column("authority", sa.String(24), nullable=False),
        sa.Column("decision", sa.String(24), nullable=False),
        sa.Column("note", sa.String(1000), nullable=False),
        sa.Column("preview_sha256", sa.String(64), nullable=False),
        sa.Column("candidate_tree_sha256", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_config_review_request"),
        sa.ForeignKeyConstraint(["workspace_id", "change_id"], ["workspace_config_changes.workspace_id", "workspace_config_changes.id"],
                                name="fk_config_review_change"),
        sa.CheckConstraint("decision IN ('accepted', 'changes_required')", name="ck_config_review_decision"),
        sa.CheckConstraint("authority IN ('human_reviewer', 'local_confirmation')", name="ck_config_review_authority"))


def downgrade():
    bind = op.get_bind()
    for table in ("workspace_config_reviews", "workspace_config_changes"):
        if bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Cannot discard recorded Workspace configuration review history")
    op.drop_table("workspace_config_reviews")
    op.drop_index("ix_workspace_config_changes_workspace_id", table_name="workspace_config_changes")
    op.drop_table("workspace_config_changes")
