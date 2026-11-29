"""Enforce conversation, message and Run scope for private turns."""
from alembic import op
import sqlalchemy as sa

revision = "conversation_scope_fk"
down_revision = "knowledge_scope_fk"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    invalid = connection.execute(sa.text("""
        SELECT 1 FROM conversation_messages AS m LEFT JOIN conversations AS c ON m.conversation_id=c.id
        WHERE c.id IS NULL OR m.workspace_id<>c.workspace_id LIMIT 1
    """)).first() or connection.execute(sa.text("""
        SELECT 1 FROM conversation_turns AS t
        LEFT JOIN conversations AS c ON t.conversation_id=c.id
        LEFT JOIN conversation_messages AS m ON t.message_id=m.id
        LEFT JOIN model_runs AS r ON t.run_id=r.id
        WHERE c.id IS NULL OR t.workspace_id<>c.workspace_id OR m.id IS NULL
           OR t.workspace_id<>m.workspace_id OR t.conversation_id<>m.conversation_id
           OR (t.run_id IS NOT NULL AND (r.id IS NULL OR t.workspace_id<>r.workspace_id))
        LIMIT 1
    """)).first()
    if invalid:
        raise RuntimeError("Conversation scope audit failed; repair data before adding FKs")
    with op.batch_alter_table("conversations") as batch:
        batch.create_unique_constraint("uq_conversation_scope_id", ["workspace_id", "id"])
    with op.batch_alter_table("conversation_messages") as batch:
        batch.create_unique_constraint("uq_conversation_message_scope_id", ["workspace_id", "conversation_id", "id"])
        batch.create_foreign_key("fk_conversation_message_scope", "conversations",
                                 ["workspace_id", "conversation_id"], ["workspace_id", "id"])
    with op.batch_alter_table("model_runs") as batch:
        batch.create_unique_constraint("uq_model_run_scope_id", ["workspace_id", "id"])
    with op.batch_alter_table("conversation_turns") as batch:
        batch.create_foreign_key("fk_conversation_turn_scope", "conversations",
                                 ["workspace_id", "conversation_id"], ["workspace_id", "id"])
        batch.create_foreign_key("fk_turn_message_scope", "conversation_messages",
                                 ["workspace_id", "conversation_id", "message_id"],
                                 ["workspace_id", "conversation_id", "id"])
        batch.create_foreign_key("fk_turn_run_scope", "model_runs",
                                 ["workspace_id", "run_id"], ["workspace_id", "id"])


def downgrade():
    with op.batch_alter_table("conversation_turns") as batch:
        for name in ("fk_turn_run_scope", "fk_turn_message_scope", "fk_conversation_turn_scope"):
            batch.drop_constraint(name, type_="foreignkey")
    with op.batch_alter_table("model_runs") as batch:
        batch.drop_constraint("uq_model_run_scope_id", type_="unique")
    with op.batch_alter_table("conversation_messages") as batch:
        batch.drop_constraint("fk_conversation_message_scope", type_="foreignkey")
        batch.drop_constraint("uq_conversation_message_scope_id", type_="unique")
    with op.batch_alter_table("conversations") as batch:
        batch.drop_constraint("uq_conversation_scope_id", type_="unique")
