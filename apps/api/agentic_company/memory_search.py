"""Bounded, permission-filtered exact search of current unexpired memory."""
import hashlib
from datetime import datetime, timezone

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from agentic_company.db import MemoryRecordRow, MemoryRevisionRow
from agentic_company.knowledge_chunk_v1 import normalize_with_offsets
from agentic_company.knowledge_search import find_exact_phrase
from agentic_company.memory_summary import memory_revision_text

MAX_VISIBLE_MEMORIES = 1000
MAX_QUERY_CHARS = 120
MAX_HITS = 20


class MemorySearchError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def search_visible_memory(session: Session, workspace_id: str, actor: str,
                          query: str, *, limit: int = MAX_HITS) -> list[dict]:
    if (type(query) is not str or not 1 <= len(query) <= MAX_QUERY_CHARS or
            not query.strip() or "\x00" in query or
            type(limit) is not int or not 1 <= limit <= MAX_HITS):
        raise MemorySearchError("MEMORY_QUERY_INVALID")
    try:
        query.encode("utf-8")
        normalized_query, _ = normalize_with_offsets(query.strip())
    except UnicodeError:
        raise MemorySearchError("MEMORY_QUERY_INVALID") from None
    if not normalized_query.strip():
        raise MemorySearchError("MEMORY_QUERY_INVALID")
    now = datetime.now(timezone.utc)
    rows = session.execute(select(MemoryRecordRow, MemoryRevisionRow)
        .join(MemoryRevisionRow,
              (MemoryRevisionRow.workspace_id == MemoryRecordRow.workspace_id) &
              (MemoryRevisionRow.record_id == MemoryRecordRow.id) &
              (MemoryRevisionRow.revision == MemoryRecordRow.current_revision))
        .where(MemoryRecordRow.workspace_id == workspace_id,
               MemoryRecordRow.status == "active",
               or_(MemoryRecordRow.owner_principal_id == actor,
                   MemoryRecordRow.visibility == "workspace"),
               or_(MemoryRevisionRow.expires_at.is_(None), MemoryRevisionRow.expires_at > now))
        .order_by(MemoryRecordRow.id).limit(MAX_VISIBLE_MEMORIES + 1)).all()
    if len(rows) > MAX_VISIBLE_MEMORIES:
        raise MemorySearchError("MEMORY_INDEX_REQUIRED")
    hits: list[dict] = []
    for record, revision in rows:
        content = memory_revision_text(session, record, revision, actor)
        if content is None:
            continue
        try:
            encoded = content.encode("utf-8")
        except (AttributeError, UnicodeError):
            raise MemorySearchError("MEMORY_CORPUS_INVALID") from None
        if hashlib.sha256(encoded).hexdigest() != revision.content_sha256:
            raise MemorySearchError("MEMORY_CORPUS_INVALID")
        normalized, offsets = normalize_with_offsets(content)
        match = find_exact_phrase(normalized, normalized_query)
        if match < 0:
            continue
        start = offsets[match]
        end = offsets[match + len(normalized_query) - 1] + 1
        hits.append({"record_id": record.id, "kind": record.kind,
            "revision": revision.revision, "content_sha256": revision.content_sha256,
            "confidence_basis": revision.confidence_basis,
            "visibility": record.visibility, "start": start, "end": end,
            "quote": content[start:end],
            "snippet": content[max(0, start - 80):min(len(content), end + 80)]})
        if len(hits) >= limit:
            break
    return hits
