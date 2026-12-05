"""Build private extractive memory from explicitly selected user messages."""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import ConversationMessageRow, ConversationRow, MemoryRecordRow, MemoryRevisionRow
from agentic_company.project_scope import visible_project_scope

SUMMARY_KIND = "conversation_summary"
MAX_EXCERPTS = 6
MAX_EXCERPT_CHARS = 350


def text_digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class MessageExcerpt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message_id: UUID
    start: int = Field(ge=0, le=12000)
    end: int = Field(gt=0, le=12000)

    @model_validator(mode="after")
    def bounded_range(self):
        if not 0 < self.end - self.start <= MAX_EXCERPT_CHARS:
            raise ValueError("Select a bounded excerpt from the message")
        return self


class MemorySummarySelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID
    excerpts: list[MessageExcerpt] = Field(min_length=1, max_length=MAX_EXCERPTS)
    expires_at: AwareDatetime | None = None

    @field_validator("expires_at")
    @classmethod
    def utc_expiry(cls, value):
        if value is not None and value.utcoffset() != timedelta(0):
            raise ValueError("Expiry must be an explicit UTC timestamp")
        return value

    @model_validator(mode="after")
    def unique_messages(self):
        if len({item.message_id for item in self.excerpts}) != len(self.excerpts):
            raise ValueError("A message may be selected once")
        return self


class ConfirmMemorySummary(MemorySummarySelection):
    request_id: UUID
    expected_summary_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirm_private_summary: Literal[True]


class ReviseMemorySummary(ConfirmMemorySummary):
    expected_version: int = Field(ge=1)


class PinnedExcerpt(MessageExcerpt):
    sequence: int = Field(ge=1)
    message_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class PinnedSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    conversation_id: UUID
    excerpts: list[PinnedExcerpt] = Field(min_length=1, max_length=MAX_EXCERPTS)


def _extract(session: Session, workspace_id: str, owner: str, conversation_id: UUID,
             excerpts: list[MessageExcerpt]) -> tuple[str, list[PinnedExcerpt]]:
    conversation = session.get(ConversationRow, str(conversation_id))
    if (conversation is None or conversation.workspace_id != workspace_id or
            conversation.owner_principal_id != owner):
        raise HTTPException(404, "Source conversation not found")
    if visible_project_scope(session, workspace_id, conversation.id):
        raise HTTPException(409, "This Project conversation cannot be saved as Workspace memory")
    ids = {str(excerpt.message_id) for excerpt in excerpts}
    messages = {message.id: message for message in session.scalars(select(ConversationMessageRow).where(
        ConversationMessageRow.workspace_id == workspace_id,
        ConversationMessageRow.conversation_id == conversation.id,
        ConversationMessageRow.author_principal_id == owner,
        ConversationMessageRow.id.in_(ids),
    ))}
    if len(messages) != len(excerpts):
        raise HTTPException(404, "A source message is no longer available")
    fragments: list[str] = []
    sources: list[PinnedExcerpt] = []
    for excerpt in sorted(excerpts, key=lambda item: messages[str(item.message_id)].sequence):
        message = messages[str(excerpt.message_id)]
        if excerpt.end > len(message.content):
            raise HTTPException(409, "A source message changed")
        quote = message.content[excerpt.start:excerpt.end]
        if not quote.strip():
            raise HTTPException(422, "Select text within each source message")
        fragments.append(quote)
        sources.append(PinnedExcerpt(message_id=excerpt.message_id, start=excerpt.start, end=excerpt.end,
                                     sequence=message.sequence, message_sha256=text_digest(message.content)))
    text = "\n\n".join(fragments)
    if len(text) > 2000:
        raise HTTPException(413, "The excerpts exceed the memory size limit")
    return text, sources


def preview_memory_summary(session: Session, workspace_id: str, owner: str, selection: MemorySummarySelection):
    if selection.expires_at is not None and selection.expires_at <= datetime.now(timezone.utc):
        raise HTTPException(422, "Summary expiry must be in the future")
    value, sources = _extract(session, workspace_id, owner, selection.conversation_id, selection.excerpts)
    pinned = PinnedSummary(conversation_id=selection.conversation_id, excerpts=sources)
    return value, pinned, _summary_digest(workspace_id, owner, pinned, text_digest(value), selection.expires_at)


def _summary_digest(workspace_id: str, owner: str, pinned: PinnedSummary,
                    content_sha256: str, expiry: datetime | None) -> str:
    return text_digest(json.dumps({
        "workspace": workspace_id, "owner": owner, "source": pinned.model_dump(mode="json"),
        "expiry": expiry.isoformat() if expiry else None, "content_sha256": content_sha256,
    }, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def _matches_confirmation(workspace_id: str, owner: str, row: MemoryRevisionRow,
                          payload: ConfirmMemorySummary) -> bool:
    if not row.message_excerpts_json:
        return False
    try:
        pinned = PinnedSummary.model_validate_json(row.message_excerpts_json)
    except ValidationError:
        raise HTTPException(503, "Summary provenance is unavailable") from None
    expiry = row.expires_at
    if expiry is not None and expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    return (pinned.conversation_id == payload.conversation_id and expiry == payload.expires_at and
        {(item.message_id, item.start, item.end) for item in pinned.excerpts} ==
        {(item.message_id, item.start, item.end) for item in payload.excerpts} and
        _summary_digest(workspace_id, owner, pinned, row.content_sha256, expiry)
        == payload.expected_summary_sha256)


def save_memory_summary(session: Session, workspace_id: str, owner: str,
                        payload: ConfirmMemorySummary, *, record_id: str | None = None,
                        expected_version: int | None = None) -> tuple[MemoryRecordRow, MemoryRevisionRow]:
    key = str(payload.request_id)

    def fetch_target():
        query = select(MemoryRecordRow).where(MemoryRecordRow.workspace_id == workspace_id,
                                             MemoryRecordRow.owner_principal_id == owner)
        if record_id is None:
            return session.scalar(query.where(MemoryRecordRow.request_key == key))
        return session.scalar(query.where(MemoryRecordRow.id == record_id).with_for_update())

    def replay(record):
        if record is None:
            return None
        if record.status != "active":
            raise HTTPException(409, "Memory was forgotten")
        if record.kind != SUMMARY_KIND or record.visibility != "private":
            raise HTTPException(409, "Expected a private conversation summary")
        row = session.scalar(select(MemoryRevisionRow).where(
            MemoryRevisionRow.workspace_id == workspace_id,
            MemoryRevisionRow.record_id == record.id, MemoryRevisionRow.request_key == key))
        if row is None:
            return None
        if ((expected_version is not None and row.supersedes_revision != expected_version) or
                not _matches_confirmation(workspace_id, owner, row, payload)):
            raise HTTPException(409, "Request ID already used for another summary")
        return record, row

    record = fetch_target()
    if record_id is not None and record is None:
        raise HTTPException(404, "Memory not found")
    previous = replay(record)
    if previous is not None:
        return previous
    if record is not None and record.version != expected_version:
        raise HTTPException(409, "Memory changed")
    content, pinned, digest = preview_memory_summary(session, workspace_id, owner, payload)
    if digest != payload.expected_summary_sha256:
        raise HTTPException(409, "Source changed since preview")
    try:
        prior_revision = record.current_revision if record else None
        if record is None:
            record = MemoryRecordRow(workspace_id=workspace_id, owner_principal_id=owner,
                request_key=key, kind=SUMMARY_KIND, visibility="private",
                status="active", current_revision=1, version=1)
            session.add(record)
            session.flush()
        else:
            changed = session.execute(update(MemoryRecordRow).where(
                MemoryRecordRow.id == record.id, MemoryRecordRow.workspace_id == workspace_id,
                MemoryRecordRow.owner_principal_id == owner, MemoryRecordRow.status == "active",
                MemoryRecordRow.version == expected_version,
            ).values(current_revision=MemoryRecordRow.current_revision + 1,
                     version=MemoryRecordRow.version + 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "Memory changed")
            session.refresh(record)
        row = MemoryRevisionRow(workspace_id=workspace_id, record_id=record.id,
            request_key=key, revision=record.current_revision, supersedes_revision=prior_revision,
            content="", content_sha256=text_digest(content), confidence_basis="conversation_excerpt",
            message_excerpts_json=pinned.model_dump_json(), expires_at=payload.expires_at)
        session.add(row)
        session.commit()
    except IntegrityError:
        session.rollback()
        previous = replay(fetch_target())
        if previous is not None:
            return previous
        raise HTTPException(409, "Concurrent summary save") from None
    return record, row


def visible_summary_source(session: Session, record: MemoryRecordRow, revision: MemoryRevisionRow,
                           actor: str) -> PinnedSummary | None:
    if record.visibility != "private" or record.owner_principal_id != actor or not revision.message_excerpts_json:
        return None
    try:
        pinned = PinnedSummary.model_validate_json(revision.message_excerpts_json)
    except ValidationError:
        return None
    conversation = session.get(ConversationRow, str(pinned.conversation_id))
    if conversation and conversation.workspace_id == record.workspace_id and conversation.owner_principal_id == actor:
        return pinned
    return None


def memory_revision_text(session: Session, record: MemoryRecordRow, revision: MemoryRevisionRow, actor: str) -> str | None:
    if record.kind != SUMMARY_KIND:
        if revision.source_turn_id is not None:
            from agentic_company.memory_provenance import current_source_reply
            try:
                _, source_sha = current_source_reply(
                    session, record.workspace_id, record.owner_principal_id, revision.source_turn_id,
                    require_owner_live=record.owner_principal_id != actor)
                if source_sha != revision.source_response_sha256:
                    return None
            except (HTTPException, ValueError, UnicodeError):
                return None
        return revision.content
    expiry = revision.expires_at
    if expiry and (expiry.replace(tzinfo=timezone.utc) if expiry.tzinfo is None else expiry) <= datetime.now(timezone.utc):
        return None
    pinned = visible_summary_source(session, record, revision, actor)
    if pinned is None:
        return None
    try:
        text, current = _extract(session, record.workspace_id, actor, pinned.conversation_id, pinned.excerpts)
        return text if pinned.excerpts == current and text_digest(text) == revision.content_sha256 else None
    except (HTTPException, ValidationError, UnicodeError):
        return None
