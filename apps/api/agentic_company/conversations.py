"""Private conversation and user-message persistence without model execution."""
import json
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, field_validator
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.assistant_message_scope import CONTEXT_START, message_project_context, message_repair_ref
from agentic_company.db import ConversationMessageRow, ConversationRow, ManagedArtifactRow, WorkspaceRow
from agentic_company.mission_tasks import agent_or_409
from agentic_company.project_scope import (ProjectScopeError, require_project_checkout, require_project_executor,
                                    require_project_member, visible_project_scope)
from agentic_company.project_scope_models import ProjectConversationRow, ProjectExecutorRow
from agentic_company.security import request_principal as principal
from agentic_company.agent_test_policy import AGENT_TEST_PROMPT


class ConversationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    title: str = Field(min_length=1, max_length=120)
    agent_id: UUID | None = None
    project_id: UUID | None = None
    checkout_id: UUID | None = None
    test_agent_version: int | None = Field(default=None, ge=1, strict=True)

    @field_validator("title")
    @classmethod
    def title_valid(cls, value):
        return valid_text(value)


class AttachmentRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    artifact_id: UUID
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


ATTACHMENT_REFS = TypeAdapter(list[AttachmentRef])


class MessageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    content: str = Field(min_length=1, max_length=12000)
    attachments: list[AttachmentRef] = Field(default_factory=list, max_length=4)

    @field_validator("attachments")
    @classmethod
    def unique_attachments(cls, value):
        if len({item.artifact_id for item in value}) != len(value):
            raise ValueError("Attach each file only once")
        return value

    @field_validator("content")
    @classmethod
    def content_valid(cls, value):
        return valid_text(value)


def valid_text(value):
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ValueError("Text must be valid UTF-8") from None
    if "\x00" in value:
        raise ValueError("Text cannot contain NUL")
    return value


def conversation_view(row, scope=None):
    result = {"id": row.id, "workspace_id": row.workspace_id, "title": row.title,
            "agent_id": row.agent_id, "visibility": "private", "response_available": False,
            "created_at": row.created_at, "assistant_mode": row.assistant_mode,
              "test_agent_version": row.test_agent_version}
    if scope:
        result.update(project_id=scope.project_id, checkout_id=scope.checkout_id,
                      checkout_revision_sha=scope.checkout_revision_sha)
    return result


def project_conversation_access(factory):
    """Apply the Project boundary to private conversation routes in both modes."""
    def authorize(request: Request):
        cid = request.path_params.get("conversation_id")
        workspace_id = request.path_params.get("workspace_id")
        if not cid or not workspace_id:
            return
        with factory() as session:
            try:
                scope = visible_project_scope(session, workspace_id, str(cid))
                if scope:
                    require_project_member(session, workspace_id, scope.project_id, principal(request))
            except ProjectScopeError:
                raise HTTPException(404, "Conversation not found") from None
    return authorize


def message_view(row):
    return {"id": row.id, "conversation_id": row.conversation_id, "sequence": row.sequence,
            "role": "user", "content": row.content, "created_at": row.created_at}


def _attachment_inventory(session, workspace_id: str, owner: str, ids: set[str]) -> dict:
    if not ids:
        return {}
    visible = select(ManagedArtifactRow.id, ManagedArtifactRow.filename, ManagedArtifactRow.media_type,
                     ManagedArtifactRow.size_bytes, ManagedArtifactRow.sha256).where(
        ManagedArtifactRow.workspace_id == workspace_id,
        ManagedArtifactRow.owner_principal_id == owner,
        ManagedArtifactRow.visibility == "private", ManagedArtifactRow.status == "active",
        ManagedArtifactRow.id.in_(ids))
    return {row.id: row for row in session.execute(visible)}


def validate_private_attachments(session, workspace_id: str, owner: str, refs: list[AttachmentRef]):
    inventory = _attachment_inventory(session, workspace_id, owner, {str(ref.artifact_id) for ref in refs})
    for ref in refs:
        artifact = inventory.get(str(ref.artifact_id))
        if not artifact or artifact.sha256 != ref.sha256:
            raise HTTPException(404, "A private attachment is unavailable")


def message_views(session, workspace_id: str, owner: str, rows: list[ConversationMessageRow]) -> list[dict]:
    refs = {}
    for row in rows:
        if not row.attachments_json or len(row.attachments_json) > 1024:
            continue
        try:
            items = ATTACHMENT_REFS.validate_json(row.attachments_json)
            if len(items) <= 4:
                refs[row.id] = items
        except ValidationError:
            continue
    inventory = _attachment_inventory(session, workspace_id, owner, {
        str(ref.artifact_id) for items in refs.values() for ref in items
    })
    result = []
    for row in rows:
        item = message_view(row)
        if row.attachments_json:
            item["attachments"] = []
            for ref in refs.get(row.id, []):
                artifact = inventory.get(str(ref.artifact_id))
                if artifact and artifact.sha256 == ref.sha256:
                    item["attachments"].append({"artifact_id": artifact.id, "filename": artifact.filename,
                        "media_type": artifact.media_type, "size_bytes": artifact.size_bytes, "available": True})
                else:
                    item["attachments"].append({"artifact_id": str(ref.artifact_id), "available": False})
        result.append(item)
    return result


def register_conversation_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/conversations"

    def require_conversation(session, wid, cid, owner):
        row = session.get(ConversationRow, cid)
        if not row or row.workspace_id != wid or row.owner_principal_id != owner:
            raise HTTPException(404, "Conversation not found")
        return row

    @app.get(base)
    def list_conversations(workspace_id: str, request: Request,
                           limit: int = Query(default=50, ge=1, le=100),
                           after: str | None = Query(default=None, max_length=36), assistant: bool | None = None):
        owner = principal(request)
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            query = select(ConversationRow, ProjectConversationRow).outerjoin(ProjectConversationRow,
                and_(ProjectConversationRow.workspace_id == ConversationRow.workspace_id,
                     ProjectConversationRow.conversation_id == ConversationRow.id)).where(
                or_(ProjectConversationRow.conversation_id.is_(None),
                    select(ProjectExecutorRow.project_id).where(
                        ProjectExecutorRow.workspace_id == workspace_id,
                        ProjectExecutorRow.project_id == ProjectConversationRow.project_id,
                        ProjectExecutorRow.principal_id == owner,
                        ProjectExecutorRow.enabled.is_(True)).exists()),
                ConversationRow.workspace_id == workspace_id,
                ConversationRow.owner_principal_id == owner).order_by(ConversationRow.id).limit(limit + 1)
            if assistant is not None:
                query = query.where(ConversationRow.assistant_mode.is_(assistant))
            if after:
                try:
                    query = query.where(ConversationRow.id > str(UUID(after)))
                except ValueError:
                    raise HTTPException(422, "Invalid cursor") from None
            rows = session.execute(query).all()
            return {"items": [conversation_view(row, scope) for row, scope in rows[:limit]],
                    "next_cursor": rows[limit - 1][0].id if len(rows) > limit else None}

    @app.post(base, status_code=201)
    def create_conversation(workspace_id: str, request: Request, payload: ConversationCreate):
        owner = principal(request)
        agent = str(payload.agent_id) if payload.agent_id else None
        project_id = str(payload.project_id) if payload.project_id else None
        checkout_id = str(payload.checkout_id) if payload.checkout_id else None
        if payload.test_agent_version is not None and (not agent or project_id or checkout_id):
            raise HTTPException(422, "Agent test sessions require one Agent and no Project or checkout")
        if checkout_id and not project_id:
            raise HTTPException(422, "A checkout requires a Project")
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            try:
                if project_id:
                    require_project_executor(session, workspace_id, project_id, owner)
                target = require_project_checkout(session, workspace_id, project_id, checkout_id) if checkout_id else None
            except ProjectScopeError:
                raise HTTPException(404, "Project execution target is unavailable") from None
            def existing():
                row = session.scalar(select(ConversationRow).where(ConversationRow.workspace_id == workspace_id,
                    ConversationRow.owner_principal_id == owner, ConversationRow.request_key == str(payload.request_id)))
                if row:
                    scope = visible_project_scope(session, workspace_id, row.id)
                    if (row.title, row.agent_id, scope.project_id if scope else None,
                            scope.checkout_id if scope else None, scope.checkout_version if scope else None, row.test_agent_version) != (
                            payload.title, agent, project_id, checkout_id, target.version if target else None,
                            payload.test_agent_version):
                        raise HTTPException(409, "Request ID already used for another conversation")
                    return conversation_view(row, scope)
            replay = existing()
            if replay:
                return replay
            if agent:
                profile = agent_or_409(session, workspace_id, agent)
                if payload.test_agent_version is not None and profile.version != payload.test_agent_version:
                    raise HTTPException(409, "Agent profile changed; refresh configuration")
            row = ConversationRow(workspace_id=workspace_id, owner_principal_id=owner,
                request_key=str(payload.request_id), title=payload.title, agent_id=agent,
                test_agent_version=payload.test_agent_version)
            session.add(row)
            try:
                scope = None
                if project_id:
                    session.flush()
                    scope = ProjectConversationRow(conversation_id=row.id, workspace_id=workspace_id,
                        project_id=project_id, checkout_id=checkout_id, checkout_version=target.version if target else None,
                        checkout_revision_sha=target.revision_sha if target else None)
                    session.add(scope)
                session.commit()
            except IntegrityError:
                session.rollback()
                replay = existing()
                if not replay:
                    raise HTTPException(409, "Concurrent conversation creation") from None
                return replay
            return conversation_view(row, scope)

    @app.get(base + "/{conversation_id}")
    def get_conversation(workspace_id: str, conversation_id: str, request: Request):
        owner = principal(request)
        with factory() as session:
            row = require_conversation(session, workspace_id, conversation_id, owner)
            return conversation_view(row, visible_project_scope(session, workspace_id, row.id))

    @app.get(base + "/{conversation_id}/messages")
    def list_messages(workspace_id: str, conversation_id: str, request: Request,
                      after: int = Query(default=0, ge=0), limit: int = Query(default=50, ge=1, le=100)):
        owner = principal(request)
        with factory() as session:
            conversation = require_conversation(session, workspace_id, conversation_id, owner)
            rows = list(session.scalars(select(ConversationMessageRow).where(
                ConversationMessageRow.workspace_id == workspace_id,
                ConversationMessageRow.conversation_id == conversation_id,
                ConversationMessageRow.sequence > after).order_by(ConversationMessageRow.sequence).limit(limit + 1)))
            messages = message_views(session, workspace_id, owner, rows[:limit])
            if conversation.assistant_mode:
                for row, item in zip(rows, messages):
                    item["content"] = row.content.partition(CONTEXT_START)[0]
                    if target := message_repair_ref(row):
                        item["repair_mission_id"] = target
                    if project := message_project_context(row):
                        item["project_context"] = project
            return {"items": messages,
                    "next_cursor": rows[limit - 1].sequence if len(rows) > limit else None}

    @app.post(base + "/{conversation_id}/messages", status_code=201)
    def create_message(workspace_id: str, conversation_id: str, request: Request, payload: MessageCreate):
        owner = principal(request)
        attachments = ATTACHMENT_REFS.dump_json(payload.attachments).decode("utf-8") if payload.attachments else None
        with factory() as session:
            conversation = require_conversation(session, workspace_id, conversation_id, owner)
            if conversation.assistant_mode and CONTEXT_START.strip() in payload.content:
                raise HTTPException(422, "Message contains a reserved Assistant marker")
            if attachments and visible_project_scope(session, workspace_id, conversation_id):
                raise HTTPException(422, "Project conversations accept text and their selected checkout")
            def existing():
                row = session.scalar(select(ConversationMessageRow).where(
                    ConversationMessageRow.conversation_id == conversation_id,
                    ConversationMessageRow.request_key == str(payload.request_id)))
                if row and (row.workspace_id != workspace_id or row.author_principal_id != owner or
                            row.content != payload.content or row.attachments_json != attachments):
                    raise HTTPException(409, "Request ID already used for another message")
                return row
            row = existing()
            if row:
                return message_views(session, workspace_id, owner, [row])[0]
            from agentic_company.task_native_admission import task_native_conversation_bound
            if task_native_conversation_bound(session, workspace_id, conversation_id):
                raise HTTPException(409, "Answer Task-native input from the exact Task detail")
            if conversation.test_agent_version is not None and (attachments or payload.content != AGENT_TEST_PROMPT):
                raise HTTPException(422, "Agent test accepts only the fixed synthetic prompt without attachments")
            validate_private_attachments(session, workspace_id, owner, payload.attachments)
            sequence = session.scalar(update(ConversationRow).where(
                ConversationRow.id == conversation_id, ConversationRow.workspace_id == workspace_id,
                ConversationRow.owner_principal_id == owner,
                or_(ConversationRow.test_agent_version.is_(None), ConversationRow.next_sequence == 1)
                ).values(next_sequence=ConversationRow.next_sequence + 1)
                .returning(ConversationRow.next_sequence))
            if sequence is None:
                row = existing()
                if row:
                    return message_views(session, workspace_id, owner, [row])[0]
                raise HTTPException(409, "Conversation unavailable or single-message test already prepared")
            row = ConversationMessageRow(workspace_id=workspace_id, conversation_id=conversation_id,
                request_key=str(payload.request_id), sequence=sequence - 1,
                author_principal_id=owner, content=payload.content, attachments_json=attachments)
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                row = existing()
                if not row:
                    raise HTTPException(409, "Concurrent message creation") from None
            return message_views(session, workspace_id, owner, [row])[0]
