"""Retain the original request identity after a manual task is edited."""
import hashlib
import json
from alembic import op
import sqlalchemy as sa

revision = "manual_task_request_digest"
down_revision = "manual_task_foundation"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("mission_tasks", sa.Column("request_sha256", sa.String(64), nullable=True))
    connection = op.get_bind()
    rows = connection.execute(sa.text("SELECT id, title, expected_result, owner_agent_id FROM mission_tasks WHERE request_key IS NOT NULL")).all()
    for row in rows:
        payload = json.dumps([row.title, row.expected_result, row.owner_agent_id], ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
        connection.execute(sa.text("UPDATE mission_tasks SET request_sha256=:digest WHERE id=:id"), {"digest": digest, "id": row.id})


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM mission_tasks WHERE request_key IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot safely downgrade manual task request identity")
    with op.batch_alter_table("mission_tasks") as batch:
        batch.drop_column("request_sha256")
