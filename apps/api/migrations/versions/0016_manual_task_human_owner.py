"""Allow a standalone task to have a human owner."""
from alembic import op
import sqlalchemy as sa

revision = 'manual_task_human_owner'
down_revision = 'conversation_turns'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('mission_tasks', sa.Column('owner_principal_id', sa.String(64), nullable=True))


def downgrade():
    if op.get_bind().execute(sa.text('SELECT 1 FROM mission_tasks WHERE owner_principal_id IS NOT NULL LIMIT 1')).first():
        raise RuntimeError('Cannot downgrade while human task owners exist')
    op.drop_column('mission_tasks', 'owner_principal_id')
