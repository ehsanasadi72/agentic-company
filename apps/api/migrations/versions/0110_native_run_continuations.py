"""Persist verified native continuation lineage and tool boundaries."""

from alembic import op
import sqlalchemy as sa


revision = "native_run_continuations"
down_revision = "model_run_pause_control"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("model_runs", sa.Column("resume_from_run_id", sa.String(length=36), nullable=True))
    op.add_column("model_runs", sa.Column("resume_checkpoint_sha256", sa.String(length=64), nullable=True))
    op.create_foreign_key(
        "fk_model_run_resume_scope",
        "model_runs",
        "model_runs",
        ["workspace_id", "resume_from_run_id"],
        ["workspace_id", "id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_model_run_resume_pair",
        "model_runs",
        "(resume_from_run_id IS NULL) = (resume_checkpoint_sha256 IS NULL)",
    )
    op.add_column("model_run_calls", sa.Column("tool_call_id", sa.String(length=80), nullable=True))
    op.add_column("model_run_calls", sa.Column("tool_key", sa.String(length=80), nullable=True))
    op.add_column("model_run_calls", sa.Column("tool_proposal_sha256", sa.String(length=64), nullable=True))
    op.add_column("model_run_calls", sa.Column("tool_invocation_id", sa.String(length=36), nullable=True))
    op.create_check_constraint(
        "ck_model_call_tool_proposal_pair",
        "model_run_calls",
        "(tool_call_id IS NULL AND tool_key IS NULL AND tool_proposal_sha256 IS NULL AND tool_invocation_id IS NULL) OR "
        "(tool_call_id IS NOT NULL AND tool_key IS NOT NULL AND tool_proposal_sha256 IS NOT NULL)",
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.exec_driver_sql(
        "SELECT 1 FROM model_runs WHERE resume_from_run_id IS NOT NULL OR resume_checkpoint_sha256 IS NOT NULL LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while native Run continuations exist")
    if bind.exec_driver_sql(
        "SELECT 1 FROM model_run_calls WHERE tool_call_id IS NOT NULL OR tool_invocation_id IS NOT NULL LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while native tool-call checkpoints exist")
    op.drop_constraint("ck_model_call_tool_proposal_pair", "model_run_calls", type_="check")
    op.drop_column("model_run_calls", "tool_invocation_id")
    op.drop_column("model_run_calls", "tool_proposal_sha256")
    op.drop_column("model_run_calls", "tool_key")
    op.drop_column("model_run_calls", "tool_call_id")
    op.drop_constraint("ck_model_run_resume_pair", "model_runs", type_="check")
    op.drop_constraint("fk_model_run_resume_scope", "model_runs", type_="foreignkey")
    op.drop_column("model_runs", "resume_checkpoint_sha256")
    op.drop_column("model_runs", "resume_from_run_id")
