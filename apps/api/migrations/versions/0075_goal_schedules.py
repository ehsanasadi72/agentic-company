"""Create durable Goal schedules and scoped check-in receipts."""
from alembic import op
import sqlalchemy as sa


revision = "goal_schedules"
down_revision = "external_operations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "goal_schedules",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("goal_id", sa.String(36), primary_key=True),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("next_due_at", sa.DateTime(timezone=True)),
        sa.Column("every_days", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "goal_id"], ["workspace_goals.workspace_id", "workspace_goals.id"],
                                name="fk_goal_schedule_goal_scope"),
        sa.CheckConstraint("every_days BETWEEN 1 AND 90", name="ck_goal_schedule_cadence"),
        sa.CheckConstraint("version > 0", name="ck_goal_schedule_version"),
    )
    op.create_index("ix_goal_schedule_due", "goal_schedules", ["enabled", "next_due_at", "goal_id"])
    op.create_table(
        "goal_check_ins",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("goal_id", sa.String(36), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("schedule_version", sa.Integer(), nullable=False),
        sa.Column("task_id", sa.String(36), nullable=False),
        sa.Column("observation_id", sa.String(36)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "goal_id", "scheduled_for", name="uq_goal_check_in_slot"),
        sa.UniqueConstraint("workspace_id", "task_id", name="uq_goal_check_in_task"),
        sa.UniqueConstraint("workspace_id", "goal_id", "observation_id", name="uq_goal_check_in_observation"),
        sa.ForeignKeyConstraint(["workspace_id", "goal_id"], ["goal_schedules.workspace_id", "goal_schedules.goal_id"],
                                name="fk_goal_check_in_schedule_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                                name="fk_goal_check_in_task_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "goal_id", "observation_id"],
                                ["goal_observations.workspace_id", "goal_observations.goal_id", "goal_observations.id"],
                                name="fk_goal_check_in_observation_scope"),
        sa.CheckConstraint("schedule_version > 0", name="ck_goal_check_in_revision"),
    )
    op.create_index("ix_goal_check_in_history", "goal_check_ins", ["workspace_id", "goal_id", "id"])


def downgrade():
    if op.get_bind().exec_driver_sql("SELECT 1 FROM goal_schedules LIMIT 1").first():
        raise RuntimeError("Cannot downgrade while Goal schedules or check-ins exist")
    op.drop_table("goal_check_ins")
    op.drop_table("goal_schedules")
