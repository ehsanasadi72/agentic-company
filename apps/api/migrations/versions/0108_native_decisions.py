"""Persist immutable typed native Run decisions and input requests."""

from alembic import op
import sqlalchemy as sa

revision = "native_decisions"
down_revision = "mission_contracts_and_documents"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "native_decisions",
        sa.Column("workspace_id", sa.String(length=36), nullable=False),
        sa.Column("turn_id", sa.String(length=36), nullable=False),
        sa.Column("run_id", sa.String(length=36), nullable=False),
        sa.Column("kind", sa.String(length=24), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("decision_json", sa.Text(), nullable=False),
        sa.Column("decision_sha256", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("kind IN ('final', 'input_required')", name="ck_native_decision_kind"),
        sa.CheckConstraint("schema_version = 1", name="ck_native_decision_schema_version"),
        sa.CheckConstraint("length(decision_sha256) = 64", name="ck_native_decision_sha256"),
        sa.ForeignKeyConstraint(
            ["workspace_id", "turn_id"],
            ["conversation_turns.workspace_id", "conversation_turns.id"],
            name="fk_native_decision_turn_scope",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["workspace_id", "run_id"],
            ["model_runs.workspace_id", "model_runs.id"],
            name="fk_native_decision_run_scope",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("workspace_id", "turn_id"),
        sa.UniqueConstraint("workspace_id", "run_id", name="uq_native_decision_run_scope"),
    )
    op.create_index(
        "ix_native_decisions_workspace_kind_created",
        "native_decisions",
        ["workspace_id", "kind", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_native_decisions_workspace_kind_created", table_name="native_decisions")
    op.drop_table("native_decisions")
