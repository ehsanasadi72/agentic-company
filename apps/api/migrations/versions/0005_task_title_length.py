"""Allow complete approved plan steps as task titles."""
from alembic import op
import sqlalchemy as sa

revision = "task_title_length"
down_revision = "ux_evidence"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("mission_tasks") as batch:
        batch.alter_column("title", existing_type=sa.String(160), type_=sa.String(400), existing_nullable=False)


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM mission_tasks WHERE length(title) > 160 LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade: task titles longer than 160 characters exist")
    with op.batch_alter_table("mission_tasks") as batch:
        batch.alter_column("title", existing_type=sa.String(400), type_=sa.String(160), existing_nullable=False)
