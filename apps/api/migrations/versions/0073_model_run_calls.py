"""Record provider send fences and exact Task review feedback."""
from alembic import op
import sqlalchemy as sa


revision = "model_run_calls"
down_revision = "project_execution_scope"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("model_runs", sa.Column("dispatch_protocol", sa.Integer()))
    op.add_column("mission_task_consultations", sa.Column("review_version", sa.Integer()))
    op.add_column("mission_task_events", sa.Column("review_feedback", sa.Text()))
    op.create_table(
        "model_run_calls",
        sa.Column("run_id", sa.String(36), primary_key=True),
        sa.Column("sequence", sa.Integer(), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"],
                                name="fk_model_run_call_scope"),
        sa.CheckConstraint("sequence IN (1, 2)", name="ck_model_run_call_sequence"),
        sa.CheckConstraint(
            "(state = 'started' AND finished_at IS NULL AND input_tokens IS NULL AND output_tokens IS NULL) OR "
            "(state = 'not_sent' AND finished_at IS NOT NULL AND input_tokens IS NULL AND output_tokens IS NULL) OR "
            "(state = 'recorded' AND finished_at IS NOT NULL AND input_tokens IS NOT NULL "
            "AND output_tokens IS NOT NULL AND input_tokens >= 0 AND output_tokens >= 0)",
            name="ck_model_run_call_receipt"),
    )


def downgrade():
    bind = op.get_bind()
    for query in ("SELECT 1 FROM model_run_calls LIMIT 1",
                  "SELECT 1 FROM model_runs WHERE dispatch_protocol IS NOT NULL LIMIT 1",
                  "SELECT 1 FROM mission_task_consultations WHERE review_version IS NOT NULL LIMIT 1",
                  "SELECT 1 FROM mission_task_events WHERE review_feedback IS NOT NULL LIMIT 1"):
        if bind.execute(sa.text(query)).first():
            raise RuntimeError("Cannot downgrade while Run call or Task feedback evidence exists")
    op.drop_table("model_run_calls")
    for table, column in (("model_runs", "dispatch_protocol"), ("mission_task_consultations", "review_version"),
                          ("mission_task_events", "review_feedback")):
        with op.batch_alter_table(table) as batch:
            batch.drop_column(column)
