"""Add durable jobs for ingestion of managed artifacts."""

from alembic import op
import sqlalchemy as sa

revision = "knowledge_import_jobs"
down_revision = "memory_message_excerpts"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "knowledge_import_jobs",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("owner_principal_id", sa.String(64), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("artifact_id", sa.String(36), nullable=False),
        sa.Column("artifact_sha256", sa.String(64), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("source_id", sa.String(36)),
        sa.Column("state", sa.String(24), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("claim_token", sa.String(36)),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("error_code", sa.String(64)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "owner_principal_id", "request_key",
                            name="uq_knowledge_import_request"),
        sa.ForeignKeyConstraint(["workspace_id", "artifact_id"],
                                ["managed_artifacts.workspace_id", "managed_artifacts.id"],
                                name="fk_knowledge_import_artifact_scope"),
        sa.ForeignKeyConstraint(["workspace_id", "source_id"],
                                ["knowledge_sources.workspace_id", "knowledge_sources.id"],
                                name="fk_knowledge_import_source_scope"),
        sa.CheckConstraint("state IN ('queued','processing','completed','failed','cancelled')",
                           name="ck_knowledge_import_state"),
    )
    op.create_index("ix_knowledge_import_jobs_workspace_id", "knowledge_import_jobs", ["workspace_id"])
    op.create_index("ix_knowledge_import_jobs_state", "knowledge_import_jobs", ["state"])


def downgrade():
    if op.get_bind().exec_driver_sql("SELECT 1 FROM knowledge_import_jobs LIMIT 1").first():
        raise RuntimeError("Cannot downgrade while Knowledge import receipts exist")
    op.drop_table("knowledge_import_jobs")
