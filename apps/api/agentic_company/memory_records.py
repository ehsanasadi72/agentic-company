"""Owner-controlled memory notes; no automatic model extraction or context grant."""
import hashlib
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import (ConversationRow, ConversationTurnRow, MemoryRecordRow,
                         MemoryRevisionRow, ModelBudgetReservationRow, ModelRunRow, WorkspaceRow)
from agentic_company.memory_search import MemorySearchError, search_visible_memory
from agentic_company.project_scope import visible_project_scope
from agentic_company.memory_summary import (SUMMARY_KIND, ConfirmMemorySummary, MemorySummarySelection,
                                     ReviseMemorySummary, memory_revision_text,
                                     preview_memory_summary, save_memory_summary, visible_summary_source)


class MemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    kind: Literal["fact", "preference", "procedure"]
    content: str = Field(min_length=1, max_length=2000)
    visibility: Literal["private", "workspace"] = "private"
    confirm_workspace_visibility: bool = False
    source_turn_id: UUID | None = None
    expires_at: datetime | None = None

    @field_validator("content")
    @classmethod
    def clean_content(cls, value: str) -> str:
        return valid_text(value)

    @field_validator("expires_at", mode="before")
    @classmethod
    def explicit_utc_expiry(cls, value):
        if value is None:
            return None
        if not isinstance(value, str) or not (value.endswith("Z") or value.endswith("+00:00")):
            raise ValueError("Expiry must be an explicit UTC timestamp")
        return value

    @model_validator(mode="after")
    def confirm_sharing(self):
        if self.visibility == "workspace" and not self.confirm_workspace_visibility:
            raise ValueError("Confirm Workspace visibility")
        return self


class MemoryRevisionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    expected_version: int = Field(ge=1)
    content: str = Field(min_length=1, max_length=2000)
    source_turn_id: UUID | None = None
    expires_at: datetime | None = None

    _clean_content = field_validator("content")(MemoryCreate.clean_content.__func__)
    _explicit_utc_expiry = field_validator("expires_at", mode="before")(
        MemoryCreate.explicit_utc_expiry.__func__)


def _sha(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _utc(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc).isoformat() if value.tzinfo is None else value.astimezone(timezone.utc).isoformat()


def _expired(value: datetime | None) -> bool:
    if value is None:
        return False
    aware = value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
    return aware <= datetime.now(timezone.utc)


def _source_hash(session: Session, workspace_id: str, actor: str, turn_id: UUID | None) -> str | None:
    if turn_id is None:
        return None
    from agentic_company.memory_provenance import current_source_reply
    return current_source_reply(session, workspace_id, actor, str(turn_id))[1]


def _revision(session: Session, record: MemoryRecordRow, number: int) -> MemoryRevisionRow:
    row = session.scalar(select(MemoryRevisionRow).where(
        MemoryRevisionRow.workspace_id == record.workspace_id,
        MemoryRevisionRow.record_id == record.id,
        MemoryRevisionRow.revision == number))
    if not row:
        raise HTTPException(404, "Memory revision not found")
    return row


def _view(session: Session, record: MemoryRecordRow, revision: MemoryRevisionRow, actor: str) -> dict:
    content = memory_revision_text(session, record, revision, actor)
    result = {"id": record.id, "workspace_id": record.workspace_id,
        "kind": record.kind, "visibility": record.visibility, "status": record.status,
        "version": record.version, "current_revision": record.current_revision,
        "revision": revision.revision, "supersedes_revision": revision.supersedes_revision,
        "content": content if content is not None else "", "content_sha256": revision.content_sha256,
        "confidence_basis": revision.confidence_basis,
        "source_kind": "conversation_response" if revision.source_turn_id else "user_note",
        "expires_at": _utc(revision.expires_at), "expired": _expired(revision.expires_at),
        "owner_is_current_user": record.owner_principal_id == actor,
        "created_at": record.created_at}
    if revision.source_turn_id:
        result["source_unavailable"] = content is None
    if revision.source_turn_id and record.owner_principal_id == actor and content is not None:
        result["source_turn_id"] = revision.source_turn_id
        result["source_response_sha256"] = revision.source_response_sha256
    if record.kind == SUMMARY_KIND:
        result["source_kind"] = SUMMARY_KIND
        result["source_unavailable"] = content is None
        pinned = visible_summary_source(session, record, revision, actor)
        if pinned is not None:
            result["source_conversation_id"] = str(pinned.conversation_id)
            result["source_messages"] = [
                {"id": str(item.message_id), "sequence": item.sequence,
                 "start": item.start, "end": item.end}
                for item in pinned.excerpts
            ]
    return result


def create_memory_note(session, workspace_id, actor, payload: MemoryCreate, *, existing_only=False):
    """Shared native memory writer. The caller owns transaction commit/rollback."""
    key = str(payload.request_id)
    if not session.get(WorkspaceRow, workspace_id):
        raise HTTPException(404, "Workspace not found")
    source_hash = _source_hash(session, workspace_id, actor, payload.source_turn_id)
    source_id = str(payload.source_turn_id) if payload.source_turn_id else None
    confidence = "model_suggested" if source_id else "self_reported"
    record = session.scalar(select(MemoryRecordRow).where(
        MemoryRecordRow.workspace_id == workspace_id, MemoryRecordRow.owner_principal_id == actor,
        MemoryRecordRow.request_key == key))
    if record:
        if record.status != "active":
            raise HTTPException(409, "Memory was forgotten")
        first = _revision(session, record, 1)
        if (record.kind != payload.kind or record.visibility != payload.visibility
                or first.content != payload.content or first.source_turn_id != source_id
                or first.source_response_sha256 != source_hash or _utc(first.expires_at) != _utc(payload.expires_at)):
            raise HTTPException(409, "Request ID already used for another memory")
        return record, first
    if existing_only:
        raise HTTPException(409, "Concurrent memory creation")
    record = MemoryRecordRow(workspace_id=workspace_id, owner_principal_id=actor,
        request_key=key, kind=payload.kind, visibility=payload.visibility,
        status="active", current_revision=1, version=1)
    session.add(record)
    session.flush()
    revision = MemoryRevisionRow(workspace_id=workspace_id, record_id=record.id,
        request_key=key, revision=1, supersedes_revision=None, content=payload.content,
        content_sha256=_sha(payload.content), confidence_basis=confidence, source_turn_id=source_id,
        source_response_sha256=source_hash, expires_at=payload.expires_at)
    session.add(revision)
    session.flush()
    return record, revision


def register_memory_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/memory"

    @app.get(base + "/search")
    def search_memory(workspace_id: str, request: Request,
                      q: str = Query(min_length=1, max_length=120),
                      limit: int = Query(default=20, ge=1, le=20)):
        actor = principal(request)
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            try:
                hits = search_visible_memory(session, workspace_id, actor, q, limit=limit)
            except MemorySearchError as error:
                if error.code in {"MEMORY_INDEX_REQUIRED", "MEMORY_CORPUS_INVALID"}:
                    raise HTTPException(503, "Memory search unavailable") from None
                raise HTTPException(422, "Invalid memory query") from None
            return {"items": hits}

    def visible(session: Session, workspace_id: str, record_id: str, actor: str,
                *, owner_only: bool = False) -> MemoryRecordRow:
        record = session.get(MemoryRecordRow, record_id)
        if (not record or record.workspace_id != workspace_id or record.status != "active" or
                (record.owner_principal_id != actor and (owner_only or record.visibility != "workspace"))):
            raise HTTPException(404, "Memory not found")
        return record

    @app.get(base)
    def list_memory(workspace_id: str, request: Request,
                    after: str | None = Query(default=None, max_length=36),
                    limit: int = Query(default=50, ge=1, le=100)):
        actor = principal(request)
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            statement = (select(MemoryRecordRow, MemoryRevisionRow)
                .join(MemoryRevisionRow,
                    (MemoryRevisionRow.workspace_id == MemoryRecordRow.workspace_id) &
                    (MemoryRevisionRow.record_id == MemoryRecordRow.id) &
                    (MemoryRevisionRow.revision == MemoryRecordRow.current_revision))
                .where(MemoryRecordRow.workspace_id == workspace_id,
                    MemoryRecordRow.status == "active",
                    or_(MemoryRecordRow.owner_principal_id == actor,
                        MemoryRecordRow.visibility == "workspace")))
            if after:
                try:
                    statement = statement.where(MemoryRecordRow.id > str(UUID(after)))
                except ValueError:
                    raise HTTPException(422, "Invalid cursor") from None
            rows = session.execute(statement.order_by(MemoryRecordRow.id).limit(limit + 1)).all()
            return {"items": [_view(session, record, revision, actor) for record, revision in rows[:limit]],
                    "next_cursor": rows[limit - 1][0].id if len(rows) > limit else None}

    @app.post(base + "/summaries/preview")
    def preview_summary(workspace_id: str, payload: MemorySummarySelection, request: Request):
        with factory() as session:
            content, pinned, digest = preview_memory_summary(session, workspace_id, principal(request), payload)
            return {"content": content, "summary_sha256": digest,
                    "source_messages": [{"id": str(item.message_id), "sequence": item.sequence}
                                        for item in pinned.excerpts]}

    @app.post(base + "/summaries", status_code=201)
    def create_summary(workspace_id: str, payload: ConfirmMemorySummary, request: Request):
        actor = principal(request)
        with factory() as session:
            record, revision = save_memory_summary(session, workspace_id, actor, payload)
            return _view(session, record, revision, actor)

    @app.post(base + "/summaries/{record_id}/revisions", status_code=201)
    def revise_summary(workspace_id: str, record_id: UUID, payload: ReviseMemorySummary, request: Request):
        actor = principal(request)
        with factory() as session:
            record, revision = save_memory_summary(session, workspace_id, actor, payload,
                record_id=str(record_id), expected_version=payload.expected_version)
            return _view(session, record, revision, actor)

    @app.post(base, status_code=201)
    def create_memory(workspace_id: str, payload: MemoryCreate, request: Request):
        from agentic_company.config_repository import write_actor
        with factory() as session:
            actor = write_actor(session, request, workspace_id, "edit")
            try:
                record, revision = create_memory_note(session, workspace_id, actor, payload)
                session.commit()
            except IntegrityError:
                session.rollback()
                actor = write_actor(session, request, workspace_id, "edit")
                record, revision = create_memory_note(session, workspace_id, actor, payload, existing_only=True)
            return _view(session, record, revision, actor)

    @app.get(base + "/{record_id}")
    def read_memory(workspace_id: str, record_id: UUID, request: Request):
        actor = principal(request)
        with factory() as session:
            record = visible(session, workspace_id, str(record_id), actor)
            return _view(session, record, _revision(session, record, record.current_revision), actor)

    @app.get(base + "/{record_id}/revisions/{number}")
    def read_memory_revision(workspace_id: str, record_id: UUID, number: int, request: Request):
        actor = principal(request)
        with factory() as session:
            record = visible(session, workspace_id, str(record_id), actor)
            return _view(session, record, _revision(session, record, number), actor)

    @app.post(base + "/{record_id}/revisions", status_code=201)
    def revise_memory(workspace_id: str, record_id: UUID,
                      payload: MemoryRevisionCreate, request: Request):
        from agentic_company.config_repository import write_actor
        rid, key = str(record_id), str(payload.request_id)
        with factory() as session:
            actor = write_actor(session, request, workspace_id, "edit")
            record = session.scalar(select(MemoryRecordRow).where(
                MemoryRecordRow.id == rid, MemoryRecordRow.workspace_id == workspace_id).with_for_update())
            if not record or record.status != "active" or record.owner_principal_id != actor:
                raise HTTPException(404, "Memory not found")
            if record.kind == SUMMARY_KIND:
                raise HTTPException(409, "Select excerpts to revise this summary")
            source_hash = _source_hash(session, workspace_id, actor, payload.source_turn_id)
            source_id = str(payload.source_turn_id) if payload.source_turn_id else None
            previous = session.scalar(select(MemoryRevisionRow).where(
                MemoryRevisionRow.record_id == rid, MemoryRevisionRow.request_key == key))
            if previous:
                if (previous.content != payload.content or previous.source_turn_id != source_id or
                        previous.source_response_sha256 != source_hash or
                        _utc(previous.expires_at) != _utc(payload.expires_at)):
                    raise HTTPException(409, "Request ID already used for another revision")
                return _view(session, record, previous, actor)
            if record.version != payload.expected_version:
                raise HTTPException(409, "Memory changed")
            number = record.current_revision + 1
            row = MemoryRevisionRow(workspace_id=workspace_id, record_id=rid,
                request_key=key, revision=number, supersedes_revision=record.current_revision,
                content=payload.content, content_sha256=_sha(payload.content),
                confidence_basis="model_suggested" if source_id else "self_reported",
                source_turn_id=source_id, source_response_sha256=source_hash,
                expires_at=payload.expires_at)
            record.current_revision = number
            record.version += 1
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent memory revision") from None
            return _view(session, record, row, actor)

    @app.delete(base + "/{record_id}", status_code=204)
    def forget_memory(workspace_id: str, record_id: UUID, request: Request,
                      expected_version: int = Query(ge=1)):
        from agentic_company.security import ROLES
        from agentic_company.security_models import WorkspaceMemberRow
        rid = str(record_id)
        with factory() as session:
            # Forget is allowed for archived workspaces by the existing policy.
            from agentic_company.workspace_invitations import lock_membership_workspace
            lock_membership_workspace(session, workspace_id, active=False)
            actor = principal(request)
            security = request.app.state.security
            if security.enabled:
                who = security.resolve(request)
                if who is None or who.id != actor:
                    raise HTTPException(401, "Session expired")
                member = session.get(WorkspaceMemberRow, (workspace_id, actor), populate_existing=True)
                role = "admin" if security.is_platform_admin(who) else member.role if member else None
                if role not in ROLES["edit"]:
                    raise HTTPException(403, "Current Workspace permission required")
            record = session.scalar(select(MemoryRecordRow).where(
                MemoryRecordRow.id == rid, MemoryRecordRow.workspace_id == workspace_id).with_for_update())
            if not record or record.owner_principal_id != actor:
                raise HTTPException(404, "Memory not found")
            if record.status == "forgotten" and record.version == expected_version + 1:
                return
            if record.status != "active" or record.version != expected_version:
                raise HTTPException(409, "Memory changed")
            session.execute(delete(MemoryRevisionRow).where(
                MemoryRevisionRow.workspace_id == workspace_id,
                MemoryRevisionRow.record_id == rid))
            record.status = "forgotten"
            record.current_revision = 0
            record.version += 1
            session.commit()
