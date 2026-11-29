"""Persist scoped Goal links and prerequisite edges for standalone Tasks."""

from alembic import op
import sqlalchemy as sa

revision = "manual_task_relationships"
down_revision = "execution_control"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "manual_task_goals",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("task_id", sa.String(36), primary_key=True),
        sa.Column("goal_id", sa.String(36), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                                name="fk_manual_goal_task_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "goal_id"], ["workspace_goals.workspace_id", "workspace_goals.id"],
                                name="fk_manual_goal_goal_scope"),
    )
    op.create_index("ix_manual_task_goals_goal", "manual_task_goals", ["workspace_id", "goal_id", "task_id"])
    op.create_table(
        "manual_task_dependencies",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("task_id", sa.String(36), primary_key=True),
        sa.Column("prerequisite_id", sa.String(36), primary_key=True),
        sa.ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                                name="fk_manual_dependency_task_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "prerequisite_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                                name="fk_manual_dependency_prerequisite_scope"),
        sa.CheckConstraint("task_id <> prerequisite_id", name="ck_manual_dependency_distinct"),
    )


def downgrade():
    connection = op.get_bind()
    for table in ("manual_task_goals", "manual_task_dependencies"):
        if connection.exec_driver_sql(f"SELECT 1 FROM {table} LIMIT 1").first():
            raise RuntimeError("Cannot downgrade while standalone Task relationships exist")
    op.drop_table("manual_task_dependencies")
    op.drop_table("manual_task_goals")
