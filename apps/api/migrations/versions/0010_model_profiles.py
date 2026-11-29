"""Persist model selections scoped to provider connections."""
from alembic import op
import sqlalchemy as sa

revision = "model_profiles"
down_revision = "model_connections"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("model_profiles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("model_id", sa.String(200), nullable=False),
        sa.Column("connection_version", sa.Integer(), nullable=False),
        sa.Column("reasoning_effort", sa.String(16), nullable=False),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_model_profile_request"),
        sa.UniqueConstraint("connection_id", "model_id", name="uq_connection_model_id"))
    op.create_index("ix_model_profiles_workspace_id", "model_profiles", ["workspace_id"])
    op.create_index("ix_model_profiles_connection_id", "model_profiles", ["connection_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM model_profiles LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while model profiles exist")
    op.drop_index("ix_model_profiles_connection_id", table_name="model_profiles")
    op.drop_index("ix_model_profiles_workspace_id", table_name="model_profiles")
    op.drop_table("model_profiles")
