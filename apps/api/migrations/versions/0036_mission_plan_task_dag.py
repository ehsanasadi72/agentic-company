"""Persist reviewed plan Task capability requirements with existing Tasks."""
from alembic import op
import sqlalchemy as sa

revision = "mission_plan_task_dag"
down_revision = "mission_plan_revisions"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("mission_tasks", sa.Column("required_capabilities_json", sa.Text(),
                                             nullable=False, server_default="[]"))


def downgrade():
    if op.get_bind().execute(sa.text(
            "SELECT 1 FROM mission_tasks WHERE required_capabilities_json <> '[]' LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while Task capability requirements exist")
    op.drop_column("mission_tasks", "required_capabilities_json")
