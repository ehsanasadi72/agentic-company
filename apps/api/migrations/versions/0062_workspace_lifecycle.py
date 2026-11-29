"""Add versioned Workspace configuration and archival state."""

from alembic import op
import sqlalchemy as sa

revision = "workspace_lifecycle"
down_revision = "team_template_origin"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("workspaces", sa.Column("version", sa.Integer(), nullable=False, server_default="1"))
    op.add_column("workspaces", sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    connection = op.get_bind()
    if connection.exec_driver_sql(
        "SELECT 1 FROM workspaces WHERE archived_at IS NOT NULL OR version <> 1 LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while application data exists for the Workspace lifecycle")
    with op.batch_alter_table("workspaces") as batch:
        batch.drop_column("archived_at")
        batch.drop_column("version")
