"""Persist administrator-reviewed source policy on existing Agent profiles."""
from alembic import op
import sqlalchemy as sa

revision = "agent_knowledge_policy"
down_revision = "mission_task_work_reports"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("organization_agents", sa.Column("knowledge_policy_json", sa.Text(), nullable=True))
    op.add_column("organization_agents", sa.Column("knowledge_policy_revision", sa.Integer(),
                                                 server_default="0", nullable=False))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM organization_agents WHERE knowledge_policy_json IS NOT NULL LIMIT 1")):
        raise RuntimeError("Agent knowledge policies exist. Restore a matching backup before downgrading.")
    op.drop_column("organization_agents", "knowledge_policy_revision")
    op.drop_column("organization_agents", "knowledge_policy_json")
