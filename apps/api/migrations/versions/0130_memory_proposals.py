"""Private exact memory proposal and owner decision records."""
from alembic import op
import sqlalchemy as sa

revision = "0130_memory_proposals"
down_revision = "0129_native_evaluations"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("memory_proposals",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("source_turn_id", sa.String(36), nullable=False),
        sa.Column("source_response_sha256", sa.String(64), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("start_offset", sa.Integer(), nullable=False),
        sa.Column("end_offset", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("proposal_sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "id", name="uq_memory_proposal_scope"),
        sa.UniqueConstraint("workspace_id", "owner", "request_id", name="uq_memory_proposal_request"),
        sa.UniqueConstraint("workspace_id", "owner", "source_turn_id", "kind", "content_sha256",
                            name="uq_memory_proposal_source"),
        sa.ForeignKeyConstraint(["workspace_id", "source_turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"]),
        sa.CheckConstraint("start_offset >= 0 AND end_offset > start_offset AND end_offset - start_offset <= 2000",
                           name="ck_memory_proposal_range"))
    op.create_index("ix_memory_proposals_workspace_id", "memory_proposals", ["workspace_id"])
    op.create_table("memory_proposal_decisions",
        sa.Column("proposal_id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("owner", sa.String(64), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("request_sha256", sa.String(64), nullable=False),
        sa.Column("proposal_sha256", sa.String(64), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("record_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["workspace_id", "proposal_id"], ["memory_proposals.workspace_id", "memory_proposals.id"]),
        sa.ForeignKeyConstraint(["workspace_id", "record_id"], ["memory_records.workspace_id", "memory_records.id"]),
        sa.UniqueConstraint("workspace_id", "owner", "request_id", name="uq_memory_proposal_decision_request"),
        sa.CheckConstraint("(decision = 'rejected' AND record_id IS NULL) OR "
                           "(decision IN ('accepted','edited') AND record_id IS NOT NULL)",
                           name="ck_memory_proposal_decision"))


def downgrade():
    for table in ("memory_proposal_decisions", "memory_proposals"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first() is not None:
            raise RuntimeError("Refusing to discard memory proposal decisions")
    op.drop_table("memory_proposal_decisions")
    op.drop_index("ix_memory_proposals_workspace_id", table_name="memory_proposals")
    op.drop_table("memory_proposals")
