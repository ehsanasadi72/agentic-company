"""Store workspace-scoped provider metadata and encrypted credentials."""
from alembic import op
import sqlalchemy as sa

revision = "model_connections"
down_revision = "private_conversations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("model_connections",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("provider_kind", sa.String(32), nullable=False),
        sa.Column("transport", sa.String(32), nullable=False),
        sa.Column("base_url", sa.String(500), nullable=False),
        sa.Column("credential_envelope", sa.Text(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_model_connection_request"))
    op.create_index("ix_model_connections_workspace_id", "model_connections", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM model_connections LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while model connections exist")
    op.drop_index("ix_model_connections_workspace_id", table_name="model_connections")
    op.drop_table("model_connections")
