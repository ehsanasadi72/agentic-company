"""Persist the admitted call limit and allow up to three tool steps per Run."""
from alembic import op
import sqlalchemy as sa

revision = "bounded_model_loop"
down_revision = "model_profile_confirmation"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("model_runs", sa.Column("model_call_limit", sa.Integer()))
    with op.batch_alter_table("model_run_calls") as table:
        table.drop_constraint("ck_model_run_call_sequence", type_="check")
        table.create_check_constraint("ck_model_run_call_sequence", "sequence BETWEEN 1 AND 4")


def downgrade():
    bind = op.get_bind()
    if (bind.exec_driver_sql("SELECT 1 FROM model_run_calls WHERE sequence > 2 LIMIT 1").first()
            or bind.exec_driver_sql("SELECT 1 FROM model_runs WHERE model_call_limit > 2 LIMIT 1").first()):
        raise RuntimeError("Cannot downgrade while multi-step model Runs exist")
    with op.batch_alter_table("model_run_calls") as table:
        table.drop_constraint("ck_model_run_call_sequence", type_="check")
        table.create_check_constraint("ck_model_run_call_sequence", "sequence IN (1, 2)")
    op.drop_column("model_runs", "model_call_limit")
