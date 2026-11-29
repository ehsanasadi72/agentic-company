"""Record new model Run state transitions without inventing historical events."""
from alembic import op
import sqlalchemy as sa

revision = 'model_run_state_events'
down_revision = 'knowledge_file_parsers'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('model_run_state_events',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('workspace_id', sa.String(36), nullable=False),
        sa.Column('run_id', sa.String(36), nullable=False),
        sa.Column('run_version', sa.Integer(), nullable=False),
        sa.Column('state', sa.String(24), nullable=False),
        sa.Column('reason', sa.String(64), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('run_id', 'run_version', name='uq_run_state_event_version'),
        sa.CheckConstraint('run_version >= 1', name='ck_run_state_event_version'),
        sa.CheckConstraint("state IN ('queued','dispatching','completed','unknown','cancelled')",
                           name='ck_run_state_event_state'),
        sa.ForeignKeyConstraint(['workspace_id', 'run_id'],
                                ['model_runs.workspace_id', 'model_runs.id'],
                                name='fk_run_state_event_scope'))
    op.create_index('ix_run_state_events_scope_cursor', 'model_run_state_events',
                    ['workspace_id', 'run_id', 'id'])


def downgrade():
    if op.get_bind().execute(sa.text('SELECT 1 FROM model_run_state_events LIMIT 1')).first():
        raise RuntimeError('Cannot downgrade while model Run events exist')
    op.drop_index('ix_run_state_events_scope_cursor', table_name='model_run_state_events')
    op.drop_table('model_run_state_events')
