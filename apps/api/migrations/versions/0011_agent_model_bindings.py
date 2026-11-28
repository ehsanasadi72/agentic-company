"""Record workspace-scoped agent model selection without enabling execution."""
from alembic import op
import sqlalchemy as sa

revision = "agent_model_bindings"
down_revision = "model_profiles"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("agent_model_bindings",
        sa.Column("agent_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("model_id", sa.String(36), nullable=True),
        sa.Column("version", sa.Integer(), nullable=False))
    op.create_index("ix_agent_model_bindings_workspace_id", "agent_model_bindings", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM agent_model_bindings LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while agent model bindings exist")
    op.drop_index("ix_agent_model_bindings_workspace_id", table_name="agent_model_bindings")
    op.drop_table("agent_model_bindings")
