"""Scope collaboration references and bind return receipts to the exact Task pair."""
from alembic import op
import sqlalchemy as sa

revision = "collaboration_scope_fk"
down_revision = "patch_qa_scope_fk"
branch_labels = None
depends_on = None

REQUEST = "collaboration_requests"
AGENT = "organization_agents"
TASK = "mission_tasks"
INTERACTION = "mission_task_interactions"

UNIQUES = (
    (REQUEST, "uq_collaboration_workspace_id", ["workspace_id", "id"]),
    (REQUEST, "uq_collaboration_mission_id", ["workspace_id", "mission_id", "id"]),
    (INTERACTION, "uq_task_interaction_return_scope",
     ["workspace_id", "mission_id", "task_id", "child_task_id", "collaboration_id"]),
)

FOREIGN_KEYS = (
    (REQUEST, "fk_collaboration_mission_scope", "missions", ["workspace_id", "mission_id"], ["workspace_id", "id"]),
    (REQUEST, "fk_collaboration_sender_scope", AGENT, ["workspace_id", "from_agent_id"], ["workspace_id", "id"]),
    (REQUEST, "fk_collaboration_recipient_scope", AGENT, ["workspace_id", "to_agent_id"], ["workspace_id", "id"]),
    (REQUEST, "fk_collaboration_parent_scope", REQUEST, ["workspace_id", "parent_id"], ["workspace_id", "id"]),
    ("collaboration_runs", "fk_collaboration_run_request_scope", REQUEST,
     ["workspace_id", "collaboration_id"], ["workspace_id", "id"]),
    ("mission_task_consultations", "fk_task_consultation_request_scope", REQUEST,
     ["workspace_id", "mission_id", "collaboration_id"], ["workspace_id", "mission_id", "id"]),
    ("mission_task_consultations", "fk_task_consultation_task_scope", TASK,
     ["workspace_id", "mission_id", "task_id"], ["workspace_id", "mission_id", "id"]),
    (INTERACTION, "fk_task_interaction_request_scope", REQUEST,
     ["workspace_id", "mission_id", "collaboration_id"], ["workspace_id", "mission_id", "id"]),
    ("mission_task_delegation_returns", "fk_task_return_interaction_scope", INTERACTION,
     ["workspace_id", "mission_id", "parent_task_id", "child_task_id", "collaboration_id"],
     ["workspace_id", "mission_id", "task_id", "child_task_id", "collaboration_id"]),
)


def upgrade():
    connection = op.get_bind()
    for table, _, parent, local, remote in FOREIGN_KEYS:
        child_key, parent_key = local[-1], remote[-1]
        mismatches = " OR ".join(
            f"parent.{target} IS NULL OR child.{column} <> parent.{target}"
            for column, target in zip(local[:-1], remote[:-1])
        )
        query = (f"SELECT 1 FROM {table} AS child LEFT JOIN {parent} AS parent "
                 f"ON child.{child_key} = parent.{parent_key} WHERE child.{child_key} IS NOT NULL "
                 f"AND (parent.{parent_key} IS NULL OR {mismatches}) LIMIT 1")
        if connection.execute(sa.text(query)).first():
            raise RuntimeError("Collaboration scope audit failed; repair data before adding constraints")
    postgresql = connection.dialect.name == "postgresql"
    for table in dict.fromkeys(link[0] for link in FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            for target, name, columns in UNIQUES:
                if table == target:
                    batch.create_unique_constraint(name, columns)
            for target, name, parent, local, remote in FOREIGN_KEYS:
                if table == target:
                    batch.create_foreign_key(name, parent, local, remote,
                                             **({"postgresql_not_valid": True} if postgresql else {}))
    if postgresql:
        for table, name, *_ in FOREIGN_KEYS:
            connection.execute(sa.text(f'ALTER TABLE "{table}" VALIDATE CONSTRAINT "{name}"'))


def downgrade():
    connection = op.get_bind()
    quote = connection.dialect.identifier_preparer.quote
    for table in sa.inspect(connection).get_table_names():
        if table != "alembic_version" and connection.execute(
                sa.text(f"SELECT 1 FROM {quote(table)} LIMIT 1")).first():
            raise RuntimeError("Cannot downgrade Collaboration scope while application data exists")
    for table, name, *_ in reversed(FOREIGN_KEYS):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="foreignkey")
    for table, name, _ in reversed(UNIQUES):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(name, type_="unique")
