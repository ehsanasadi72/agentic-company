"""Persist private conversations and user messages."""
from alembic import op
import sqlalchemy as sa

revision = "private_conversations"
down_revision = "manual_task_request_digest"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("conversations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("owner_principal_id", sa.String(64), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("agent_id", sa.String(36), nullable=True),
        sa.Column("next_sequence", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "owner_principal_id", "request_key", name="uq_conversation_request"))
    op.create_index("ix_conversations_workspace_id", "conversations", ["workspace_id"])
    op.create_table("conversation_messages",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("author_principal_id", sa.String(64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conversation_id", "request_key", name="uq_conversation_message_request"),
        sa.UniqueConstraint("conversation_id", "sequence", name="uq_conversation_message_sequence"))
    op.create_index("ix_conversation_messages_workspace_id", "conversation_messages", ["workspace_id"])
    op.create_index("ix_conversation_messages_conversation_id", "conversation_messages", ["conversation_id"])


def downgrade():
    connection = op.get_bind()
    if (connection.execute(sa.text("SELECT 1 FROM conversations LIMIT 1")).first() or
            connection.execute(sa.text("SELECT 1 FROM conversation_messages LIMIT 1")).first()):
        raise RuntimeError("Cannot downgrade while conversations or messages exist")
    op.drop_index("ix_conversation_messages_conversation_id", table_name="conversation_messages")
    op.drop_index("ix_conversation_messages_workspace_id", table_name="conversation_messages")
    op.drop_table("conversation_messages")
    op.drop_index("ix_conversations_workspace_id", table_name="conversations")
    op.drop_table("conversations")
