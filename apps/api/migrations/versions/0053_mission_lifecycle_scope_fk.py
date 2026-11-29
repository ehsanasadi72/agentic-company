"""Scope planning/approval/execution identities without changing authority or Plan hashes."""
from alembic import op
import sqlalchemy as sa

revision = 'mission_lifecycle_scope_fk'
down_revision = 'repository_scope_fk'
branch_labels = None
depends_on = None

FOREIGN_KEYS = (
    ('mission_planning_jobs', 'fk_planning_job_mission_scope', 'missions',
     ['workspace_id', 'mission_id'], ['workspace_id', 'id']),
    ('mission_approvals', 'fk_approval_mission_scope', 'missions',
     ['workspace_id', 'mission_id'], ['workspace_id', 'id']),
    ('mission_executions', 'fk_execution_mission_scope', 'missions',
     ['workspace_id', 'mission_id'], ['workspace_id', 'id']),
    ('mission_executions', 'fk_execution_worktree_scope', 'git_worktrees',
     ['workspace_id', 'worktree_id'], ['workspace_id', 'id']),
)


def upgrade():
    connection = op.get_bind()
    for table, _, parent, local, _ in FOREIGN_KEYS:
        query = f'SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent ON child.{local[-1]}=parent.id ' \
                'WHERE parent.id IS NULL OR child.workspace_id <> parent.workspace_id LIMIT 1'
        if connection.execute(sa.text(query)).first():
            raise RuntimeError('Mission lifecycle scope audit failed; repair data before adding constraints')
    with op.batch_alter_table('git_worktrees') as batch:
        batch.create_unique_constraint('uq_worktree_scope_id', ['workspace_id', 'id'])
    postgres = connection.dialect.name == 'postgresql'
    for table, name, parent, local, remote in FOREIGN_KEYS:
        with op.batch_alter_table(table) as batch:
            batch.create_foreign_key(name, parent, local, remote,
                                     **({'postgresql_not_valid': True} if postgres else {}))
        if postgres:
            connection.execute(sa.text(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"'))


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != 'alembic_version' and connection.execute(sa.text(f'SELECT 1 FROM {quote(table)} LIMIT 1')).first():
            raise RuntimeError('Cannot downgrade Mission lifecycle scope while application data exists')
    for table, name, _, _, _ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_='foreignkey')
    with op.batch_alter_table('git_worktrees') as batch:
        batch.drop_constraint('uq_worktree_scope_id', type_='unique')
