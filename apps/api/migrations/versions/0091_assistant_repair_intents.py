"""Persist consent for one automatic repair plan per Assistant turn."""
from alembic import op
import sqlalchemy as sa

revision = "assistant_repair_intents"
down_revision = "process_evaluations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "assistant_repair_intents",
        sa.Column("turn_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.CheckConstraint("state IN ('waiting','saved','skipped','blocked')", name="ck_assistant_repair_state"),
        sa.ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"],
                                name="fk_assistant_repair_turn"),
    )
    op.create_index("ix_assistant_repair_intents_state", "assistant_repair_intents", ["state"])


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM assistant_repair_intents LIMIT 1")):
        raise RuntimeError("Assistant repair approvals exist. Restore a matching backup before downgrading.")
    op.drop_table("assistant_repair_intents")
