"""Preview explicitly selected, currently authorized references for a future model turn.

This read-only service never grants a provider call or persists a Run. Reference
text is untrusted data; callers must reauthorize and pin it again at dispatch.
"""
import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.agent_knowledge_policy import effective_knowledge
from agentic_company.conversations import principal
from agentic_company.context_manifest import reference_preview_manifest
from agentic_company.db import ConversationRow, MemoryRecordRow, MemoryRevisionRow
from agentic_company.knowledge_citations import CitationClaim, verify_citation
from agentic_company.knowledge_search import KnowledgeSearchError, search_visible_knowledge
from agentic_company.memory_summary import memory_revision_text
from agentic_company.project_scope import ProjectScopeError, validate_project_conversation

MAX_SELECTED_BYTES = 8_000


class MemoryClaim(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record_id: UUID
    revision: int = Field(ge=1)
    content_sha256: str = Field(pattern="^[0-9a-f]{64}$")


class ContextSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    knowledge: list[CitationClaim] = Field(default_factory=list, max_length=5)
    memory: list[MemoryClaim] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def distinct_nonempty(self):
        if not self.knowledge and not self.memory:
            raise ValueError("Select at least one reference")
        if (len({claim.source_id for claim in self.knowledge}) != len(self.knowledge) or
                len({claim.record_id for claim in self.memory}) != len(self.memory)):
            raise ValueError("A reference may be selected only once")
        return self


def preview_selected_context(session: Session, workspace_id: str, actor: str,
                             selection: ContextSelection, *, shared_knowledge_only: bool = False) -> dict:
    """Recheck source, revision, hash, ACL and expiry on each preview request."""
    items: list[dict] = []
    for claim in selection.knowledge:
        cited = verify_citation(session, workspace_id, None if shared_knowledge_only else actor, claim)
        items.append({"kind": "knowledge_quote", "source_id": cited["source_id"],
            "title": cited["source_title"], "revision": cited["revision"],
            "content_sha256": cited["content_sha256"], "start": cited["start"],
            "end": cited["end"], "text": cited["quote"]})
    now = datetime.now(timezone.utc)
    for claim in selection.memory:
        record = session.get(MemoryRecordRow, str(claim.record_id))
        if (not record or record.workspace_id != workspace_id or record.status != "active" or
                (record.owner_principal_id != actor and record.visibility != "workspace")):
            raise HTTPException(404, "Memory not found")
        if record.current_revision != claim.revision:
            raise HTTPException(409, "Memory reference changed")
        revision = session.scalar(select(MemoryRevisionRow).where(
            MemoryRevisionRow.workspace_id == workspace_id,
            MemoryRevisionRow.record_id == record.id,
            MemoryRevisionRow.revision == claim.revision))
        if not revision:
            raise HTTPException(503, "Memory revision unavailable")
        expiry = revision.expires_at
        if expiry and (expiry.replace(tzinfo=timezone.utc) if expiry.tzinfo is None else expiry) <= now:
            raise HTTPException(409, "Memory reference expired")
        content = memory_revision_text(session, record, revision, actor)
        if content is None:
            raise HTTPException(409, "Memory source is no longer available")
        try:
            encoded = content.encode("utf-8")
        except (AttributeError, UnicodeError):
            raise HTTPException(503, "Memory revision invalid") from None
        if hashlib.sha256(encoded).hexdigest() != revision.content_sha256:
            raise HTTPException(503, "Memory revision invalid")
        if claim.content_sha256 != revision.content_sha256:
            raise HTTPException(409, "Memory reference changed")
        items.append({"kind": "memory_note", "record_id": record.id,
            "revision": revision.revision, "content_sha256": revision.content_sha256,
            "confidence_basis": revision.confidence_basis, "text": content})
    canonical = json.dumps(items, ensure_ascii=False, sort_keys=True,
                           separators=(",", ":")).encode("utf-8")
    if len(canonical) > MAX_SELECTED_BYTES:
        raise HTTPException(413, "Selected references exceed preview limit")
    digest = hashlib.sha256(canonical).hexdigest()
    return {"items": items, "utf8_bytes": len(canonical),
            "sha256": digest, "model_context_granted": False,
            "context_manifest": reference_preview_manifest(workspace_id, items, digest, len(canonical))}


def preview_agent_context(session, workspace_id, actor, selection, *, agent_id, project_id):
    policy = effective_knowledge(session, workspace_id, agent_id, project_id)
    if ((project_id and (not policy.project_reviewed or selection.memory)) or
            not policy.permits(claim.source_id for claim in selection.knowledge)):
        raise HTTPException(409, "Selected references are outside this Agent's knowledge policy")
    preview = preview_selected_context(session, workspace_id, actor, selection,
                                       shared_knowledge_only=policy.sources is not None)
    preview["context_manifest"]["scope"].update(agent_id=agent_id, project_id=project_id)
    return preview


def suggested_knowledge(session, workspace_id, actor, agent_id, project_id, message):
    policy = effective_knowledge(session, workspace_id, agent_id, project_id)
    query = message.strip()[:120]
    if not policy.suggest_references or not query:
        return []
    hits = search_visible_knowledge(session, workspace_id, actor, query, limit=3,
                                   workspace_only=True, source_ids=tuple(sorted(policy.sources)))
    # One quote per source, with nearby text to answer the question.
    suggestions = {}
    for hit in hits:
        suggestions.setdefault(hit.source_id, {**hit.view(), **hit.claim(adjacent_text=True)})
    return list(suggestions.values())


def register_context_preview_routes(app: FastAPI, factory: sessionmaker):
    @app.post("/api/workspaces/{workspace_id}/context-preview")
    def preview(workspace_id: str, request: Request, selection: ContextSelection):
        with factory() as session:
            return preview_selected_context(session, workspace_id, principal(request), selection)

    scope_route = "/api/workspaces/{workspace_id}/conversations/{conversation_id}/knowledge"

    def conversation_scope(session, workspace_id, conversation_id, actor):
        conv = session.get(ConversationRow, str(conversation_id))
        if not conv or conv.workspace_id != workspace_id or conv.owner_principal_id != actor or not conv.agent_id:
            raise HTTPException(404, "Conversation not found")
        try:
            scope, _ = validate_project_conversation(session, workspace_id, conv.id, actor)
        except ProjectScopeError:
            raise HTTPException(409, "Project execution access is unavailable") from None
        return conv.agent_id, scope.project_id if scope else None

    @app.get(scope_route + "/search")
    def find_references(workspace_id: str, conversation_id: UUID, request: Request,
                        q: str = Query(min_length=1, max_length=120)):
        actor = principal(request)
        with factory() as session:
            agent_id, project_id = conversation_scope(session, workspace_id, conversation_id, actor)
            policy = effective_knowledge(session, workspace_id, agent_id, project_id)
            if project_id and not policy.project_reviewed:
                return {"items": []}
            try:
                hits = search_visible_knowledge(session, workspace_id, actor, q,
                    workspace_only=policy.sources is not None,
                    source_ids=tuple(sorted(policy.sources)) if policy.sources is not None else None)
            except KnowledgeSearchError:
                raise HTTPException(422, "Knowledge search could not read the current scope") from None
            return {"items": [hit.view() for hit in hits]}

    @app.post(scope_route + "/preview")
    def preview_references(workspace_id: str, conversation_id: UUID, request: Request, selection: ContextSelection):
        actor = principal(request)
        with factory() as session:
            agent_id, project_id = conversation_scope(session, workspace_id, conversation_id, actor)
            return preview_agent_context(session, workspace_id, actor, selection,
                                         agent_id=agent_id, project_id=project_id)
