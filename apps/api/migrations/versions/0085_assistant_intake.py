"""Identify Assistant threads and persist reviewed action receipts."""
from alembic import op
import sqlalchemy as sa

revision = "assistant_intake"
down_revision = "workspace_assistant"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("conversations", sa.Column("assistant_mode", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.create_table(
        "assistant_action_receipts",
        sa.Column("workspace_id", sa.String(36), primary_key=True),
        sa.Column("turn_id", sa.String(36), primary_key=True),
        sa.Column("index", sa.Integer(), primary_key=True),
        sa.Column("proposal_hash", sa.String(64), nullable=False),
        sa.Column("target_id", sa.String(36), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"],
                                name="fk_assistant_action_turn"),
    )


def downgrade():
    connection = op.get_bind()
    if (connection.scalar(sa.text("SELECT 1 FROM conversations WHERE assistant_mode LIMIT 1"))
            or connection.scalar(sa.text("SELECT 1 FROM assistant_action_receipts LIMIT 1"))):
        raise RuntimeError("Assistant requests exist. Restore a matching backup before downgrading.")
    op.drop_table("assistant_action_receipts")
    with op.batch_alter_table("conversations") as batch:
        batch.drop_column("assistant_mode")
