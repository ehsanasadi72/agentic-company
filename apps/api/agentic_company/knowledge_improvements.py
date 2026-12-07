"""Review evidence before publishing a new revision of an owned Knowledge source."""
import json
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import KnowledgeImprovementRow, KnowledgeRevisionRow, KnowledgeSourceRow
from agentic_company.knowledge_citations import CitationClaim, verify_citation
from agentic_company.knowledge_lifecycle import current_source
from agentic_company.knowledge_sources import _digest, append_revision


BASE = "/api/workspaces/{workspace_id}/knowledge/sources/{source_id}/improvements"


class SupportingEvidence(CitationClaim):
    stance: Literal["supports", "conflicts"]


class KnowledgeProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    expected_version: int = Field(ge=1)
    expected_revision: int = Field(ge=1)
    content: str = Field(min_length=1, max_length=60000)
    reason: str = Field(min_length=1, max_length=800)
    evidence: list[SupportingEvidence] = Field(min_length=1, max_length=4)

    _valid_text = field_validator("content", "reason")(valid_text)


class ReviewDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirm: Literal[True]


def owned_source(session, workspace_id: str, source_id: str, actor: str, *, lock: bool = False):
    query = select(KnowledgeSourceRow).where(KnowledgeSourceRow.workspace_id == workspace_id,
        KnowledgeSourceRow.id == source_id, KnowledgeSourceRow.owner_principal_id == actor,
        KnowledgeSourceRow.status == "active")
    result = session.scalar(query.with_for_update() if lock else query)
    if not result:
        raise HTTPException(404, "Knowledge source not found")
    return result


def load_proposal(session, workspace_id, source_id, actor, improvement_id, *, lock=False):
    query = select(KnowledgeImprovementRow).where(KnowledgeImprovementRow.id == str(improvement_id),
        KnowledgeImprovementRow.workspace_id == workspace_id, KnowledgeImprovementRow.source_id == source_id,
        KnowledgeImprovementRow.owner_principal_id == actor)
    row = session.scalar(query.with_for_update() if lock else query)
    if not row:
        raise HTTPException(404, "Knowledge improvement not found")
    return row


def original_revision(session, row):
    base = session.scalar(select(KnowledgeRevisionRow).where(KnowledgeRevisionRow.workspace_id == row.workspace_id,
        KnowledgeRevisionRow.source_id == row.source_id, KnowledgeRevisionRow.revision == row.base_revision))
    if not base or _digest(base.content) != base.content_sha256 or base.content_sha256 != row.base_sha256:
        raise HTTPException(409, "The original Knowledge revision is unavailable")
    return base


def checked_evidence(session, source, actor, claims):
    verified = []
    for claim in claims:
        if str(claim.source_id) == source.id:
            raise HTTPException(422, "Choose evidence from a different Knowledge source")
        reader = None if source.visibility == "workspace" else actor
        verified.append({**verify_citation(session, source.workspace_id, reader, claim), "stance": claim.stance})
    return verified


def stored_claims(row):
    return [SupportingEvidence.model_validate(item) for item in json.loads(row.evidence_json)]


def receipt(row):
    return {"id": row.id, "base_revision": row.base_revision, "created_at": row.created_at,
            "applied_revision": row.applied_revision, "reverted_revision": row.reverted_revision}


def review_view(session, source, row, actor):
    state = "reverted" if row.reverted_revision else "applied" if row.applied_revision else "ready"
    result = {**receipt(row), "state": state, "review_sha256": row.review_sha256}
    try:
        proofs = checked_evidence(session, source, actor, stored_claims(row))
        base = original_revision(session, row)
    except HTTPException:
        return {**result, "state": "stale" if state == "ready" else state, "evidence_available": False}
    if state == "ready":
        if (source.version, source.current_revision) != (row.base_version, row.base_revision):
            return {**result, "state": "stale", "evidence_available": True}
        if any(proof["stance"] == "conflicts" for proof in proofs):
            result["state"] = "conflicting"
    return {**result, "evidence_available": True, "evidence": proofs,
            "before": base.content, "after": row.content, "reason": row.reason}


def register_knowledge_improvement_routes(app: FastAPI, factory: sessionmaker):
    @app.get(BASE)
    def list_drafts(workspace_id: str, source_id: UUID, request: Request,
                    offset: int = Query(default=0, ge=0, le=2000)):
        with factory() as session:
            source = owned_source(session, workspace_id, str(source_id), principal(request))
            rows = session.scalars(select(KnowledgeImprovementRow).where(
                KnowledgeImprovementRow.source_id == source.id,
                KnowledgeImprovementRow.owner_principal_id == source.owner_principal_id)
                .order_by(KnowledgeImprovementRow.created_at.desc(), KnowledgeImprovementRow.id.desc())
                .offset(offset).limit(21)).all()
            return {"items": [receipt(row) for row in rows[:20]], "has_more": len(rows) > 20}

    @app.post(BASE, status_code=201)
    def propose(workspace_id: str, source_id: UUID, payload: KnowledgeProposal, request: Request):
        actor = principal(request)
        key = str(payload.request_id)
        signature = _digest(json.dumps([workspace_id, str(source_id), actor, payload.model_dump(mode="json")],
                                       sort_keys=True, ensure_ascii=True))
        try:
            with factory.begin() as session:
                from agentic_company.config_repository import write_actor
                actor = write_actor(session, request, workspace_id, "edit")
                source = owned_source(session, workspace_id, str(source_id), actor, lock=True)
                existing = session.scalar(select(KnowledgeImprovementRow).where(
                    KnowledgeImprovementRow.source_id == source.id, KnowledgeImprovementRow.request_key == key))
                if existing:
                    if existing.review_sha256 != signature:
                        raise HTTPException(409, "Request ID already used for a different draft")
                    return {"id": existing.id}
                source, revision = current_source(session, workspace_id, source.id, actor,
                    payload.expected_version, payload.expected_revision, rebuild=True)
                if payload.content == revision.content:
                    raise HTTPException(422, "The proposal must change the original text")
                checked_evidence(session, source, actor, payload.evidence)
                if not any(claim.stance == "supports" for claim in payload.evidence):
                    raise HTTPException(422, "Include at least one supporting quotation")
                row = KnowledgeImprovementRow(workspace_id=workspace_id, source_id=source.id,
                    owner_principal_id=actor, request_key=key, review_sha256=signature,
                    base_version=source.version, base_revision=revision.revision, base_sha256=revision.content_sha256,
                    evidence_json=json.dumps([claim.model_dump(mode="json") for claim in payload.evidence]),
                    content=payload.content, reason=payload.reason)
                session.add(row)
                session.flush()
                return {"id": row.id}
        except IntegrityError:
            raise HTTPException(409, "The draft or source changed concurrently. Refresh the review.") from None

    @app.get(BASE + "/{improvement_id}")
    def view(workspace_id: str, source_id: UUID, improvement_id: UUID, request: Request):
        actor = principal(request)
        with factory() as session:
            source = owned_source(session, workspace_id, str(source_id), actor)
            row = load_proposal(session, workspace_id, source.id, actor, improvement_id)
            return review_view(session, source, row, actor)

    @app.post(BASE + "/{improvement_id}/apply", status_code=201)
    @app.post(BASE + "/{improvement_id}/revert", status_code=201)
    def decide(workspace_id: str, source_id: UUID, improvement_id: UUID, payload: ReviewDecision, request: Request):
        actor = principal(request)
        reverting = request.url.path.endswith("/revert")
        try:
            with factory.begin() as session:
                from agentic_company.config_repository import write_actor
                actor = write_actor(session, request, workspace_id, "edit")
                row = load_proposal(session, workspace_id, str(source_id), actor, improvement_id, lock=True)
                if row.review_sha256 != payload.review_sha256:
                    raise HTTPException(409, "Review the current proposal before confirming")
                ids = {row.source_id}
                if not reverting:
                    ids.update(str(claim.source_id) for claim in stored_claims(row))
                locked = session.scalars(select(KnowledgeSourceRow).where(
                    KnowledgeSourceRow.workspace_id == workspace_id, KnowledgeSourceRow.id.in_(ids))
                    .order_by(KnowledgeSourceRow.id).with_for_update()).all()
                source = next((item for item in locked if item.id == row.source_id), None)
                if not source or source.status != "active" or source.owner_principal_id != actor:
                    raise HTTPException(404, "Knowledge source not found")
                if reverting:
                    if row.reverted_revision:
                        return receipt(row)
                    if source.current_revision != row.applied_revision:
                        raise HTTPException(409, "Only the currently published improvement can be reverted")
                    base = original_revision(session, row)
                    revision = append_revision(session, source, base.content, str(uuid4()),
                                               artifact_id=base.artifact_id, parser_version=base.parser_version)
                    row.reverted_revision = revision.revision
                else:
                    if row.applied_revision:
                        return receipt(row)
                    review = review_view(session, source, row, actor)
                    if review["state"] != "ready":
                        raise HTTPException(409, "Resolve stale or conflicting evidence before publishing")
                    revision = append_revision(session, source, row.content, str(uuid4()))
                    row.applied_revision = revision.revision
                return receipt(row)
        except IntegrityError:
            raise HTTPException(409, "The Knowledge source changed concurrently. Refresh the review.") from None
