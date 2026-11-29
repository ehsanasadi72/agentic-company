"""Bounded managed text artifacts and knowledge revision provenance."""
from alembic import op
import sqlalchemy as sa

revision = "managed_text_artifacts"
down_revision = "memory_records"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "managed_artifacts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("owner_principal_id", sa.String(64), nullable=False),
        sa.Column("request_key", sa.String(36), nullable=False),
        sa.Column("filename", sa.String(120), nullable=False),
        sa.Column("media_type", sa.String(64), nullable=False),
        sa.Column("visibility", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("content", sa.LargeBinary(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("workspace_id", "owner_principal_id", "request_key", name="uq_artifact_request"),
        sa.UniqueConstraint("workspace_id", "id", name="uq_artifact_scope_id"),
    )
    op.create_index("ix_managed_artifacts_workspace_id", "managed_artifacts", ["workspace_id"])
    with op.batch_alter_table("knowledge_revisions") as batch:
        batch.add_column(sa.Column("artifact_id", sa.String(36), nullable=True))
        batch.create_foreign_key("fk_knowledge_revision_artifact_scope", "managed_artifacts",
                                 ["workspace_id", "artifact_id"], ["workspace_id", "id"])


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM managed_artifacts LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while managed artifacts exist")
    with op.batch_alter_table("knowledge_revisions") as batch:
        batch.drop_constraint("fk_knowledge_revision_artifact_scope", type_="foreignkey")
        batch.drop_column("artifact_id")
    op.drop_index("ix_managed_artifacts_workspace_id", table_name="managed_artifacts")
    op.drop_table("managed_artifacts")
