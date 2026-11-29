"""Keep private, digest-pinned artifact references with conversation messages."""

from alembic import op
import sqlalchemy as sa

revision = "message_attachments"
down_revision = "knowledge_import_jobs"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("conversation_messages", sa.Column("attachments_json", sa.Text(), nullable=True))


def downgrade():
    if op.get_bind().exec_driver_sql(
        "SELECT 1 FROM conversation_messages WHERE attachments_json IS NOT NULL LIMIT 1"
    ).first():
        raise RuntimeError("Cannot downgrade while conversation attachment references exist")
    with op.batch_alter_table("conversation_messages") as batch:
        batch.drop_column("attachments_json")
