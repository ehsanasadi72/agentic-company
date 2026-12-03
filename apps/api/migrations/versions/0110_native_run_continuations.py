"""Persist verified native continuation lineage and tool boundaries."""

from alembic import op
import sqlalchemy as sa


revision = "native_run_continuations"
down_revision = "model_run_pause_control"
branch_labels = None
depends_on = None


def _drop_sqlite_views() -> list[str]:
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        return []
    views = bind.execute(sa.text(
        "SELECT name, sql FROM sqlite_master WHERE type = 'view' AND sql IS NOT NULL ORDER BY rowid"
    )).all()
    quote = bind.dialect.identifier_preparer.quote
    for name, _ in reversed(views):
        op.execute(f"DROP VIEW {quote(name)}")
    return [definition for _, definition in views]


def _restore_sqlite_views(views: list[str]) -> None:
    for definition in views:
        op.execute(definition)


def upgrade() -> None:
    views = _drop_sqlite_views()
    with op.batch_alter_table("model_runs") as batch:
        batch.add_column(sa.Column("resume_from_run_id", sa.String(length=36), nullable=True))
        batch.add_column(sa.Column("resume_checkpoint_sha256", sa.String(length=64), nullable=True))
        batch.create_foreign_key(
            "fk_model_run_resume_scope",
            "model_runs",
            ["workspace_id", "resume_from_run_id"],
            ["workspace_id", "id"],
            ondelete="RESTRICT",
        )
        batch.create_check_constraint(
            "ck_model_run_resume_pair",
            "(resume_from_run_id IS NULL) = (resume_checkpoint_sha256 IS NULL)",
        )
    with op.batch_alter_table("model_run_calls") as batch:
        batch.add_column(sa.Column("tool_call_id", sa.String(length=80), nullable=True))
        batch.add_column(sa.Column("tool_key", sa.String(length=80), nullable=True))
        batch.add_column(sa.Column("tool_proposal_sha256", sa.String(length=64), nullable=True))
        batch.add_column(sa.Column("tool_invocation_id", sa.String(length=36), nullable=True))
        batch.create_check_constraint(
            "ck_model_call_tool_proposal_pair",
            "(tool_call_id IS NULL AND tool_key IS NULL AND tool_proposal_sha256 IS NULL AND tool_invocation_id IS NULL) OR "
            "(tool_call_id IS NOT NULL AND tool_key IS NOT NULL AND tool_proposal_sha256 IS NOT NULL)",
        )
    _restore_sqlite_views(views)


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
    views = _drop_sqlite_views()
    with op.batch_alter_table("model_run_calls") as batch:
        batch.drop_constraint("ck_model_call_tool_proposal_pair", type_="check")
        batch.drop_column("tool_invocation_id")
        batch.drop_column("tool_proposal_sha256")
        batch.drop_column("tool_key")
        batch.drop_column("tool_call_id")
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("ck_model_run_resume_pair", type_="check")
        batch.drop_constraint("fk_model_run_resume_scope", type_="foreignkey")
        batch.drop_column("resume_checkpoint_sha256")
        batch.drop_column("resume_from_run_id")
    _restore_sqlite_views(views)
