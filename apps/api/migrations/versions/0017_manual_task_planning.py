"""Add optional priority and date-only due date to standalone Tasks."""
from alembic import op
import sqlalchemy as sa

revision = 'manual_task_planning'
down_revision = 'manual_task_human_owner'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('mission_tasks', sa.Column('priority', sa.String(12), nullable=True))
    op.add_column('mission_tasks', sa.Column('due_on', sa.Date(), nullable=True))


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM mission_tasks WHERE due_on IS NOT NULL OR (priority IS NOT NULL AND priority != 'normal') LIMIT 1")).first():
        raise RuntimeError('Cannot downgrade while task planning fields exist')
    op.drop_column('mission_tasks','due_on')
    op.drop_column('mission_tasks','priority')
