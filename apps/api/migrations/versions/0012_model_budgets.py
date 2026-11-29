"""Track fixed model budget reservations and actual provider charges."""
from alembic import op
import sqlalchemy as sa

revision = "model_budgets"
down_revision = "agent_model_bindings"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("model_budgets",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("limit_microusd", sa.BigInteger(), nullable=False),
        sa.Column("reserved_microusd", sa.BigInteger(), nullable=False),
        sa.Column("spent_microusd", sa.BigInteger(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False))
    op.create_table("model_budget_reservations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("reserved_microusd", sa.BigInteger(), nullable=False),
        sa.Column("actual_microusd", sa.BigInteger(), nullable=True),
        sa.Column("state", sa.String(16), nullable=False),
        sa.UniqueConstraint("workspace_id", "run_id", name="uq_model_budget_workspace_run"))
    op.create_index("ix_model_budget_reservations_workspace_id", "model_budget_reservations", ["workspace_id"])


def downgrade():
    bind = op.get_bind()
    if (bind.execute(sa.text("SELECT 1 FROM model_budgets LIMIT 1")).first() or
            bind.execute(sa.text("SELECT 1 FROM model_budget_reservations LIMIT 1")).first()):
        raise RuntimeError("Cannot downgrade while model budgets or reservations exist")
    op.drop_index("ix_model_budget_reservations_workspace_id", table_name="model_budget_reservations")
    op.drop_table("model_budget_reservations")
    op.drop_table("model_budgets")
