"""Export current authorized text and rebuild only its derived search index."""
import hashlib
import json
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import KnowledgeChunkRow, KnowledgeRevisionRow, KnowledgeSourceRow
from agentic_company.knowledge_chunk_v1 import PARSER_VERSION
from agentic_company.knowledge_index import replace_current_chunks


class ReindexRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_version: int = Field(ge=1)
    expected_revision: int = Field(ge=1)


def current_source(session, workspace_id: str, source_id: str, actor: str,
                   version: int, number: int, *, rebuild: bool = False):
    query = select(KnowledgeSourceRow).where(KnowledgeSourceRow.id == source_id,
                                           KnowledgeSourceRow.workspace_id == workspace_id)
    source = session.scalar(query.with_for_update() if rebuild else query)
    if (not source or source.status != "active" or
            (source.owner_principal_id != actor and (rebuild or source.visibility != "workspace"))):
        raise HTTPException(404, "Knowledge source not found")
    if source.version != version or source.current_revision != number:
        raise HTTPException(409, "Knowledge source changed; open the current revision")
    revision = session.scalar(select(KnowledgeRevisionRow).where(
        KnowledgeRevisionRow.source_id == source.id,
        KnowledgeRevisionRow.workspace_id == workspace_id,
        KnowledgeRevisionRow.revision == source.current_revision))
    try:
        if (not revision or not isinstance(revision.content, str) or
                not 1 <= len(revision.content) <= 60000 or
                hashlib.sha256(valid_text(revision.content).encode("utf-8")).hexdigest() != revision.content_sha256):
            raise ValueError()
    except (ValueError, UnicodeError):
        raise HTTPException(503, "Knowledge revision integrity unavailable") from None
    return source, revision


def register_knowledge_lifecycle_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/knowledge/sources/{source_id}"

    @app.get(base + "/export")
    def export_source(workspace_id: str, source_id: UUID, request: Request,
                      expected_version: int = Query(ge=1), expected_revision: int = Query(ge=1)):
        with factory() as session:
            source, revision = current_source(session, workspace_id, str(source_id), principal(request),
                                              expected_version, expected_revision)
            body = {"schema": "agentic-company-knowledge-source-v1",
                    "source": {"id": source.id, "workspace_id": source.workspace_id,
                               "title": source.title, "format": source.format, "visibility": source.visibility,
                               "version": source.version, "current_revision": source.current_revision},
                    "revision": {"number": revision.revision, "content_sha256": revision.content_sha256,
                                 "parser_version": revision.parser_version, "content": revision.content}}
            return Response(json.dumps(body, ensure_ascii=False, sort_keys=True), media_type="application/json",
                            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
                                     "Content-Disposition": f'attachment; filename="knowledge-{source.id}-r{revision.revision}.json"'})

    @app.post(base + "/reindex")
    def reindex_source(workspace_id: str, source_id: UUID, request: Request, payload: ReindexRequest):
        try:
            with factory.begin() as session:
                from agentic_company.config_repository import write_actor
                actor = write_actor(session, request, workspace_id, "edit")
                source, revision = current_source(session, workspace_id, str(source_id), actor,
                    payload.expected_version, payload.expected_revision, rebuild=True)
                replace_current_chunks(session, source, revision)
                session.flush()
                count = session.scalar(select(func.count()).select_from(KnowledgeChunkRow).where(
                    KnowledgeChunkRow.workspace_id == workspace_id, KnowledgeChunkRow.source_id == source.id,
                    KnowledgeChunkRow.revision == revision.revision))
                return {"source_id": source.id, "source_version": source.version,
                        "indexed_revision": source.indexed_revision, "content_sha256": revision.content_sha256,
                        "parser_version": PARSER_VERSION, "chunk_count": count}
        except IntegrityError:
            raise HTTPException(409, "Knowledge index changed; refresh before rebuilding") from None
        except SQLAlchemyError:
            raise HTTPException(503, "Knowledge index unavailable; refresh saved state before rebuilding") from None
