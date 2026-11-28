"""Prevent a knowledge revision from pointing across Workspace boundaries."""
from alembic import op
import sqlalchemy as sa

revision = "knowledge_scope_fk"
down_revision = "chat_run_context"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    invalid = connection.execute(sa.text("""
        SELECT 1 FROM knowledge_revisions AS revision
        LEFT JOIN knowledge_sources AS source ON revision.source_id = source.id
        WHERE source.id IS NULL OR revision.workspace_id <> source.workspace_id
        LIMIT 1
    """)).first()
    if invalid:
        raise RuntimeError("Knowledge source scope audit failed; repair data before adding FK")
    with op.batch_alter_table("knowledge_sources") as batch:
        batch.create_unique_constraint("uq_knowledge_source_scope_id", ["workspace_id", "id"])
    with op.batch_alter_table("knowledge_revisions") as batch:
        batch.create_foreign_key("fk_knowledge_revision_source_scope", "knowledge_sources",
                                 ["workspace_id", "source_id"], ["workspace_id", "id"])


def downgrade():
    with op.batch_alter_table("knowledge_revisions") as batch:
        batch.drop_constraint("fk_knowledge_revision_source_scope", type_="foreignkey")
    with op.batch_alter_table("knowledge_sources") as batch:
        batch.drop_constraint("uq_knowledge_source_scope_id", type_="unique")
