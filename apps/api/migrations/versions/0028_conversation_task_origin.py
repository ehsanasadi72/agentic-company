"""Preserve a scoped, content-pinned origin for Tasks created from chat replies."""
from alembic import op
import sqlalchemy as sa

revision = "conversation_task_origin"
down_revision = "model_capacity_policy"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("conversation_turns") as batch:
        batch.create_unique_constraint("uq_turn_workspace_id", ["workspace_id", "id"])
    with op.batch_alter_table("mission_tasks") as batch:
        batch.add_column(sa.Column("origin_turn_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("origin_response_sha256", sa.String(64), nullable=True))
        batch.create_check_constraint("ck_task_origin_pair",
            "(origin_turn_id IS NULL AND origin_response_sha256 IS NULL) OR "
            "(origin_turn_id IS NOT NULL AND origin_response_sha256 IS NOT NULL)")
        batch.create_foreign_key("fk_task_origin_turn_scope", "conversation_turns",
            ["workspace_id", "origin_turn_id"], ["workspace_id", "id"])


def downgrade():
    if op.get_bind().execute(sa.text(
            "SELECT 1 FROM mission_tasks WHERE origin_turn_id IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while Tasks retain conversation origins")
    with op.batch_alter_table("mission_tasks") as batch:
        batch.drop_constraint("fk_task_origin_turn_scope", type_="foreignkey")
        batch.drop_constraint("ck_task_origin_pair", type_="check")
        batch.drop_column("origin_response_sha256")
        batch.drop_column("origin_turn_id")
    with op.batch_alter_table("conversation_turns") as batch:
        batch.drop_constraint("uq_turn_workspace_id", type_="unique")
