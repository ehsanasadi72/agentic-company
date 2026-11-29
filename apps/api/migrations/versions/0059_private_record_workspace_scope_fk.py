"""Bind conversation, knowledge, artifact and memory roots to their Workspace."""

from alembic import op
import sqlalchemy as sa

revision = "private_record_workspace_scope"
down_revision = "registry_workspace_scope_fk"
branch_labels = None
depends_on = None

WORKSPACE_FOREIGN_KEYS = {
    "conversations": "fk_conversation_workspace",
    "knowledge_sources": "fk_knowledge_source_workspace",
    "managed_artifacts": "fk_managed_artifact_workspace",
    "memory_records": "fk_memory_record_workspace",
}
AGENT_FOREIGN_KEY = "fk_conversation_agent_scope"


def upgrade():
    connection = op.get_bind()
    for table in WORKSPACE_FOREIGN_KEYS:
        if connection.exec_driver_sql(
            f"SELECT 1 FROM {table} AS child LEFT JOIN workspaces AS ws ON child.workspace_id=ws.id "
            "WHERE ws.id IS NULL LIMIT 1"
        ).first():
            raise RuntimeError("Private record workspace scope audit failed; repair data before adding FKs")
    if connection.exec_driver_sql(
        "SELECT 1 FROM conversations AS child LEFT JOIN organization_agents AS agent "
        "ON agent.id=child.agent_id AND agent.workspace_id=child.workspace_id "
        "WHERE child.agent_id IS NOT NULL AND agent.id IS NULL LIMIT 1"
    ).first():
        raise RuntimeError("Private record workspace scope audit failed; repair data before adding FKs")

    postgres = connection.dialect.name == "postgresql"
    options = {"postgresql_not_valid": True} if postgres else {}
    for table, name in WORKSPACE_FOREIGN_KEYS.items():
        with op.batch_alter_table(table) as batch:
            batch.create_foreign_key(name, "workspaces", ["workspace_id"], ["id"], **options)
            if table == "conversations":
                batch.create_foreign_key(AGENT_FOREIGN_KEY, "organization_agents", ["workspace_id", "agent_id"],
                                         ["workspace_id", "id"], **options)
        if postgres:
            connection.exec_driver_sql(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"')
    if postgres:
        connection.exec_driver_sql(f'ALTER TABLE conversations VALIDATE CONSTRAINT "{AGENT_FOREIGN_KEY}"')


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != "alembic_version" and connection.exec_driver_sql(
                f"SELECT 1 FROM {quote(table)} LIMIT 1").first():
            raise RuntimeError("Cannot downgrade private record scope while application data exists")
    for table, name in reversed(WORKSPACE_FOREIGN_KEYS.items()):
        with op.batch_alter_table(table) as batch:
            if table == "conversations":
                batch.drop_constraint(AGENT_FOREIGN_KEY, type_="foreignkey")
            batch.drop_constraint(name, type_="foreignkey")
