"""Persist user-requested private conversation response turns."""
from alembic import op
import sqlalchemy as sa

revision = "conversation_turns"
down_revision = "model_prices"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("conversation_turns",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("message_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("blocked_reason", sa.String(80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("conversation_id", "request_key", name="uq_turn_request"),
        sa.UniqueConstraint("conversation_id", "message_id", name="uq_turn_message"))
    op.create_index("ix_conversation_turns_workspace_id", "conversation_turns", ["workspace_id"])
    op.create_index("ix_conversation_turns_conversation_id", "conversation_turns", ["conversation_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM conversation_turns LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while conversation turns exist")
    op.drop_index("ix_conversation_turns_conversation_id", table_name="conversation_turns")
    op.drop_index("ix_conversation_turns_workspace_id", table_name="conversation_turns")
    op.drop_table("conversation_turns")
