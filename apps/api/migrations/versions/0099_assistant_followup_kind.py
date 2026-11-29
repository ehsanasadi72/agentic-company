"""Persist the user's exact kind of Assistant follow-up work."""
from alembic import op
import sqlalchemy as sa

revision = "assistant_followup_kind"
down_revision = "task_attention_reads"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("assistant_repair_intents", sa.Column("work_kind", sa.String(16), server_default="repair", nullable=False))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM assistant_repair_intents WHERE work_kind <> 'repair' LIMIT 1")):
        raise RuntimeError("Assistant task consent exists. Restore a matching backup before downgrading.")
    op.drop_column("assistant_repair_intents", "work_kind")
