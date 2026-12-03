"""Native bounded configuration commit trees and append-only branch events."""
from alembic import op
import sqlalchemy as sa

revision = "0120_config_repository"
down_revision = "0119_agent_profile_revisions"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("workspace_config_commits",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("parent_id", sa.String(36)),
        sa.Column("merge_parent_id", sa.String(36)),
        sa.Column("tree_json", sa.Text(), nullable=False),
        sa.Column("tree_sha256", sa.String(64), nullable=False),
        sa.Column("commit_sha256", sa.String(64), nullable=False),
        sa.Column("author", sa.String(64), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_config_commit_scope"),
        sa.UniqueConstraint("workspace_id", "commit_sha256", name="uq_config_commit_sha"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_config_commit_workspace"),
        sa.ForeignKeyConstraint(["workspace_id", "parent_id"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_commit_parent"),
        sa.ForeignKeyConstraint(["workspace_id", "merge_parent_id"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_commit_merge_parent"),
        sa.CheckConstraint("merge_parent_id IS NULL OR (parent_id IS NOT NULL AND parent_id <> merge_parent_id)",
                           name="ck_config_commit_parents"))
    op.create_index("ix_workspace_config_commits_workspace_id", "workspace_config_commits", ["workspace_id"])
    op.create_table("workspace_config_branches",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(63), primary_key=True),
        sa.Column("head_commit_id", sa.String(36)),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("protected", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_config_branch_workspace"),
        sa.ForeignKeyConstraint(["workspace_id", "head_commit_id"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_branch_head"),
        sa.CheckConstraint("generation >= 1", name="ck_config_branch_generation"),
        sa.CheckConstraint("(name = 'main' AND protected) OR (name <> 'main' AND NOT protected)",
                           name="ck_config_branch_protection"))
    op.create_table("workspace_config_ref_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("branch_name", sa.String(63), nullable=False),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("previous_commit_id", sa.String(36)),
        sa.Column("head_commit_id", sa.String(36)),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("actor", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_config_ref_request"),
        sa.UniqueConstraint("workspace_id", "branch_name", "generation", name="uq_config_ref_generation"),
        sa.ForeignKeyConstraint(["workspace_id", "branch_name"], ["workspace_config_branches.workspace_id", "workspace_config_branches.name"],
                                name="fk_config_ref_event_branch"),
        sa.ForeignKeyConstraint(["workspace_id", "previous_commit_id"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_ref_event_previous"),
        sa.ForeignKeyConstraint(["workspace_id", "head_commit_id"], ["workspace_config_commits.workspace_id", "workspace_config_commits.id"],
                                name="fk_config_ref_event_head"),
        sa.CheckConstraint("generation >= 1", name="ck_config_ref_event_generation"),
        sa.CheckConstraint("kind IN ('initialize', 'branch', 'commit', 'merge')", name="ck_config_ref_event_kind"))


def downgrade():
    bind = op.get_bind()
    for table in ("workspace_config_ref_events", "workspace_config_branches", "workspace_config_commits"):
        if bind.execute(sa.text(f"SELECT 1 FROM {table} LIMIT 1")).first():
            raise RuntimeError("Cannot discard recorded Workspace configuration history")
    op.drop_table("workspace_config_ref_events")
    op.drop_table("workspace_config_branches")
    op.drop_index("ix_workspace_config_commits_workspace_id", table_name="workspace_config_commits")
    op.drop_table("workspace_config_commits")
