"""Versioned, owner-controlled memories with scoped provenance and expiry."""
from alembic import op
import sqlalchemy as sa

revision = "memory_records"
down_revision = "conversation_task_origin"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "memory_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("owner_principal_id", sa.String(64), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("visibility", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("current_revision", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "owner_principal_id", "request_key", name="uq_memory_request"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_memory_scope_id"),
    )
    op.create_index("ix_memory_records_workspace_id", "memory_records", ["workspace_id"])
    op.create_table(
        "memory_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("record_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("supersedes_revision", sa.Integer(), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("confidence_basis", sa.String(24), nullable=False),
        sa.Column("source_turn_id", sa.String(36), nullable=True),
        sa.Column("source_response_sha256", sa.String(64), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("record_id", "revision", name="uq_memory_revision_number"),
        sa.UniqueConstraint("record_id", "request_key", name="uq_memory_revision_request"),
        sa.ForeignKeyConstraint(["workspace_id", "record_id"],
            ["memory_records.workspace_id", "memory_records.id"], name="fk_memory_revision_record_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "source_turn_id"],
            ["conversation_turns.workspace_id", "conversation_turns.id"], name="fk_memory_revision_turn_scope"),
        sa.CheckConstraint("(source_turn_id IS NULL AND source_response_sha256 IS NULL) OR "
                           "(source_turn_id IS NOT NULL AND source_response_sha256 IS NOT NULL)",
                           name="ck_memory_source_pair"),
    )
    op.create_index("ix_memory_revisions_workspace_id", "memory_revisions", ["workspace_id"])
    op.create_index("ix_memory_revisions_record_id", "memory_revisions", ["record_id"])


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM memory_records LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while memory records exist")
    op.drop_index("ix_memory_revisions_record_id", table_name="memory_revisions")
    op.drop_index("ix_memory_revisions_workspace_id", table_name="memory_revisions")
    op.drop_table("memory_revisions")
    op.drop_index("ix_memory_records_workspace_id", table_name="memory_records")
    op.drop_table("memory_records")
