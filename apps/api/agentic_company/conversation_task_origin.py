"""Create a reviewed, human-owned Task from one settled private chat reply."""
import hashlib
import json
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import (ConversationRow, ConversationTurnRow, MissionTaskRow,
                         ModelBudgetReservationRow, ModelRunRow)
from agentic_company.manual_tasks import ManualTaskCreate, request_digest, task_view
from agentic_company.mission_tasks import event
from agentic_company.project_scope import visible_project_scope


class ConversationTaskCreate(ManualTaskCreate):
    confirm_workspace_visibility: Literal[True] = Field(...)


def add_reply_task(session, wid, actor, key, digest, turn_id, response_hash, payload):
    row = MissionTaskRow(workspace_id=wid, mission_id=None, plan_sha256=None, request_key=key,
        request_sha256=digest, task_key="manual-" + uuid4().hex, title=payload.title,
        expected_result=payload.expected_result, owner_agent_id=None, owner_principal_id=actor,
        priority=None if payload.priority == "normal" else payload.priority, due_on=payload.due_on,
        origin_turn_id=turn_id, origin_response_sha256=response_hash)
    session.add(row)
    session.flush()
    event(session, row, "manual_created", None)
    return row


def register_conversation_task_origin_routes(app: FastAPI, factory: sessionmaker):
    route = "/api/workspaces/{workspace_id}/conversations/{conversation_id}/turns/{turn_id}/task"

    @app.post(route, status_code=201)
    def create_from_reply(workspace_id: str, conversation_id: UUID, turn_id: UUID,
                          payload: ConversationTaskCreate, request: Request):
        if not payload.assign_to_self or payload.owner_agent_id is not None:
            raise HTTPException(422, "Choose yourself as the accountable Task owner")
        actor = principal(request)
        cid, tid, key = str(conversation_id), str(turn_id), str(payload.request_id)
        with factory() as session:
            owned_conversation = select(ConversationRow.id).where(
                ConversationRow.id == cid, ConversationRow.workspace_id == workspace_id,
                ConversationRow.owner_principal_id == actor, ConversationRow.test_agent_version.is_(None)).exists()
            # A write lock serializes saves of the same reply on PostgreSQL and SQLite.
            turn = session.scalar(update(ConversationTurnRow).where(
                ConversationTurnRow.id == tid, ConversationTurnRow.workspace_id == workspace_id,
                ConversationTurnRow.conversation_id == cid, owned_conversation,
            ).values(state=ConversationTurnRow.state).returning(ConversationTurnRow))
            if turn is None:
                raise HTTPException(404, "Conversation reply not found")
            if visible_project_scope(session, workspace_id, cid):
                raise HTTPException(409, "This Project reply cannot be copied to a Workspace task")
            run = session.get(ModelRunRow, turn.run_id) if turn.run_id else None
            reservation = session.scalar(select(ModelBudgetReservationRow).where(
                ModelBudgetReservationRow.workspace_id == workspace_id,
                ModelBudgetReservationRow.run_id == turn.run_id)) if turn.run_id else None
            if (turn.state != "completed" or not turn.response_text or
                    turn.grounding_state not in {None, "cited"} or not run or
                    run.workspace_id != workspace_id or run.state != "completed" or
                    not reservation or reservation.state != "settled"):
                raise HTTPException(409, "A settled Agent reply is required")
            from agentic_company.db import NativeDecisionRow
            from agentic_company.task_native_admission import task_native_run_bound
            decision = session.get(NativeDecisionRow, (workspace_id, turn.id))
            if task_native_run_bound(session, workspace_id, run.id) or (
                    decision is not None and decision.kind == "input_required"):
                raise HTTPException(409, "Task-bound responses and input requests are not new standalone Tasks")
            response_hash = hashlib.sha256(turn.response_text.encode("utf-8")).hexdigest()
            base_digest = request_digest(payload.title, payload.expected_result, None, actor,
                                         payload.priority, payload.due_on)
            digest = hashlib.sha256(json.dumps(["conversation_response", tid, response_hash, base_digest],
                                               separators=(",", ":")).encode()).hexdigest()

            def existing():
                row = session.scalar(select(MissionTaskRow).where(
                    MissionTaskRow.workspace_id == workspace_id, MissionTaskRow.request_key == key))
                if row and (row.mission_id is not None or row.request_sha256 != digest or
                            row.origin_turn_id != tid or row.origin_response_sha256 != response_hash):
                    raise HTTPException(409, "Request ID already used for a different Task")
                if row is not None:
                    return row
                return session.scalar(select(MissionTaskRow).where(
                    MissionTaskRow.workspace_id == workspace_id, MissionTaskRow.mission_id.is_(None),
                    MissionTaskRow.origin_turn_id == tid, MissionTaskRow.request_sha256 == digest,
                    MissionTaskRow.origin_response_sha256 == response_hash,
                ).order_by(MissionTaskRow.created_at, MissionTaskRow.id).limit(1))

            row = existing()
            if row:
                return task_view(row, actor)
            try:
                row = add_reply_task(session, workspace_id, actor, key, digest, tid, response_hash, payload)
                session.commit()
            except IntegrityError:
                session.rollback()
                row = existing()
                if not row:
                    raise HTTPException(409, "Concurrent Task creation; retry with the same ID") from None
            return task_view(row, actor)
