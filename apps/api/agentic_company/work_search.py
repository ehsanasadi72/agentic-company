"""Bounded federated search with scope-first candidates and live exact references."""
from __future__ import annotations

import hashlib
import json
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request, Response
from pydantic import ValidationError
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import (
    ConversationRow, ManagedArtifactRow, MissionTaskRow, ProjectMissionLinkRow, ProjectTaskLinkRow, WorkspaceRow,
)
from agentic_company.knowledge_citations import CitationClaim, verify_citation
from agentic_company.knowledge_search import KnowledgeSearchError, search_visible_knowledge_candidates
from agentic_company.managed_artifacts import verified_content, visible_artifact
from agentic_company.mission_delivery_models import MissionDocumentOutputRow
from agentic_company.mission_documents import _document_access
from agentic_company.project_scope import ProjectScopeError, require_project_member
from agentic_company.project_scope_models import ProjectConversationRow, ProjectExecutorRow
from agentic_company.security_models import WorkspaceMemberRow

CANDIDATE_LIMIT = 100
RESULT_LIMIT = 20


def _link_allowed(link, link_key, model, model_key, wid, actor):
    """Exclude any linked Project lacking live execution membership before LIMIT."""
    member = select(ProjectExecutorRow.project_id).where(
        ProjectExecutorRow.workspace_id == wid, ProjectExecutorRow.project_id == link.project_id,
        ProjectExecutorRow.principal_id == actor, ProjectExecutorRow.enabled.is_(True)
    ).correlate(link).exists()
    if actor != "local-operator":
        member = and_(member, select(WorkspaceMemberRow.principal_id).where(
            WorkspaceMemberRow.workspace_id == wid, WorkspaceMemberRow.principal_id == actor,
            WorkspaceMemberRow.role.in_(("editor", "reviewer", "admin"))
        ).correlate(None).exists())
    return ~select(link.project_id).where(link.workspace_id == wid, link_key == model_key, ~member
                                         ).correlate(model).exists()


def _task_visible(session, workspace_id, actor, task_id, mission_id):
    projects = set(session.scalars(select(ProjectTaskLinkRow.project_id).where(
        ProjectTaskLinkRow.workspace_id == workspace_id, ProjectTaskLinkRow.task_id == task_id)))
    if mission_id:
        projects.update(session.scalars(select(ProjectMissionLinkRow.project_id).where(
            ProjectMissionLinkRow.workspace_id == workspace_id,
            ProjectMissionLinkRow.mission_id == mission_id)))
    try:
        for project_id in projects:
            require_project_member(session, workspace_id, project_id, actor)
    except ProjectScopeError:
        return False
    return True


def _fingerprint(wid, actor, query, kind):
    return hashlib.sha256(json.dumps([wid, actor, query, kind], ensure_ascii=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def _cursor(wid, actor, query, kind, row):
    return _fingerprint(wid, actor, query, kind) + ":" + row.id


def _after(session, statement, model, cursor, wid, actor, query, kind, view):
    if not cursor:
        return statement
    fingerprint, separator, identifier = cursor.partition(":")
    if not separator or fingerprint != _fingerprint(wid, actor, query, kind):
        raise HTTPException(422, "Cursor does not match this search")
    try:
        identifier = str(UUID(identifier))
    except ValueError:
        raise HTTPException(422, "Invalid search cursor") from None
    anchor = session.scalar(statement.where(model.id == identifier).limit(1))
    # A cursor is not proof of permission, even if copied from a valid page.
    if not anchor or view(anchor) is None:
        raise HTTPException(409, "Search cursor unavailable; refresh results")
    return statement.where(or_(model.created_at < anchor.created_at,
        and_(model.created_at == anchor.created_at, model.id < anchor.id)))


def _page(session, statement, model, view, wid, actor, query, kind, after):
    statement = _after(session, statement, model, after, wid, actor, query, kind, view)
    rows = list(session.scalars(statement.order_by(model.created_at.desc(), model.id.desc())
                               .limit(CANDIDATE_LIMIT + 1)))
    visible = []
    for row in rows[:CANDIDATE_LIMIT]:
        item = view(row)
        if item is not None:
            visible.append((row, item))
            if len(visible) > RESULT_LIMIT:
                break
    page = visible[:RESULT_LIMIT]
    has_more = len(visible) > RESULT_LIMIT
    partial = len(rows) > CANDIDATE_LIMIT and not has_more
    # Never reveal an inaccessible candidate as a pagination anchor.
    next_cursor = _cursor(wid, actor, query, kind, page[-1][0]) if has_more else None
    return [item for _, item in page], next_cursor, partial


def _knowledge_claim_digest(hit):
    return hashlib.sha256(json.dumps(hit.claim(), sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def _knowledge_cursor(wid, actor, query, hit):
    return ":".join((_fingerprint(wid, actor, query, "knowledge"),
                     hit.source_id, _knowledge_claim_digest(hit)))


def _knowledge_cursor_anchor(cursor, wid, actor, query):
    parts = cursor.split(":")
    if len(parts) != 3 or parts[0] != _fingerprint(wid, actor, query, "knowledge"):
        raise HTTPException(422, "Cursor does not match this search")
    try:
        identifier = str(UUID(parts[1]))
    except ValueError:
        raise HTTPException(422, "Invalid knowledge search cursor") from None
    digest = parts[2]
    if len(digest) != 64 or any(char not in "0123456789abcdef" for char in digest):
        raise HTTPException(422, "Invalid knowledge search cursor")
    return identifier, digest


def _knowledge_page(session, wid, actor, query, after):
    """Page the current bounded ranking; an anchor must still be readable and exact."""
    anchor = _knowledge_cursor_anchor(after, wid, actor, query) if after else None
    try:
        hits = search_visible_knowledge_candidates(session, wid, actor, query)
    except KnowledgeSearchError:
        if anchor:
            raise HTTPException(409, "Knowledge search cursor unavailable; refresh results") from None
        return [], None, False
    start = 0
    if anchor:
        for index, hit in enumerate(hits):
            if (hit.source_id, _knowledge_claim_digest(hit)) != anchor:
                continue
            try:
                verify_citation(session, wid, actor, CitationClaim(**hit.claim()))
            except (HTTPException, ValidationError):
                break
            start = index + 1
            break
        if start == 0:
            raise HTTPException(409, "Knowledge search cursor unavailable; refresh results")
    visible = []
    for hit in hits[start:]:
        try:
            item = verify_citation(session, wid, actor, CitationClaim(**hit.claim()))
        except (HTTPException, ValidationError):
            continue
        visible.append((hit, item))
        if len(visible) > RESULT_LIMIT:
            break
    page = visible[:RESULT_LIMIT]
    next_cursor = _knowledge_cursor(wid, actor, query, page[-1][0]) if len(visible) > RESULT_LIMIT else None
    return [item for _, item in page], next_cursor, True


def register_work_search_routes(app: FastAPI, factory: sessionmaker) -> None:
    @app.get("/api/workspaces/{workspace_id}/work-search")
    def work_search(workspace_id: str, request: Request, response: Response,
                    q: str = Query(min_length=1, max_length=120),
                    tasks_after: str | None = Query(default=None, max_length=101),
                    documents_after: str | None = Query(default=None, max_length=101),
                    knowledge_after: str | None = Query(default=None, max_length=166)):
        response.headers["Cache-Control"] = "no-store"
        actor = principal(request)
        try:
            query = valid_text(q).strip()
            if not query:
                raise ValueError("Empty query")
        except ValueError:
            raise HTTPException(422, "Enter a non-empty valid search query") from None
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            t = MissionTaskRow
            statement = select(t).where(t.workspace_id == workspace_id,
                or_(t.title.icontains(query, autoescape=True), t.expected_result.icontains(query, autoescape=True)),
                _link_allowed(ProjectTaskLinkRow, ProjectTaskLinkRow.task_id, t, t.id, workspace_id, actor),
                _link_allowed(ProjectMissionLinkRow, ProjectMissionLinkRow.mission_id, t, t.mission_id, workspace_id, actor))
            def task_view(task):
                if not _task_visible(session, workspace_id, actor, task.id, task.mission_id):
                    return None
                return {"id": task.id, "mission_id": task.mission_id,
                        "title": task.title, "state": task.state, "version": task.version}
            tasks, task_cursor, task_partial = _page(session, statement, t, task_view,
                workspace_id, actor, query, "tasks", tasks_after)
            knowledge, knowledge_cursor, knowledge_available = _knowledge_page(
                session, workspace_id, actor, query, knowledge_after)
            d = MissionDocumentOutputRow
            statement = select(d).join(ManagedArtifactRow,
                (ManagedArtifactRow.id == d.artifact_id) & (ManagedArtifactRow.workspace_id == workspace_id)
            ).join(ConversationRow, and_(ConversationRow.id == d.conversation_id,
                ConversationRow.workspace_id == workspace_id, ConversationRow.owner_principal_id == d.created_by)
            ).where(d.workspace_id == workspace_id, ManagedArtifactRow.status == "active",
                or_(ManagedArtifactRow.owner_principal_id == actor, ManagedArtifactRow.visibility == "workspace"),
                or_(d.created_by == actor, ManagedArtifactRow.visibility == "workspace"),
                or_(d.title.icontains(query, autoescape=True), d.filename.icontains(query, autoescape=True)),
                _link_allowed(ProjectTaskLinkRow, ProjectTaskLinkRow.task_id, d, d.task_id, workspace_id, actor),
                _link_allowed(ProjectMissionLinkRow, ProjectMissionLinkRow.mission_id, d, d.mission_id, workspace_id, actor),
                _link_allowed(ProjectConversationRow, ProjectConversationRow.conversation_id, d,
                              d.conversation_id, workspace_id, actor))
            def document_view(output):
                if not _task_visible(session, workspace_id, actor, output.task_id, output.mission_id):
                    return None
                try:
                    artifact = visible_artifact(session, workspace_id, output.artifact_id, actor)
                    if not _document_access(session, output, actor, artifact=artifact)["available"]:
                        return None
                    if artifact.sha256 != output.content_sha256 or len(verified_content(artifact)) != output.size_bytes:
                        return None
                except (HTTPException, ProjectScopeError):
                    return None
                return {"id": output.id, "task_id": output.task_id,
                    "mission_id": output.mission_id, "title": output.title,
                    "filename": output.filename, "revision": output.revision,
                    "content_sha256": output.content_sha256, "artifact_id": output.artifact_id}
            documents, document_cursor, document_partial = _page(session, statement, d, document_view,
                workspace_id, actor, query, "documents", documents_after)
            return {"coverage": "bounded", "tasks": tasks, "knowledge": knowledge,
                    "knowledge_available": knowledge_available, "knowledge_next_cursor": knowledge_cursor,
                    "documents": documents,
                    "task_next_cursor": task_cursor, "document_next_cursor": document_cursor,
                    "task_partial": task_partial, "document_partial": document_partial}
