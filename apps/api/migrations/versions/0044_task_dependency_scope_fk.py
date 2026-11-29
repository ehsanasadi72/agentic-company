"""Bind each Task prerequisite to the same Workspace and Mission."""
from alembic import op
import sqlalchemy as sa

revision = "task_dependency_scope_fk"
down_revision = "task_return_scope_fk"
branch_labels = None
depends_on = None


def upgrade():
    invalid = op.get_bind().execute(sa.text("""
        SELECT 1 FROM mission_task_dependencies AS d
        LEFT JOIN mission_tasks AS task ON d.task_id = task.id
        LEFT JOIN mission_tasks AS prerequisite ON d.prerequisite_id = prerequisite.id
        WHERE task.id IS NULL OR prerequisite.id IS NULL OR
              task.workspace_id <> d.workspace_id OR
              prerequisite.workspace_id <> d.workspace_id OR
              task.mission_id IS NULL OR prerequisite.mission_id IS NULL OR
              task.mission_id <> d.mission_id OR
              prerequisite.mission_id <> d.mission_id
        LIMIT 1
    """)).first()
    if invalid:
        raise RuntimeError("Task dependency scope audit failed; repair data before adding FKs")
    with op.batch_alter_table("mission_tasks") as batch:
        batch.create_unique_constraint("uq_task_scope_identity", ["workspace_id", "mission_id", "id"])
    with op.batch_alter_table("mission_task_dependencies") as batch:
        batch.create_foreign_key("fk_dependency_task_scope", "mission_tasks",
            ["workspace_id", "mission_id", "task_id"], ["workspace_id", "mission_id", "id"])
        batch.create_foreign_key("fk_dependency_prerequisite_scope", "mission_tasks",
            ["workspace_id", "mission_id", "prerequisite_id"], ["workspace_id", "mission_id", "id"])


def downgrade():
    # SQLite batch DDL is not transactional across a multi-revision downgrade.
    # Stop here if the next revision would reject a populated return link.
    if op.get_bind().execute(sa.text(
        "SELECT 1 FROM mission_task_consultations WHERE delegation_return_id IS NOT NULL LIMIT 1"
    )).first():
        raise RuntimeError("Cannot downgrade while Task consultations use child returns")
    if op.get_bind().execute(sa.text(
        "SELECT 1 FROM mission_task_dependencies LIMIT 1"
    )).first():
        raise RuntimeError("Cannot downgrade while Task dependencies exist")
    with op.batch_alter_table("mission_task_dependencies") as batch:
        batch.drop_constraint("fk_dependency_prerequisite_scope", type_="foreignkey")
        batch.drop_constraint("fk_dependency_task_scope", type_="foreignkey")
    with op.batch_alter_table("mission_tasks") as batch:
        batch.drop_constraint("uq_task_scope_identity", type_="unique")
