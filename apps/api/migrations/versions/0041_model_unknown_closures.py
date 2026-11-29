"""Record explicit conservative closure of an unknown model reservation."""
from alembic import op
import sqlalchemy as sa

revision = "model_unknown_closures"
down_revision = "model_run_tool_grant"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("model_unknown_closures",
        sa.Column("run_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("actor_principal_id", sa.String(64), nullable=False),
        sa.Column("charged_microusd", sa.BigInteger(), nullable=False),
        sa.Column("run_version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"],
                                ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_model_unknown_close_run_scope"),
        sa.UniqueConstraint("workspace_id", "request_id", name="uq_unknown_close_request"),
        sa.CheckConstraint("charged_microusd > 0", name="ck_unknown_close_charge"))
    op.create_index("ix_model_unknown_closures_workspace_id", "model_unknown_closures", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM model_unknown_closures LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while unknown Run closures exist")
    op.drop_index("ix_model_unknown_closures_workspace_id", table_name="model_unknown_closures")
    op.drop_table("model_unknown_closures")
