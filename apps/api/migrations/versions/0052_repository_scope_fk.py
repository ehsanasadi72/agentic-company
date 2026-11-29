"""Scope Source/Checkout/Worktree records; no Git operation is performed."""
from alembic import op
import sqlalchemy as sa

revision = 'repository_scope_fk'
down_revision = 'task_history_scope_fk'
branch_labels = None
depends_on = None

FOREIGN_KEYS = (
    ('repository_sources', 'fk_repository_workspace', 'workspaces', ['workspace_id'], ['id']),
    ('repository_checkouts', 'fk_checkout_source_scope', 'repository_sources',
     ['workspace_id', 'source_id'], ['workspace_id', 'id']),
    ('git_worktrees', 'fk_worktree_checkout_scope', 'repository_checkouts',
     ['workspace_id', 'checkout_id'], ['workspace_id', 'id']),
)
UNIQUES = (('repository_sources', 'uq_repository_scope_id'), ('repository_checkouts', 'uq_checkout_scope_id'))


def upgrade():
    connection = op.get_bind()
    for table, _, parent, local, _ in FOREIGN_KEYS:
        predicate = 'parent.id IS NULL'
        if parent != 'workspaces':
            predicate += ' OR child.workspace_id <> parent.workspace_id'
        query = f'SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent ON child.{local[-1]}=parent.id WHERE {predicate} LIMIT 1'
        if connection.execute(sa.text(query)).first():
            raise RuntimeError('Repository scope audit failed; repair data before adding constraints')
    for table, name in UNIQUES:
        with op.batch_alter_table(table) as batch:
            batch.create_unique_constraint(name, ['workspace_id', 'id'])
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
            raise RuntimeError('Cannot downgrade Repository scope while application data exists')
    for table, name, _, _, _ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_='foreignkey')
    for table, name in reversed(UNIQUES):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_='unique')
