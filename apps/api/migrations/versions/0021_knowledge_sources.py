"""Create native versioned text knowledge sources."""
from alembic import op
import sqlalchemy as sa

revision = "knowledge_sources"
down_revision = "model_usage_finalization"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("knowledge_sources",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("owner_principal_id", sa.String(64), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("format", sa.String(16), nullable=False),
        sa.Column("visibility", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("current_revision", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "owner_principal_id", "request_key", name="uq_knowledge_source_request"))
    op.create_index("ix_knowledge_sources_workspace_id", "knowledge_sources", ["workspace_id"])
    op.create_table("knowledge_revisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("source_id", sa.String(36), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], name="fk_knowledge_revision_source"),
        sa.UniqueConstraint("source_id", "revision", name="uq_knowledge_revision_number"),
        sa.UniqueConstraint("source_id", "request_key", name="uq_knowledge_revision_request"))
    op.create_index("ix_knowledge_revisions_workspace_id", "knowledge_revisions", ["workspace_id"])
    op.create_index("ix_knowledge_revisions_source_id", "knowledge_revisions", ["source_id"])


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM knowledge_sources LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while knowledge sources exist")
    op.drop_index("ix_knowledge_revisions_source_id", table_name="knowledge_revisions")
    op.drop_index("ix_knowledge_revisions_workspace_id", table_name="knowledge_revisions")
    op.drop_table("knowledge_revisions")
    op.drop_index("ix_knowledge_sources_workspace_id", table_name="knowledge_sources")
    op.drop_table("knowledge_sources")
