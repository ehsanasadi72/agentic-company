"""Plan-bound clarification history and process observations."""
from alembic import op
import sqlalchemy as sa
revision = "ux_evidence"
down_revision = "phase5_identity"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("plan_clarifications",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("plan_sha256", sa.String(64), nullable=False),
        sa.Column("question_index", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("created_at", sa.Integer(), nullable=False),
        sa.UniqueConstraint("mission_id", "plan_sha256", "question_index", "version", name="uq_plan_clarification_version"))
    op.create_index("ix_plan_clarifications_workspace_id", "plan_clarifications", ["workspace_id"])
    op.create_index("ix_plan_clarifications_mission_id", "plan_clarifications", ["mission_id"])
    op.create_table("worker_observations",
        sa.Column("kind", sa.String(40), primary_key=True),
        sa.Column("seen_at", sa.Integer(), nullable=False),
        sa.Column("model_configuration", sa.String(20), nullable=False))


def downgrade():
    op.drop_table("worker_observations")
    op.drop_index("ix_plan_clarifications_mission_id", table_name="plan_clarifications")
    op.drop_index("ix_plan_clarifications_workspace_id", table_name="plan_clarifications")
    op.drop_table("plan_clarifications")
