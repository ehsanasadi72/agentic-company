"""Transactional derived index for current knowledge text revisions."""
from sqlalchemy import delete

from agentic_company.db import KnowledgeChunkRow, KnowledgeRevisionRow, KnowledgeSourceRow
from agentic_company.knowledge_chunk_v1 import PARSER_VERSION, text_chunks


def replace_current_chunks(session, source: KnowledgeSourceRow, revision: KnowledgeRevisionRow) -> None:
    session.execute(delete(KnowledgeChunkRow).where(KnowledgeChunkRow.source_id == source.id))
    for ordinal, start, end, normalized in text_chunks(revision.content):
        session.add(KnowledgeChunkRow(workspace_id=source.workspace_id,
            source_id=source.id, revision=revision.revision, ordinal=ordinal,
            start_char=start, end_char=end, normalized_content=normalized,
            content_sha256=revision.content_sha256, parser_version=PARSER_VERSION))
    source.indexed_revision = revision.revision


def remove_current_chunks(session, source: KnowledgeSourceRow) -> None:
    session.execute(delete(KnowledgeChunkRow).where(KnowledgeChunkRow.source_id == source.id))
