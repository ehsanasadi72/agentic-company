"""Add optional Workspace projects without requiring a site or repository."""
from alembic import op
import sqlalchemy as sa

revision = "workspace_projects"
down_revision = "task_interaction_scope_fk"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "projects",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_digest", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(500), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_project_scope_id"),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_project_request"),
        sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_project_workspace"),
        sa.CheckConstraint("status IN ('active','archived')", name="ck_project_status"),
    )
    op.create_index("ix_projects_workspace_id", "projects", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM projects LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while projects exist")
    op.drop_index("ix_projects_workspace_id", table_name="projects")
    op.drop_table("projects")
