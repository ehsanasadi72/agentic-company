"""Exact, revocable and audience-bound service read grants."""
from alembic import op
import sqlalchemy as sa

revision = "service_identity"
down_revision = "managed_identity"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("identity_service_grants",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("issuer", sa.String(512), nullable=False),
        sa.Column("client_id", sa.String(120), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("audience", sa.String(255), nullable=False),
        sa.Column("service_principal_id", sa.String(64), nullable=False),
        sa.Column("operation", sa.String(32), nullable=False),
        sa.Column("project_id", sa.String(36), nullable=True),
        sa.Column("task_id", sa.String(36), nullable=True),
        sa.Column("purpose", sa.String(240), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("created_by", sa.String(64), nullable=False),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_service_grant_request"),
        sa.ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"], name="fk_service_grant_project"),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"], name="fk_service_grant_task"),
        sa.CheckConstraint("(operation = 'workspace.metadata.read' AND project_id IS NULL AND task_id IS NULL) OR "
                           "(operation = 'project.task.read' AND project_id IS NOT NULL AND task_id IS NOT NULL)",
                           name="ck_service_grant_scope"),
        sa.CheckConstraint("version >= 1 AND expires_at > created_at", name="ck_service_grant_version"))
    op.create_index("ix_service_grant_workspace", "identity_service_grants", ["workspace_id", "id"])


def downgrade() -> None:
    grants = sa.table("identity_service_grants", sa.column("id"))
    if op.get_bind().scalar(sa.select(sa.func.count()).select_from(grants)):
        raise RuntimeError("Cannot discard recorded service grant history")
    op.drop_table("identity_service_grants")
