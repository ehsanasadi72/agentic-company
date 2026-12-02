"""Add safe-boundary pause/cancel control for native model Runs."""

from alembic import op
import sqlalchemy as sa


revision = "model_run_pause_control"
down_revision = "native_decisions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "model_runs",
        sa.Column("stop_requested", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.add_column("model_runs", sa.Column("stop_reason", sa.String(length=24), nullable=True))
    with op.batch_alter_table("model_run_state_events") as batch:
        batch.drop_constraint("ck_run_state_event_state", type_="check")
        batch.create_check_constraint(
            "ck_run_state_event_state",
            "state IN ('queued','dispatching','completed','unknown','cancelled','paused')",
        )


def downgrade() -> None:
    if op.get_bind().exec_driver_sql(
        "SELECT 1 FROM model_runs WHERE state = 'paused' OR stop_requested OR stop_reason IS NOT NULL LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while paused Runs or stop requests exist")
    with op.batch_alter_table("model_run_state_events") as batch:
        batch.drop_constraint("ck_run_state_event_state", type_="check")
        batch.create_check_constraint(
            "ck_run_state_event_state",
            "state IN ('queued','dispatching','completed','unknown','cancelled')",
        )
    op.drop_column("model_runs", "stop_reason")
    op.drop_column("model_runs", "stop_requested")
