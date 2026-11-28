"""Constrain Model registry roots and Plan clarification scope."""

from alembic import op
import sqlalchemy as sa

revision = "model_plan_scope_fk"
down_revision = "private_record_workspace_scope"
branch_labels = None
depends_on = None

FOREIGN_KEYS = (
    ("model_connections", "fk_model_connection_workspace", "workspaces",
     ("workspace_id",), ("id",)),
    ("model_budgets", "fk_model_budget_workspace", "workspaces",
     ("workspace_id",), ("id",)),
    ("plan_clarifications", "fk_plan_clarification_mission_scope", "missions",
     ("workspace_id", "mission_id"), ("workspace_id", "id")),
)


def upgrade():
    connection = op.get_bind()
    for table, _, parent, local, remote in FOREIGN_KEYS:
        join = " AND ".join(f"child.{source}=parent.{target}" for source, target in zip(local, remote, strict=True))
        if connection.exec_driver_sql(
            f"SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent ON {join} "
            "WHERE parent.id IS NULL LIMIT 1"
        ).first():
            raise RuntimeError("Model and Plan scope audit failed; repair data before adding FKs")

    postgres = connection.dialect.name == "postgresql"
    options = {"postgresql_not_valid": True} if postgres else {}
    for table, name, parent, local, remote in FOREIGN_KEYS:
        with op.batch_alter_table(table) as batch:
            batch.create_foreign_key(name, parent, list(local), list(remote), **options)
        if postgres:
            connection.exec_driver_sql(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"')


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != "alembic_version" and connection.exec_driver_sql(
                f"SELECT 1 FROM {quote(table)} LIMIT 1").first():
            raise RuntimeError("Cannot downgrade Model and Plan scope while application data exists")
    for table, name, *_ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="foreignkey")
