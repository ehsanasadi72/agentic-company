"""Persist bounded model dispatch intents."""
from alembic import op
import sqlalchemy as sa

revision = "model_runs"
down_revision = "model_budgets"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("model_runs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("agent_id", sa.String(36), nullable=False),
        sa.Column("budget_microusd", sa.BigInteger(), nullable=False),
        sa.Column("config_snapshot_json", sa.Text(), nullable=False),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "request_key", name="uq_model_run_request"))
    op.create_index("ix_model_runs_workspace_id", "model_runs", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM model_runs LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while model runs exist")
    op.drop_index("ix_model_runs_workspace_id", table_name="model_runs")
    op.drop_table("model_runs")
