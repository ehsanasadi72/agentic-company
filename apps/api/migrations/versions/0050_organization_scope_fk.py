"""Bind Teams, memberships, Agent relations and Mission owners to their Workspace."""
from alembic import op
import sqlalchemy as sa

revision = 'organization_scope_fk'
down_revision = 'task_parent_scope_fk'
branch_labels = None
depends_on = None

FOREIGN_KEYS = (
    ('organization_teams', 'fk_team_workspace', 'workspaces', ['workspace_id'], ['id']),
    ('organization_memberships', 'fk_membership_team_scope', 'organization_teams',
     ['workspace_id', 'team_id'], ['workspace_id', 'id']),
    ('organization_memberships', 'fk_membership_agent_scope', 'organization_agents',
     ['workspace_id', 'agent_id'], ['workspace_id', 'id']),
    ('organization_relations', 'fk_org_relation_source_scope', 'organization_agents',
     ['workspace_id', 'source_id'], ['workspace_id', 'id']),
    ('organization_relations', 'fk_org_relation_target_scope', 'organization_agents',
     ['workspace_id', 'target_id'], ['workspace_id', 'id']),
    ('mission_owners', 'fk_mission_owner_mission_scope', 'missions',
     ['workspace_id', 'mission_id'], ['workspace_id', 'id']),
    ('mission_owners', 'fk_mission_owner_agent_scope', 'organization_agents',
     ['workspace_id', 'agent_id'], ['workspace_id', 'id']),
)


def upgrade():
    connection = op.get_bind()
    # Inspect all legacy links before creating the parent unique or any FK.
    for table, _, parent, local, _ in FOREIGN_KEYS:
        key = local[-1]
        predicate = 'parent.id IS NULL'
        if parent != 'workspaces':
            predicate += ' OR child.workspace_id <> parent.workspace_id'
        query = f'SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent ON child.{key} = parent.id WHERE {predicate} LIMIT 1'
        if connection.execute(sa.text(query)).first():
            raise RuntimeError('Organization scope audit failed; repair data before adding constraints')
    with op.batch_alter_table('organization_teams') as batch:
        batch.create_unique_constraint('uq_team_scope_id', ['workspace_id', 'id'])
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
    # Keep the preceding revision's data-bearing chain guard before any DDL.
    for table in sa.inspect(connection).get_table_names():
        if table != 'alembic_version' and connection.execute(
                sa.text(f'SELECT 1 FROM {quote(table)} LIMIT 1')).first():
            raise RuntimeError('Cannot downgrade Organization scope while application data exists')
    for table, name, _, _, _ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_='foreignkey')
    with op.batch_alter_table('organization_teams') as batch:
        batch.drop_constraint('uq_team_scope_id', type_='unique')
