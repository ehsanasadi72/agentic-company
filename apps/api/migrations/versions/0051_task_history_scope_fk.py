"""Bind Task history/progress to existing scoped Tasks; preserve optional Mission claims."""
from alembic import op
import sqlalchemy as sa

revision = 'task_history_scope_fk'
down_revision = 'organization_scope_fk'
branch_labels = None
depends_on = None

FOREIGN_KEYS = (
    ('mission_task_events', 'fk_task_event_task_scope',
     ['workspace_id', 'task_id'], ['workspace_id', 'id']),
    ('mission_task_events', 'fk_task_event_mission_scope',
     ['workspace_id', 'mission_id', 'task_id'], ['workspace_id', 'mission_id', 'id']),
    ('manual_task_progress_events', 'fk_manual_progress_task_scope',
     ['workspace_id', 'task_id'], ['workspace_id', 'id']),
)


def upgrade():
    connection = op.get_bind()
    checks = [f'SELECT 1 FROM {table} AS child LEFT JOIN mission_tasks AS parent ON child.task_id = parent.id '
              'WHERE parent.id IS NULL OR child.workspace_id <> parent.workspace_id LIMIT 1'
              for table in ('mission_task_events', 'manual_task_progress_events')]
    checks.append('SELECT 1 FROM mission_task_events AS child JOIN mission_tasks AS parent ON child.task_id=parent.id '
                  'WHERE child.mission_id IS NOT NULL AND '
                  '(parent.mission_id IS NULL OR child.mission_id <> parent.mission_id) LIMIT 1')
    for query in checks:
        if connection.execute(sa.text(query)).first():
            raise RuntimeError('Task history scope audit failed; repair data before adding FKs')
    postgres = connection.dialect.name == 'postgresql'
    for table, name, local, remote in FOREIGN_KEYS:
        with op.batch_alter_table(table) as batch:
            batch.create_foreign_key(name, 'mission_tasks', local, remote,
                                     **({'postgresql_not_valid': True} if postgres else {}))
        if postgres:
            connection.execute(sa.text(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"'))


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != 'alembic_version' and connection.execute(sa.text(f'SELECT 1 FROM {quote(table)} LIMIT 1')).first():
            raise RuntimeError('Cannot downgrade Task history scope while application data exists')
    for table, name, _, _ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_='foreignkey')
