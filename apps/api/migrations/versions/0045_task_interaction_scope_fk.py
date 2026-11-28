"""Bind interaction and return Task IDs to their Workspace and Mission."""
from alembic import op
import sqlalchemy as sa

revision = "task_interaction_scope_fk"
down_revision = "task_dependency_scope_fk"
branch_labels = None
depends_on = None


def upgrade():
    checks = (
        """SELECT 1 FROM mission_task_interactions AS i
           LEFT JOIN mission_tasks AS parent ON i.task_id = parent.id
           LEFT JOIN mission_tasks AS child ON i.child_task_id = child.id
           WHERE parent.id IS NULL OR parent.workspace_id <> i.workspace_id OR
                 parent.mission_id IS NULL OR parent.mission_id <> i.mission_id OR
                 (i.child_task_id IS NOT NULL AND
                  (child.id IS NULL OR child.workspace_id <> i.workspace_id OR
                   child.mission_id IS NULL OR child.mission_id <> i.mission_id))
           LIMIT 1""",
        """SELECT 1 FROM mission_task_delegation_returns AS r
           LEFT JOIN mission_tasks AS parent ON r.parent_task_id = parent.id
           LEFT JOIN mission_tasks AS child ON r.child_task_id = child.id
           WHERE parent.id IS NULL OR child.id IS NULL OR
                 parent.workspace_id <> r.workspace_id OR
                 child.workspace_id <> r.workspace_id OR
                 parent.mission_id IS NULL OR child.mission_id IS NULL OR
                 parent.mission_id <> r.mission_id OR child.mission_id <> r.mission_id
           LIMIT 1""",
    )
    for query in checks:
        if op.get_bind().execute(sa.text(query)).first():
            raise RuntimeError("Task interaction scope audit failed; repair data before adding FKs")
    with op.batch_alter_table("mission_task_interactions") as batch:
        batch.create_foreign_key("fk_task_interaction_parent_scope", "mission_tasks",
            ["workspace_id", "mission_id", "task_id"], ["workspace_id", "mission_id", "id"])
        batch.create_foreign_key("fk_task_interaction_child_scope", "mission_tasks",
            ["workspace_id", "mission_id", "child_task_id"], ["workspace_id", "mission_id", "id"])
    with op.batch_alter_table("mission_task_delegation_returns") as batch:
        batch.create_foreign_key("fk_task_return_parent_task_scope", "mission_tasks",
            ["workspace_id", "mission_id", "parent_task_id"], ["workspace_id", "mission_id", "id"])
        batch.create_foreign_key("fk_task_return_child_task_scope", "mission_tasks",
            ["workspace_id", "mission_id", "child_task_id"], ["workspace_id", "mission_id", "id"])


def downgrade():
    # SQLite batch DDL is not transactional across revisions. Refuse before
    # any DDL if this or a known next downgrade would reject populated links.
    for query, reason in (
        ("SELECT 1 FROM mission_task_interactions LIMIT 1", "Task interactions exist"),
        ("SELECT 1 FROM mission_task_delegation_returns LIMIT 1", "Task returns exist"),
        ("SELECT 1 FROM mission_task_dependencies LIMIT 1", "Task dependencies exist"),
        ("SELECT 1 FROM mission_task_consultations WHERE delegation_return_id IS NOT NULL LIMIT 1",
         "Task consultations use child returns"),
    ):
        if op.get_bind().execute(sa.text(query)).first():
            raise RuntimeError("Cannot downgrade while " + reason)
    with op.batch_alter_table("mission_task_delegation_returns") as batch:
        batch.drop_constraint("fk_task_return_child_task_scope", type_="foreignkey")
        batch.drop_constraint("fk_task_return_parent_task_scope", type_="foreignkey")
    with op.batch_alter_table("mission_task_interactions") as batch:
        batch.drop_constraint("fk_task_interaction_child_scope", type_="foreignkey")
        batch.drop_constraint("fk_task_interaction_parent_scope", type_="foreignkey")
