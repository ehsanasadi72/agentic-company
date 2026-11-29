"""Require a selected child return to belong to the exact parent Task."""
from alembic import op
import sqlalchemy as sa

revision = "task_return_scope_fk"
down_revision = "task_return_consultations"
branch_labels = None
depends_on = None


def upgrade():
    invalid = op.get_bind().execute(sa.text("""
        SELECT 1 FROM mission_task_consultations AS c
        LEFT JOIN mission_task_delegation_returns AS r
          ON c.delegation_return_id = r.collaboration_id
        WHERE c.delegation_return_id IS NOT NULL AND
          (r.collaboration_id IS NULL OR r.workspace_id <> c.workspace_id OR
           r.mission_id <> c.mission_id OR r.parent_task_id <> c.task_id)
        LIMIT 1
    """)).first()
    if invalid:
        raise RuntimeError("Task return scope audit failed; repair data before adding FK")
    with op.batch_alter_table("mission_task_delegation_returns") as batch:
        batch.create_unique_constraint("uq_task_return_parent_scope", [
            "workspace_id", "mission_id", "parent_task_id", "collaboration_id"])
    with op.batch_alter_table("mission_task_consultations") as batch:
        batch.drop_constraint("fk_task_consultation_return", type_="foreignkey")
        batch.create_foreign_key("fk_task_consultation_return_scope",
            "mission_task_delegation_returns",
            ["workspace_id", "mission_id", "task_id", "delegation_return_id"],
            ["workspace_id", "mission_id", "parent_task_id", "collaboration_id"])


def downgrade():
    if op.get_bind().execute(sa.text(
        "SELECT 1 FROM mission_task_consultations WHERE delegation_return_id IS NOT NULL LIMIT 1"
    )).first():
        raise RuntimeError("Cannot downgrade while Task consultations use child returns")
    with op.batch_alter_table("mission_task_consultations") as batch:
        batch.drop_constraint("fk_task_consultation_return_scope", type_="foreignkey")
        batch.create_foreign_key("fk_task_consultation_return",
            "mission_task_delegation_returns",
            ["delegation_return_id"], ["collaboration_id"])
    with op.batch_alter_table("mission_task_delegation_returns") as batch:
        batch.drop_constraint("uq_task_return_parent_scope", type_="unique")
