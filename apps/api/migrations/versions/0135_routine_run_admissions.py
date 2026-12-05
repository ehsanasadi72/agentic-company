"""Immutable one-occurrence native Run admission."""
from alembic import op
import sqlalchemy as sa

revision = "0135_routine_run_admissions"
down_revision = "0134_improvement_changes"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("routine_run_admissions",
        sa.Column("occurrence_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("routine_id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("run_id", sa.String(36), nullable=False),
        sa.Column("turn_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("reserved_amount", sa.BigInteger(), nullable=False),
        sa.Column("currency", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "run_id", name="uq_routine_admission_run"),
        sa.UniqueConstraint("workspace_id", "turn_id", name="uq_routine_admission_turn"),
        sa.ForeignKeyConstraint(["occurrence_id"], ["routine_occurrences.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "routine_id"], ["routines.workspace_id", "routines.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"]),
        sa.CheckConstraint("reserved_amount > 0", name="ck_routine_admission_amount"),
        sa.CheckConstraint("currency IN ('USD','codex_credit')", name="ck_routine_admission_currency"))
    op.create_index("ix_routine_run_admissions_workspace_id", "routine_run_admissions", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM routine_run_admissions LIMIT 1")).first() is not None:
        raise RuntimeError("Refusing to discard native routine admission provenance")
    op.drop_index("ix_routine_run_admissions_workspace_id", table_name="routine_run_admissions")
    op.drop_table("routine_run_admissions")
