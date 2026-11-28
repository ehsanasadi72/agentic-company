"""Record cited conversation excerpts for private extractive memory."""

from alembic import op
import sqlalchemy as sa

revision = "memory_message_excerpts"
down_revision = "workspace_lifecycle"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("memory_revisions", sa.Column("message_excerpts_json", sa.Text(), nullable=True))


def downgrade():
    connection = op.get_bind()
    if connection.exec_driver_sql(
        "SELECT 1 FROM memory_revisions WHERE message_excerpts_json IS NOT NULL LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while application data exists for conversation summaries")
    with op.batch_alter_table("memory_revisions") as batch:
        batch.drop_column("message_excerpts_json")
