"""Persist authenticated manual Task progress reports."""
from alembic import op
import sqlalchemy as sa

revision = 'manual_task_progress'
down_revision = 'manual_task_planning'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('manual_task_progress_events',
        sa.Column('id',sa.String(36),primary_key=True),
        sa.Column('workspace_id',sa.String(36),nullable=False),
        sa.Column('task_id',sa.String(36),nullable=False),
        sa.Column('actor_principal_id',sa.String(64),nullable=False),
        sa.Column('request_key',sa.String(36),nullable=False),
        sa.Column('action',sa.String(24),nullable=False),
        sa.Column('note',sa.String(1000),nullable=False),
        sa.Column('from_state',sa.String(32),nullable=False),
        sa.Column('to_state',sa.String(32),nullable=False),
        sa.Column('task_version',sa.Integer(),nullable=False),
        sa.Column('created_at',sa.DateTime(timezone=True),nullable=False),
        sa.UniqueConstraint('workspace_id','request_key',name='uq_manual_progress_request'))
    op.create_index('ix_manual_task_progress_events_workspace_id','manual_task_progress_events',['workspace_id'])
    op.create_index('ix_manual_task_progress_events_task_id','manual_task_progress_events',['task_id'])


def downgrade():
    if op.get_bind().execute(sa.text('SELECT 1 FROM manual_task_progress_events LIMIT 1')).first():
        raise RuntimeError('Cannot downgrade while manual task progress history exists')
    op.drop_index('ix_manual_task_progress_events_task_id',table_name='manual_task_progress_events')
    op.drop_index('ix_manual_task_progress_events_workspace_id',table_name='manual_task_progress_events')
    op.drop_table('manual_task_progress_events')
