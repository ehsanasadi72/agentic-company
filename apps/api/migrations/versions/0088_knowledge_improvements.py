"""Store private evidence-backed Knowledge review proposals."""
from alembic import op
import sqlalchemy as sa

revision = "knowledge_improvements"
down_revision = "skill_improvements"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "knowledge_improvements",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("source_id", sa.String(36), nullable=False),
        sa.Column("owner_principal_id", sa.String(64), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("review_sha256", sa.String(64), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("base_revision", sa.Integer(), nullable=False),
        sa.Column("base_sha256", sa.String(64), nullable=False),
        sa.Column("evidence_json", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("applied_revision", sa.Integer()),
        sa.Column("reverted_revision", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("source_id", "request_key", name="uq_knowledge_improvement_request"),
        sa.ForeignKeyConstraint(["workspace_id", "source_id"], ["knowledge_sources.workspace_id", "knowledge_sources.id"],
                                name="fk_knowledge_improvement_source"),
        sa.ForeignKeyConstraint(["source_id", "base_revision"], ["knowledge_revisions.source_id", "knowledge_revisions.revision"],
                                name="fk_knowledge_improvement_base"),
    )
    op.create_index("ix_knowledge_improvement_source", "knowledge_improvements", ["source_id", "created_at", "id"])


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT 1 FROM knowledge_improvements LIMIT 1")):
        raise RuntimeError("Knowledge improvement reviews exist. Restore a matching backup before downgrading.")
    op.drop_table("knowledge_improvements")
