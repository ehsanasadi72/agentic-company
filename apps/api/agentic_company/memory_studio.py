"""Live access-filtered Memory Studio graph and exact revision timeline.

Relationships are observable equality/provenance/search associations, not
inferred truth or semantic contradiction. Nothing is indexed or auto-accepted.
"""
from __future__ import annotations

import difflib
import hashlib
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, Query, Request, Response
from sqlalchemy import or_, select

from agentic_company.conversations import principal
from agentic_company.db import MemoryRecordRow, MemoryRevisionRow, WorkspaceRow
from agentic_company.knowledge_citations import CitationClaim, verify_citation
from agentic_company.knowledge_search import KnowledgeSearchError, search_visible_knowledge
from agentic_company.memory_search import MemorySearchError, search_visible_memory
from agentic_company.memory_summary import memory_revision_text, visible_summary_source

BASE = "/api/workspaces/{workspace_id}/memory-studio"
MAX_NODES = 60
MAX_EDGES = 120
MAX_TIMELINE = 20


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def _readable(session, record, revision, actor):
    if (record.status != "active" or record.owner_principal_id != actor and record.visibility != "workspace"
            or revision.workspace_id != record.workspace_id or revision.record_id != record.id):
        return None
    if revision.expires_at and _utc(revision.expires_at) <= datetime.now(timezone.utc):
        return None
    value = memory_revision_text(session, record, revision, actor)
    try:
        if (not isinstance(value, str) or not value or len(value) > 2000
                or hashlib.sha256(value.encode("utf-8")).hexdigest() != revision.content_sha256):
            return None
    except UnicodeError:
        return None
    return value


def _record(session, wid, rid, actor):
    record = session.get(MemoryRecordRow, rid, populate_existing=True)
    if (not record or record.workspace_id != wid or record.status != "active"
            or record.owner_principal_id != actor and record.visibility != "workspace"):
        raise HTTPException(404, "Memory unavailable")
    return record


def _revision(session, record, number):
    row = session.scalar(select(MemoryRevisionRow).where(
        MemoryRevisionRow.workspace_id == record.workspace_id, MemoryRevisionRow.record_id == record.id,
        MemoryRevisionRow.revision == number))
    if row is None:
        raise HTTPException(404, "Revision unavailable")
    return row


def _workspace(session, wid):
    row = session.get(WorkspaceRow, wid, populate_existing=True)
    if row is None or row.archived_at is not None:
        raise HTTPException(404, "Workspace unavailable")


def _graph(session, wid, actor, query):
    stmt = select(MemoryRecordRow, MemoryRevisionRow).join(MemoryRevisionRow,
        (MemoryRevisionRow.workspace_id == MemoryRecordRow.workspace_id) &
        (MemoryRevisionRow.record_id == MemoryRecordRow.id) &
        (MemoryRevisionRow.revision == MemoryRecordRow.current_revision)).where(
            MemoryRecordRow.workspace_id == wid, MemoryRecordRow.status == "active",
            or_(MemoryRecordRow.owner_principal_id == actor, MemoryRecordRow.visibility == "workspace"))
    memory_ids, knowledge = None, []
    if query is not None:
        try:
            memory_ids = {item["record_id"] for item in search_visible_memory(session, wid, actor, query)}
            knowledge = search_visible_knowledge(session, wid, actor, query, limit=10)
        except (MemorySearchError, KnowledgeSearchError):
            raise HTTPException(409, "Current bounded relationship search unavailable") from None
        stmt = stmt.where(MemoryRecordRow.id.in_(memory_ids))
    rows = session.execute(stmt.order_by(MemoryRecordRow.id).limit(MAX_NODES + 1)).all()
    truncated = len(rows) > MAX_NODES
    nodes, edges, metadata = [], [], []
    for record, revision in rows[:MAX_NODES]:
        text = _readable(session, record, revision, actor)
        if text is None:
            continue
        key = "memory:" + record.id
        nodes.append({"id": key, "kind": "memory", "object_id": record.id, "revision": revision.revision,
                      "content_sha256": revision.content_sha256, "memory_kind": record.kind,
                      "confidence_basis": revision.confidence_basis, "visibility": record.visibility,
                      "expires_at": revision.expires_at, "snippet": text[:180]})
        sources = set()
        # Never disclose or group by another person's private conversation IDs.
        if record.owner_principal_id == actor:
            if revision.source_turn_id:
                sources.add(("turn", revision.source_turn_id, revision.source_response_sha256))
            pinned = visible_summary_source(session, record, revision, actor)
            if pinned is not None:
                sources.update(("message", str(item.message_id), item.message_sha256) for item in pinned.excerpts)
        metadata.append((key, record.kind, revision.content_sha256, sources))
    for hit in knowledge:
        if len(nodes) >= MAX_NODES:
            truncated = True
            break
        try:
            claim = CitationClaim.model_validate(hit.claim())
            verified = verify_citation(session, wid, actor, claim)
        except (HTTPException, ValueError):
            continue
        key = "knowledge:" + verified["source_id"]
        if any(node["id"] == key for node in nodes):
            continue
        nodes.append({"id": key, "kind": "knowledge", "object_id": verified["source_id"],
                      "revision": verified["revision"], "content_sha256": verified["content_sha256"],
                      "title": verified["source_title"], "snippet": verified["quote"][:180]})
    def add(left, right, basis):
        nonlocal truncated
        if len(edges) >= MAX_EDGES:
            truncated = True
        else:
            edges.append({"source": left, "target": right, "basis": basis})
    for i, (left, left_kind, left_sha, left_sources) in enumerate(metadata):
        for right, right_kind, right_sha, right_sources in metadata[i+1:]:
            if left_sha == right_sha:
                add(left, right, "exact_equal_content")
            elif left_sources & right_sources:
                add(left, right, "same_private_source_review_difference" if left_kind == right_kind else "same_private_source")
        if query is not None:
            for node in nodes:
                if node["kind"] == "knowledge":
                    add(left, node["id"], "same_search_query")
    return {"nodes": nodes, "edges": edges, "truncated": truncated,
            "basis": "current_visible_exact_revisions_and_search", "semantic_contradiction_inferred": False,
            "execution_authority": False}


def register_memory_studio_routes(app, factory):
    @app.get(BASE + "/graph")
    def graph(workspace_id: str, request: Request, response: Response,
              q: str | None = Query(default=None, min_length=1, max_length=120)):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            _workspace(session, workspace_id)
            return _graph(session, workspace_id, principal(request), q)

    @app.get(BASE + "/{record_id}/timeline")
    def timeline(workspace_id: str, record_id: UUID, request: Request, response: Response,
                 before: int | None = Query(default=None, ge=1)):
        response.headers["Cache-Control"] = "no-store"
        actor = principal(request)
        with factory() as session:
            _workspace(session, workspace_id)
            record = _record(session, workspace_id, str(record_id), actor)
            query = select(MemoryRevisionRow).where(MemoryRevisionRow.workspace_id == workspace_id,
                                                    MemoryRevisionRow.record_id == record.id)
            if before is not None:
                query = query.where(MemoryRevisionRow.revision < before)
            rows = session.scalars(query.order_by(MemoryRevisionRow.revision.desc()).limit(MAX_TIMELINE+1)).all()
            items = [{"revision": row.revision, "supersedes_revision": row.supersedes_revision,
                      "content_sha256": row.content_sha256, "confidence_basis": row.confidence_basis,
                      "available": _readable(session, record, row, actor) is not None,
                      "expires_at": row.expires_at, "created_at": row.created_at} for row in rows[:MAX_TIMELINE]]
            return {"record_id": record.id, "current_revision": record.current_revision, "items": items,
                    "next_before": rows[MAX_TIMELINE-1].revision if len(rows)>MAX_TIMELINE else None}

    @app.get(BASE + "/{record_id}/diff")
    def diff(workspace_id: str, record_id: UUID, request: Request, response: Response,
             from_revision: int = Query(ge=1), to_revision: int = Query(ge=1)):
        response.headers["Cache-Control"] = "no-store"
        actor = principal(request)
        with factory() as session:
            _workspace(session, workspace_id)
            record = _record(session, workspace_id, str(record_id), actor)
            before, after = _revision(session, record, from_revision), _revision(session, record, to_revision)
            old, new = _readable(session, record, before, actor), _readable(session, record, after, actor)
            if old is None or new is None:
                raise HTTPException(409, "A compared revision is expired or unavailable")
            text = "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                fromfile="revision-"+str(from_revision), tofile="revision-"+str(to_revision)))
            if len(text.encode("utf-8")) > 24000:
                raise HTTPException(413, "Diff exceeds display bound")
            return {"record_id": record.id, "from_revision": from_revision, "to_revision": to_revision,
                    "from_sha256": before.content_sha256, "to_sha256": after.content_sha256, "diff": text}
