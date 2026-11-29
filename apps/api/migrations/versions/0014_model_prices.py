"""Persist versioned, manually declared model token prices."""
from alembic import op
import sqlalchemy as sa

revision = "model_prices"
down_revision = "model_runs"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("model_price_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("connection_id", sa.String(36), nullable=False),
        sa.Column("model_profile_id", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("input_microusd_per_million", sa.BigInteger(), nullable=False),
        sa.Column("output_microusd_per_million", sa.BigInteger(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "model_profile_id", "revision", name="uq_model_price_revision"))
    op.create_index("ix_model_price_revisions_workspace_id", "model_price_revisions", ["workspace_id"])
    op.create_index("ix_model_price_revisions_model_profile_id", "model_price_revisions", ["model_profile_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM model_price_revisions LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while model price revisions exist")
    op.drop_index("ix_model_price_revisions_model_profile_id", table_name="model_price_revisions")
    op.drop_index("ix_model_price_revisions_workspace_id", table_name="model_price_revisions")
    op.drop_table("model_price_revisions")
