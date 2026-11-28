"""Bind custom template and skill history references to their Workspace."""

from alembic import op
import sqlalchemy as sa

revision = "registry_workspace_scope_fk"
down_revision = "qa_receipt_scope_fk"
branch_labels = None
depends_on = None

SCOPE_FOREIGN_KEYS = (
    ("organization_templates", "fk_org_template_workspace", "workspaces",
     ["workspace_id"], ["id"]),
    ("skill_activation_events", "fk_skill_event_workspace", "workspaces",
     ["workspace_id"], ["id"]),
    ("skill_activation_events", "fk_skill_event_previous_revision_scope", "skill_revisions",
     ["workspace_id", "slug", "previous_revision_id"], ["workspace_id", "slug", "id"]),
    ("skill_activation_events", "fk_skill_event_new_revision_scope", "skill_revisions",
     ["workspace_id", "slug", "new_revision_id"], ["workspace_id", "slug", "id"]),
)


def upgrade():
    connection = op.get_bind()
    for table, _, parent, local, remote in SCOPE_FOREIGN_KEYS:
        claim, target = local[-1], remote[-1]
        match = " AND ".join(f"child.{source} = parent.{dest}" for source, dest in zip(local, remote))
        query = (f"SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent ON {match} "
                 f"WHERE child.{claim} IS NOT NULL AND parent.{target} IS NULL LIMIT 1")
        if connection.exec_driver_sql(query).first():
            raise RuntimeError("Registry workspace scope audit failed; repair data before adding FKs")

    postgres = connection.dialect.name == "postgresql"
    for table in ("organization_templates", "skill_activation_events"):
        with op.batch_alter_table(table) as batch:
            for child, name, parent, local, remote in SCOPE_FOREIGN_KEYS:
                if table == child:
                    batch.create_foreign_key(name, parent, local, remote,
                                             **({"postgresql_not_valid": True} if postgres else {}))
    if postgres:
        for table, name, *_ in SCOPE_FOREIGN_KEYS:
            connection.exec_driver_sql(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"')


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != "alembic_version" and connection.exec_driver_sql(
                f"SELECT 1 FROM {quote(table)} LIMIT 1").first():
            raise RuntimeError("Cannot downgrade Registry workspace scope while application data exists")
    for table in ("skill_activation_events", "organization_templates"):
        with op.batch_alter_table(table) as batch:
            for child, name, *_ in SCOPE_FOREIGN_KEYS:
                if table == child:
                    batch.drop_constraint(name, type_="foreignkey")
