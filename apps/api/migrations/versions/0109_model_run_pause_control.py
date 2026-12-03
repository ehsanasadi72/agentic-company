"""Add safe-boundary pause/cancel control for native model Runs."""

from alembic import op
import sqlalchemy as sa


revision = "model_run_pause_control"
down_revision = "native_decisions"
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
    op.add_column(
        "model_runs",
        sa.Column("stop_requested", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("model_runs", sa.Column("stop_reason", sa.String(length=24), nullable=True))
    views = _drop_sqlite_views()
    with op.batch_alter_table("model_run_state_events") as batch:
        batch.drop_constraint("ck_run_state_event_state", type_="check")
        batch.create_check_constraint(
            "ck_run_state_event_state",
            "state IN ('queued','dispatching','completed','unknown','cancelled','paused')",
        )

    _restore_sqlite_views(views)


def downgrade() -> None:
    if op.get_bind().exec_driver_sql(
        "SELECT 1 FROM model_runs WHERE state = 'paused' OR stop_requested OR stop_reason IS NOT NULL LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while paused Runs or stop requests exist")
    views = _drop_sqlite_views()
    with op.batch_alter_table("model_run_state_events") as batch:
        batch.drop_constraint("ck_run_state_event_state", type_="check")
        batch.create_check_constraint(
            "ck_run_state_event_state",
            "state IN ('queued','dispatching','completed','unknown','cancelled')",
        )
    op.drop_column("model_runs", "stop_reason")
    op.drop_column("model_runs", "stop_requested")
    _restore_sqlite_views(views)
