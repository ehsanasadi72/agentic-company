"""Track the parser version of text derived from managed artifacts."""
from alembic import op
import sqlalchemy as sa

revision = "knowledge_file_parsers"
down_revision = "mission_plan_task_dag"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("knowledge_revisions", sa.Column("parser_version", sa.String(40), nullable=True))


def downgrade():
    if op.get_bind().execute(sa.text(
            "SELECT 1 FROM knowledge_revisions WHERE parser_version IS NOT NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while parsed artifact revisions exist")
    op.drop_column("knowledge_revisions", "parser_version")
