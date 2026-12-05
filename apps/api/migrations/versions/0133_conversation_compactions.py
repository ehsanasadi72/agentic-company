"""Exact per-turn opt-in conversation compaction."""
from alembic import op
import sqlalchemy as sa

revision = "0133_conversation_compactions"
down_revision = "0132_skill_eval_suites"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("conversation_compactions",
        sa.Column("target_message_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("conversation_id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("first_recent_message_id", sa.String(36), nullable=False),
        sa.Column("source_sha256", sa.String(64), nullable=False),
        sa.Column("selection_json", sa.Text(), nullable=False),
        sa.Column("selection_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "conversation_id", "target_message_id"],
            ["conversation_messages.workspace_id", "conversation_messages.conversation_id", "conversation_messages.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "conversation_id", "first_recent_message_id"],
            ["conversation_messages.workspace_id", "conversation_messages.conversation_id", "conversation_messages.id"]))
    op.create_index("ix_conversation_compactions_workspace_id", "conversation_compactions", ["workspace_id"])


def downgrade():
    if op.get_bind().execute(sa.text("SELECT 1 FROM conversation_compactions LIMIT 1")).first() is not None:
        raise RuntimeError("Refusing to discard admitted conversation compaction identities")
    op.drop_index("ix_conversation_compactions_workspace_id", table_name="conversation_compactions")
    op.drop_table("conversation_compactions")
