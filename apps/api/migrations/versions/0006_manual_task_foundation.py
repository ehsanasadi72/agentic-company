"""Allow manually created tasks in the existing task registry."""
from alembic import op
import sqlalchemy as sa

revision = "manual_task_foundation"
down_revision = "task_title_length"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("mission_tasks") as batch:
        batch.alter_column("mission_id", existing_type=sa.String(36), nullable=True)
        batch.alter_column("plan_sha256", existing_type=sa.String(64), nullable=True)
        batch.add_column(sa.Column("request_key", sa.String(64), nullable=True))
        batch.create_unique_constraint("uq_workspace_task_request", ["workspace_id", "request_key"])
    with op.batch_alter_table("mission_task_events") as batch:
        batch.alter_column("mission_id", existing_type=sa.String(36), nullable=True)


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM mission_tasks WHERE mission_id IS NULL OR plan_sha256 IS NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while standalone tasks exist")
    if connection.execute(sa.text("SELECT 1 FROM mission_task_events WHERE mission_id IS NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while standalone task events exist")
    with op.batch_alter_table("mission_task_events") as batch:
        batch.alter_column("mission_id", existing_type=sa.String(36), nullable=False)
    with op.batch_alter_table("mission_tasks") as batch:
        batch.drop_constraint("uq_workspace_task_request", type_="unique")
        batch.drop_column("request_key")
        batch.alter_column("plan_sha256", existing_type=sa.String(64), nullable=False)
        batch.alter_column("mission_id", existing_type=sa.String(36), nullable=False)
