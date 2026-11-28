"""Backfill versioned text chunks and a PostgreSQL trigram retrieval index."""
import hashlib
from uuid import uuid4

from alembic import op
import sqlalchemy as sa

from agentic_company.knowledge_chunk_v1 import PARSER_VERSION, text_chunks

revision = "knowledge_chunks_v1"
down_revision = "managed_text_artifacts"
branch_labels = None
depends_on = None


CURRENT_TEXT = sa.text("""
SELECT s.id, s.workspace_id, s.current_revision, r.content, r.content_sha256
FROM knowledge_sources AS s
LEFT JOIN knowledge_revisions AS r ON r.source_id=s.id AND r.workspace_id=s.workspace_id
  AND r.revision=s.current_revision
WHERE s.status='active'
ORDER BY s.id
""")


def upgrade():
    connection = op.get_bind()
    for row in connection.execute(CURRENT_TEXT).mappings():
        if (row["content"] is None or
                hashlib.sha256(row["content"].encode("utf-8")).hexdigest() != row["content_sha256"]):
            raise RuntimeError("Cannot index knowledge with a missing or corrupt current revision")
    op.add_column("knowledge_sources", sa.Column("indexed_revision", sa.Integer(), nullable=True))
    op.create_table("knowledge_chunks",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("source_id", sa.String(36), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("start_char", sa.Integer(), nullable=False),
        sa.Column("end_char", sa.Integer(), nullable=False),
        sa.Column("normalized_content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(64), nullable=False),
        sa.Column("parser_version", sa.String(24), nullable=False),
        sa.UniqueConstraint("source_id", "revision", "ordinal", name="uq_knowledge_chunk_order"),
        sa.ForeignKeyConstraint(["workspace_id", "source_id"],
            ["knowledge_sources.workspace_id", "knowledge_sources.id"],
            name="fk_knowledge_chunk_source_scope"),
        sa.ForeignKeyConstraint(["source_id", "revision"],
            ["knowledge_revisions.source_id", "knowledge_revisions.revision"],
            name="fk_knowledge_chunk_revision"))
    op.create_index("ix_knowledge_chunks_workspace_id", "knowledge_chunks", ["workspace_id"])
    op.create_index("ix_knowledge_chunks_source_id", "knowledge_chunks", ["source_id"])
    insert = sa.text("""INSERT INTO knowledge_chunks
        (id, workspace_id, source_id, revision, ordinal, start_char, end_char,
         normalized_content, content_sha256, parser_version)
        VALUES (:id, :workspace_id, :source_id, :revision, :ordinal, :start_char,
                :end_char, :normalized_content, :content_sha256, :parser_version)""")
    for row in connection.execute(CURRENT_TEXT).mappings():
        values = [{"id": str(uuid4()), "workspace_id": row["workspace_id"],
            "source_id": row["id"], "revision": row["current_revision"],
            "ordinal": ordinal, "start_char": start, "end_char": end,
            "normalized_content": normalized, "content_sha256": row["content_sha256"],
            "parser_version": PARSER_VERSION}
            for ordinal, start, end, normalized in text_chunks(row["content"])]
        connection.execute(insert, values)
    connection.execute(sa.text("UPDATE knowledge_sources SET indexed_revision=current_revision WHERE status='active'"))
    if connection.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
        op.create_index("ix_knowledge_chunks_normalized_trgm", "knowledge_chunks",
            ["normalized_content"], postgresql_using="gin",
            postgresql_ops={"normalized_content": "gin_trgm_ops"})


def downgrade():
    if op.get_bind().dialect.name == "postgresql":
        op.drop_index("ix_knowledge_chunks_normalized_trgm", table_name="knowledge_chunks")
    op.drop_index("ix_knowledge_chunks_source_id", table_name="knowledge_chunks")
    op.drop_index("ix_knowledge_chunks_workspace_id", table_name="knowledge_chunks")
    op.drop_table("knowledge_chunks")
    with op.batch_alter_table("knowledge_sources") as batch:
        batch.drop_column("indexed_revision")
