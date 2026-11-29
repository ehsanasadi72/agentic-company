"""Version human control of a queued edit across cancel and requeue cycles."""

from alembic import op
import sqlalchemy as sa

revision = "execution_control"
down_revision = "message_attachments"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("mission_executions", sa.Column("control_version", sa.Integer(), nullable=False, server_default="1"))


def downgrade():
    if op.get_bind().exec_driver_sql(
        "SELECT 1 FROM mission_executions WHERE control_version <> 1 LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while execution control generations exist")
    with op.batch_alter_table("mission_executions") as batch:
        batch.drop_column("control_version")
