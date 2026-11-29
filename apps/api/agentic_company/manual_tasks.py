"""Standalone task creation using the existing task registry; no execution."""
import hashlib
import json
import re
from datetime import date
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import ConversationRow, ConversationTurnRow, ManualTaskGoalRow, MissionTaskRow, WorkspaceRow
from agentic_company.conversations import principal
from agentic_company.manual_task_relationships import count_unfinished_prerequisites, standalone_task
from agentic_company.mission_tasks import agent_or_409, event, move


class ManualTaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    title: str = Field(min_length=3, max_length=400)
    expected_result: str = Field(min_length=10, max_length=600)
    owner_agent_id: UUID | None = None
    assign_to_self: bool = Field(default=False, strict=True)
    priority: Literal['low', 'normal', 'high', 'urgent'] = 'normal'
    due_on: date | None = None

    @field_validator('due_on', mode='before')
    @classmethod
    def valid_due_on(cls, value):
        if value is not None and (not isinstance(value, str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}', value)):
            raise ValueError('Use a date in YYYY-MM-DD format')
        return value

    @model_validator(mode="after")
    def one_owner(self):
        if self.assign_to_self and self.owner_agent_id:
            raise ValueError("Choose one owner")
        return self

    @field_validator("title", "expected_result")
    @classmethod
    def valid_text(cls, value):
        if "\x00" in value:
            raise ValueError("Text cannot contain NUL")
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise ValueError("Text must be valid UTF-8") from None
        return value


class ManualTaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    expected_version: int = Field(ge=1)
    title: str = Field(min_length=3, max_length=400)
    expected_result: str = Field(min_length=10, max_length=600)
    owner_agent_id: UUID | None = None
    assign_to_self: bool | None = Field(default=None, strict=True)
    priority: Literal['low', 'normal', 'high', 'urgent'] | None = None
    due_on: date | None = None

    _valid_due_on = field_validator('due_on', mode='before')(ManualTaskCreate.valid_due_on.__func__)

    @model_validator(mode="after")
    def one_owner(self):
        if self.assign_to_self and self.owner_agent_id:
            raise ValueError("Choose one owner")
        return self

    _valid_text = field_validator("title", "expected_result")(ManualTaskCreate.valid_text.__func__)


def request_digest(title: str, expected_result: str, owner: str | None, human_owner: str | None = None,
                   priority: str = 'normal', due_on: date | None = None) -> str:
    fields = [title, expected_result, owner]
    if human_owner is not None:
        fields.append(["human", human_owner])
    if priority != 'normal' or due_on is not None:
        fields.append(['planning', priority, due_on.isoformat() if due_on else None])
    value = json.dumps(fields, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def task_view(row, caller, unfinished_prerequisites: int = 0):
    result = {"id": row.id, "workspace_id": row.workspace_id, "title": row.title,
            "expected_result": row.expected_result, "owner_agent_id": row.owner_agent_id,
            "owner_type": "human" if row.owner_principal_id else "agent" if row.owner_agent_id else "unassigned",
            "owner_is_current_user": bool(row.owner_principal_id and row.owner_principal_id == caller),
            "priority": row.priority or 'normal', "due_on": row.due_on.isoformat() if row.due_on else None,
            "state": row.state, "version": row.version, "created_at": row.created_at,
            "execution_available": False}
    if unfinished_prerequisites:
        result["unfinished_prerequisites"] = unfinished_prerequisites
    return result


def register_manual_task_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/manual-tasks"

    @app.get(base)
    def list_tasks(workspace_id: str, request: Request, limit: int = Query(default=50, ge=1, le=100),
                   after: str | None = Query(default=None, max_length=36),
                   priority: Literal['low', 'normal', 'high', 'urgent'] | None = None,
                   owner: Literal['mine', 'human', 'agent', 'unassigned'] | None = None,
                   state: Literal['pending', 'human_in_progress', 'human_reported_done'] | None = None,
                   goal_id: UUID | None = None,
                   due_before: str | None = Query(default=None, min_length=10, max_length=10),
                   q: str | None = Query(default=None, min_length=1, max_length=100)):
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            statement = select(MissionTaskRow).where(MissionTaskRow.workspace_id == workspace_id,
                MissionTaskRow.mission_id.is_(None)).order_by(MissionTaskRow.id).limit(limit + 1)
            if state:
                statement = statement.where(MissionTaskRow.state == state)
            if goal_id is not None:
                statement = statement.where(select(ManualTaskGoalRow.task_id).where(
                    ManualTaskGoalRow.workspace_id == workspace_id,
                    ManualTaskGoalRow.task_id == MissionTaskRow.id,
                    ManualTaskGoalRow.goal_id == str(goal_id)).exists())
            if priority:
                statement = statement.where(or_(MissionTaskRow.priority == 'normal', MissionTaskRow.priority.is_(None))
                    if priority == 'normal' else MissionTaskRow.priority == priority)
            if owner == 'mine':
                statement = statement.where(MissionTaskRow.owner_principal_id == principal(request))
            elif owner == 'human':
                statement = statement.where(MissionTaskRow.owner_principal_id.is_not(None))
            elif owner == 'agent':
                statement = statement.where(MissionTaskRow.owner_agent_id.is_not(None), MissionTaskRow.owner_principal_id.is_(None))
            elif owner == 'unassigned':
                statement = statement.where(MissionTaskRow.owner_agent_id.is_(None), MissionTaskRow.owner_principal_id.is_(None))
            if due_before:
                try:
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', due_before):
                        raise ValueError('Invalid date')
                    deadline = date.fromisoformat(due_before)
                except ValueError:
                    raise HTTPException(422, 'Use a valid YYYY-MM-DD date') from None
                statement = statement.where(MissionTaskRow.due_on <= deadline)
            if q is not None:
                query = q.strip()
                if not query or '\x00' in query:
                    raise HTTPException(422, 'Search text must not be empty')
                statement = statement.where(or_(MissionTaskRow.title.icontains(query, autoescape=True),
                                                MissionTaskRow.expected_result.icontains(query, autoescape=True)))
            if after:
                try:
                    cursor = str(UUID(after))
                except ValueError:
                    raise HTTPException(422, "Invalid cursor") from None
                statement = statement.where(MissionTaskRow.id > cursor)
            rows = list(session.scalars(statement))
            counts = count_unfinished_prerequisites(session, workspace_id, [row.id for row in rows[:limit]])
            actor = principal(request)
            return {"items": [task_view(row, actor, counts.get(row.id, 0)) for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].id if len(rows) > limit else None}

    @app.post(base, status_code=201)
    def create_task(workspace_id: str, payload: ManualTaskCreate, request: Request):
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            request_key = str(payload.request_id)
            owner = str(payload.owner_agent_id) if payload.owner_agent_id else None
            human_owner = principal(request) if payload.assign_to_self else None
            digest = request_digest(payload.title, payload.expected_result, owner, human_owner, payload.priority, payload.due_on)

            def existing():
                row = session.scalar(select(MissionTaskRow).where(
                    MissionTaskRow.workspace_id == workspace_id, MissionTaskRow.request_key == request_key))
                if row and (row.mission_id is not None or row.request_sha256 != digest):
                    raise HTTPException(409, "Request ID already used for different task")
                return row

            row = existing()
            if row:
                return task_view(row, principal(request))
            if owner:
                agent_or_409(session, workspace_id, owner)
            row = MissionTaskRow(workspace_id=workspace_id, mission_id=None, plan_sha256=None,
                request_key=request_key, request_sha256=digest, task_key="manual-" + uuid4().hex,
                title=payload.title, expected_result=payload.expected_result, owner_agent_id=owner,
                owner_principal_id=human_owner, priority=None if payload.priority == 'normal' else payload.priority,
                due_on=payload.due_on)
            session.add(row)
            try:
                session.flush()
                event(session, row, "manual_created", None)
                session.commit()
            except IntegrityError:
                session.rollback()
                row = existing()
                if not row:
                    raise HTTPException(409, "Concurrent task creation; retry with the same ID") from None
            return task_view(row, principal(request))

    @app.get(base + "/{task_id}")
    def read_task(workspace_id: str, task_id: str, request: Request):
        with factory() as session:
            row = standalone_task(session, workspace_id, task_id)
            actor = principal(request)
            counts = count_unfinished_prerequisites(session, workspace_id, [row.id])
            result = task_view(row, actor, counts.get(row.id, 0))
            if row.origin_turn_id:
                result["origin_kind"] = "conversation_response"
                turn = session.get(ConversationTurnRow, row.origin_turn_id)
                conversation = session.get(ConversationRow, turn.conversation_id) if turn else None
                if conversation and conversation.workspace_id == workspace_id and conversation.owner_principal_id == actor:
                    result["origin_conversation_id"] = conversation.id
                    result["origin_turn_id"] = turn.id
            return result

    @app.put(base + "/{task_id}")
    def update_task(workspace_id: str, task_id: str, payload: ManualTaskUpdate, request: Request):
        with factory() as session:
            row = standalone_task(session, workspace_id, task_id)
            if row.state not in {'pending', 'human_in_progress', 'human_reported_done'}:
                raise HTTPException(409, "Task cannot be edited in this state")
            owner = str(payload.owner_agent_id) if payload.owner_agent_id else None
            if owner:
                agent_or_409(session, workspace_id, owner)
            human_owner = (None if owner or payload.assign_to_self is False else principal(request)
                           if payload.assign_to_self is True else row.owner_principal_id)
            priority = (None if payload.priority == 'normal' else payload.priority) if payload.priority else row.priority
            due_on = payload.due_on if 'due_on' in payload.model_fields_set else row.due_on
            if row.state != 'pending':
                if (payload.title != row.title or payload.expected_result != row.expected_result or
                        priority != row.priority or due_on != row.due_on):
                    raise HTTPException(409, 'Only ownership can change while manual work is active or reported done')
                if owner or not human_owner:
                    raise HTTPException(409, 'An active or reported Task must retain a human owner')
            move(session, row, payload.expected_version, "manual_updated", title=payload.title,
                 expected_result=payload.expected_result, owner_agent_id=owner, owner_principal_id=human_owner,
                 priority=priority, due_on=due_on)
            session.commit()
            return task_view(row, principal(request))
