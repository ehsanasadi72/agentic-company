"""Bind Mission/Agent/Task roots and Task/Plan parents to their Workspace."""
from alembic import op
import sqlalchemy as sa

revision = "task_parent_scope_fk"
down_revision = "workspace_goals"
branch_labels = None
depends_on = None

FOREIGN_KEYS = (
    ("missions", "fk_mission_workspace", "workspaces", ["workspace_id"], ["id"]),
    ("organization_agents", "fk_agent_workspace", "workspaces", ["workspace_id"], ["id"]),
    ("mission_tasks", "fk_task_workspace", "workspaces", ["workspace_id"], ["id"]),
    ("mission_tasks", "fk_task_mission_scope", "missions", ["workspace_id", "mission_id"], ["workspace_id", "id"]),
    ("mission_tasks", "fk_task_owner_scope", "organization_agents", ["workspace_id", "owner_agent_id"], ["workspace_id", "id"]),
    ("mission_plan_revisions", "fk_plan_revision_mission_scope", "missions", ["workspace_id", "mission_id"], ["workspace_id", "id"]),
)


def upgrade():
    connection = op.get_bind()
    # Reject every known mismatch before any SQLite batch DDL can take effect.
    checks = [f"SELECT 1 FROM {table} AS child LEFT JOIN workspaces AS parent "
              "ON child.workspace_id = parent.id WHERE parent.id IS NULL LIMIT 1"
              for table in ("missions", "organization_agents", "mission_tasks")]
    checks.extend([
        """SELECT 1 FROM mission_tasks AS child LEFT JOIN missions AS parent ON child.mission_id = parent.id
           WHERE child.mission_id IS NOT NULL AND
                 (parent.id IS NULL OR child.workspace_id <> parent.workspace_id) LIMIT 1""",
        """SELECT 1 FROM mission_tasks AS child LEFT JOIN organization_agents AS parent ON child.owner_agent_id = parent.id
           WHERE child.owner_agent_id IS NOT NULL AND
                 (parent.id IS NULL OR child.workspace_id <> parent.workspace_id) LIMIT 1""",
        """SELECT 1 FROM mission_plan_revisions AS child LEFT JOIN missions AS parent ON child.mission_id = parent.id
           WHERE parent.id IS NULL OR child.workspace_id <> parent.workspace_id LIMIT 1""",
    ])
    for query in checks:
        if connection.execute(sa.text(query)).first():
            raise RuntimeError("Task parent scope audit failed; repair data before adding FKs")
    postgres = connection.dialect.name == "postgresql"
    for table, name, parent, local, remote in FOREIGN_KEYS:
        with op.batch_alter_table(table) as batch:
            if table == "mission_plan_revisions":
                batch.drop_constraint("fk_plan_revision_mission", type_="foreignkey")
            batch.create_foreign_key(name, parent, local, remote,
                                     **({"postgresql_not_valid": True} if postgres else {}))
        if postgres:
            connection.execute(sa.text(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"'))


def downgrade():
    connection = op.get_bind()
    # A multi-revision SQLite downgrade can otherwise remove protections before
    # an older migration notices populated tables. Keep all data-bearing rollback
    # explicit; the stricter schema remains compatible with the preceding API.
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != "alembic_version" and connection.execute(
                sa.text(f"SELECT 1 FROM {quote(table)} LIMIT 1")).first():
            raise RuntimeError("Cannot downgrade Task parent scope while application data exists")
    for table, name, _, _, _ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="foreignkey")
            if table == "mission_plan_revisions":
                batch.create_foreign_key("fk_plan_revision_mission", "missions", ["mission_id"], ["id"])
