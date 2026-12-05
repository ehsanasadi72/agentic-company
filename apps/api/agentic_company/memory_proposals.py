"""Private extractive proposals, explicit owner decisions and native memory writes."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID, NAMESPACE_URL, uuid4, uuid5

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator, field_validator, ValidationError
from sqlalchemy import func, select

from agentic_company.config_repository import write_actor, digest
from agentic_company.conversations import principal, valid_text
from agentic_company.db import MemoryRecordRow, WorkspaceRow
from agentic_company.memory_proposal_models import MemoryProposalRow, MemoryProposalDecisionRow
from agentic_company.memory_provenance import current_source_reply
from agentic_company.memory_records import MemoryCreate, create_memory_note

BASE = "/api/workspaces/{workspace_id}/memory-proposals"
SHA = r"^[a-f0-9]{64}$"
MAX_PROPOSALS = 128
Kind = Literal["fact", "preference", "procedure"]


class ProposalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    source_turn_id: UUID
    source_response_sha256: str = Field(pattern=SHA)
    kind: Kind
    start: int = Field(strict=True, ge=0, le=12000)
    end: int = Field(strict=True, ge=1, le=12000)

    @model_validator(mode="after")
    def bounded(self):
        if not 0 < self.end - self.start <= 2000:
            raise ValueError("Select a bounded exact source excerpt")
        return self


class Decide(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    proposal_sha256: str = Field(pattern=SHA)
    decision: Literal["accepted", "edited", "rejected"]
    edited_content: str | None = Field(default=None, min_length=1, max_length=2000)
    visibility: Literal["private", "workspace"] = "private"
    confirm_workspace_visibility: bool = False
    expires_at: str | None = Field(default=None, max_length=64)
    confirm: Literal[True]

    @field_validator("edited_content")
    @classmethod
    def clean(cls, value):
        return valid_text(value) if value is not None else None

    @model_validator(mode="after")
    def mode(self):
        if (self.decision == "edited") != (self.edited_content is not None):
            raise ValueError("Edited decisions require the exact reviewed replacement text")
        if self.visibility == "workspace" and not self.confirm_workspace_visibility:
            raise ValueError("Confirm Workspace visibility")
        if self.decision == "rejected" and (self.visibility != "private" or self.expires_at is not None
                                             or self.confirm_workspace_visibility):
            raise ValueError("Reject does not save or share memory")
        return self


def _sha(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _workspace(session, wid):
    row = session.get(WorkspaceRow, wid, populate_existing=True)
    if row is None or row.archived_at is not None:
        raise HTTPException(404, "Workspace unavailable")


def _identity(wid, actor, turn_id, response_sha, kind, start, end, content_sha):
    return digest({"format": "native-memory-proposal/v1", "workspace_id": wid, "owner": actor,
                   "source_turn_id": turn_id, "source_response_sha256": response_sha,
                   "kind": kind, "start": start, "end": end, "content_sha256": content_sha})


def _excerpt(session, wid, actor, row):
    text, source_sha = current_source_reply(session, wid, actor, row.source_turn_id)
    if source_sha != row.source_response_sha256 or not 0 <= row.start_offset < row.end_offset <= len(text):
        raise HTTPException(409, "Proposal source changed")
    content = text[row.start_offset:row.end_offset]
    if (not content.strip() or len(content) > 2000 or _sha(content) != row.content_sha256
            or _identity(wid, actor, row.source_turn_id, source_sha, row.kind,
                         row.start_offset, row.end_offset, row.content_sha256) != row.proposal_sha256):
        raise HTTPException(409, "Proposal identity changed")
    return content


def _proposal(session, wid, actor, pid):
    row = session.get(MemoryProposalRow, pid, populate_existing=True)
    if row is None or row.workspace_id != wid or row.owner != actor:
        raise HTTPException(404, "Memory proposal unavailable")
    return row


def _view(session, row):
    decision = session.get(MemoryProposalDecisionRow, row.id, populate_existing=True)
    state, content, record_id = "pending", None, None
    if decision:
        if (decision.workspace_id != row.workspace_id or decision.owner != row.owner
                or decision.proposal_sha256 != row.proposal_sha256):
            raise HTTPException(409, "Proposal decision integrity failed")
        state = decision.decision
        if decision.record_id:
            record = session.get(MemoryRecordRow, decision.record_id, populate_existing=True)
            if not record or record.workspace_id != row.workspace_id or record.owner_principal_id != row.owner:
                raise HTTPException(409, "Proposal memory identity unavailable")
            if record.status == "forgotten":
                state = "forgotten"
            else:
                record_id = record.id
    else:
        try:
            content = _excerpt(session, row.workspace_id, row.owner, row)
        except HTTPException:
            state = "source_unavailable"
    # Never re-expose a decided or forgotten note from the retained proposal.
    return {"id": row.id, "kind": row.kind, "state": state, "content": content,
            "proposal_sha256": row.proposal_sha256, "source_turn_id": row.source_turn_id if state == "pending" else None,
            "memory_record_id": record_id, "created_at": row.created_at,
            "confidence_basis": "model_suggested", "automatically_retrieved": False}


def register_memory_proposal_routes(app, factory):
    @app.get(BASE)
    def proposals(workspace_id: str, request: Request, response: Response, after: UUID | None = None):
        response.headers["Cache-Control"] = "no-store"
        actor = principal(request)
        with factory() as session:
            _workspace(session, workspace_id)
            query = select(MemoryProposalRow).where(MemoryProposalRow.workspace_id == workspace_id,
                                                   MemoryProposalRow.owner == actor)
            if after:
                query = query.where(MemoryProposalRow.id > str(after))
            rows = session.scalars(query.order_by(MemoryProposalRow.id).limit(31)).all()
            return {"items": [_view(session, row) for row in rows[:30]],
                    "next_cursor": rows[29].id if len(rows) > 30 else None}

    @app.post(BASE, status_code=201)
    def propose(workspace_id: str, payload: ProposalCreate, request: Request):
        with factory.begin() as session:
            actor = write_actor(session, request, workspace_id, "edit")
            turn_id = str(payload.source_turn_id)
            text, source_sha = current_source_reply(session, workspace_id, actor, turn_id)
            if source_sha != payload.source_response_sha256 or payload.end > len(text):
                raise HTTPException(409, "Select an exact current source reply")
            content = text[payload.start:payload.end]
            if not content.strip():
                raise HTTPException(422, "Select a nonempty reply excerpt")
            content_sha = _sha(content)
            sha = _identity(workspace_id, actor, turn_id, source_sha, payload.kind,
                            payload.start, payload.end, content_sha)
            prior = session.scalar(select(MemoryProposalRow).where(
                MemoryProposalRow.workspace_id == workspace_id, MemoryProposalRow.owner == actor,
                MemoryProposalRow.request_id == str(payload.request_id)))
            if prior:
                if prior.proposal_sha256 != sha:
                    raise HTTPException(409, "Proposal request identity changed")
                return _view(session, prior)
            existing = session.scalar(select(MemoryProposalRow).where(
                MemoryProposalRow.workspace_id == workspace_id, MemoryProposalRow.owner == actor,
                MemoryProposalRow.source_turn_id == turn_id, MemoryProposalRow.kind == payload.kind,
                MemoryProposalRow.content_sha256 == content_sha))
            if existing:
                if existing.proposal_sha256 != sha:
                    raise HTTPException(409, "Equivalent source excerpt already proposed")
                return _view(session, existing)
            count = session.scalar(select(func.count()).select_from(MemoryProposalRow).where(
                MemoryProposalRow.workspace_id == workspace_id, MemoryProposalRow.owner == actor))
            if count >= MAX_PROPOSALS:
                raise HTTPException(409, "Private proposal capacity reached")
            row = MemoryProposalRow(id=str(uuid4()), workspace_id=workspace_id, owner=actor,
                request_id=str(payload.request_id), source_turn_id=turn_id, source_response_sha256=source_sha,
                kind=payload.kind, start_offset=payload.start, end_offset=payload.end,
                content_sha256=content_sha, proposal_sha256=sha)
            session.add(row)
            session.flush()
            return _view(session, row)

    @app.post(BASE + "/{proposal_id}/decision")
    def decide(workspace_id: str, proposal_id: UUID, payload: Decide, request: Request):
        with factory.begin() as session:
            actor = write_actor(session, request, workspace_id, "edit")
            row = _proposal(session, workspace_id, actor, str(proposal_id))
            if row.proposal_sha256 != payload.proposal_sha256:
                raise HTTPException(409, "Review the exact proposal")
            request_sha = digest({"proposal_id": row.id, "owner": actor, "decision": payload.model_dump(mode="json")})
            prior = session.get(MemoryProposalDecisionRow, row.id)
            if prior:
                if prior.request_id != str(payload.request_id) or prior.request_sha256 != request_sha:
                    raise HTTPException(409, "Proposal already has an owner decision")
                return _view(session, row)
            conflict = session.scalar(select(MemoryProposalDecisionRow.proposal_id).where(
                MemoryProposalDecisionRow.workspace_id == workspace_id, MemoryProposalDecisionRow.owner == actor,
                MemoryProposalDecisionRow.request_id == str(payload.request_id)))
            if conflict:
                raise HTTPException(409, "Decision request identity changed")
            record_id = None
            if payload.decision != "rejected":
                original = _excerpt(session, workspace_id, actor, row)
                content = payload.edited_content if payload.decision == "edited" else original
                if not content.strip():
                    raise HTTPException(422, "Memory text required")
                try:
                    native = MemoryCreate.model_validate({"request_id": str(uuid5(NAMESPACE_URL, "memory-proposal:" + row.id)),
                        "kind": row.kind, "content": content, "visibility": payload.visibility,
                        "confirm_workspace_visibility": payload.confirm_workspace_visibility,
                        "source_turn_id": row.source_turn_id, "expires_at": payload.expires_at})
                except (ValidationError, ValueError):
                    raise HTTPException(422, "Invalid native memory decision") from None
                if native.expires_at and native.expires_at <= datetime.now(timezone.utc):
                    raise HTTPException(422, "Choose a future expiry")
                record, revision = create_memory_note(session, workspace_id, actor, native)
                if revision.source_response_sha256 != row.source_response_sha256:
                    raise HTTPException(409, "Proposal source changed")
                record_id = record.id
            session.add(MemoryProposalDecisionRow(proposal_id=row.id, workspace_id=workspace_id,
                owner=actor, request_id=str(payload.request_id), request_sha256=request_sha,
                proposal_sha256=row.proposal_sha256, decision=payload.decision, record_id=record_id))
            session.flush()
            return _view(session, row)
