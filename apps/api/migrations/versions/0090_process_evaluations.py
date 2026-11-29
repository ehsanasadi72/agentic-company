"""Add opt-in bounded impact checks for future approved plans."""
from alembic import op
import sqlalchemy as sa

revision = "process_evaluations"
down_revision = "process_improvements"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("process_evaluation_schedules",
        sa.Column("improvement_id", sa.String(36), primary_key=True),
        sa.Column("mission_id", sa.String(36), nullable=False),
        sa.Column("plan_sha256", sa.String(64), nullable=False),
        sa.Column("owner_principal_id", sa.String(64), nullable=False),
        sa.Column("interval_days", sa.Integer(), nullable=False),
        sa.Column("max_checks", sa.Integer(), nullable=False),
        sa.Column("remaining_checks", sa.Integer(), nullable=False),
        sa.Column("next_due_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["improvement_id"], ["process_improvements.id"], name="fk_process_schedule_proposal"),
        sa.ForeignKeyConstraint(["mission_id"], ["missions.id"], name="fk_process_schedule_mission"))
    op.create_index("ix_process_evaluation_schedules_next_due_at", "process_evaluation_schedules", ["next_due_at"])
    op.create_table("process_evaluations",
        sa.Column("improvement_id", sa.String(36), primary_key=True),
        sa.Column("due_at", sa.DateTime(timezone=True), primary_key=True),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("passed_tasks", sa.Integer(), nullable=False),
        sa.Column("failed_tasks", sa.Integer(), nullable=False),
        sa.Column("outcome", sa.String(32), nullable=False),
        sa.ForeignKeyConstraint(["improvement_id"], ["process_evaluation_schedules.improvement_id"],
                                name="fk_process_evaluation_schedule"))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM process_evaluation_schedules LIMIT 1")):
        raise RuntimeError("Process evaluation schedules exist. Restore a matching backup before downgrading.")
    op.drop_table("process_evaluations")
    op.drop_table("process_evaluation_schedules")
