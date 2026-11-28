"""Reconcile authorized Assistant follow-up work from durable, settled replies."""
import asyncio
import logging

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from agentic_company.assistant_intake import (CONTEXT_START, RepairMissionProposal, TaskProposal, checked_turn,
                                      coordinate_after_scope, execute_action, open_repairs, prepare_repair_action,
                                      proposal_hash)
from agentic_company.conversation_context import ConversationContextError, reauthorize_and_build_context
from agentic_company.db import (AssistantActionReceiptRow, AssistantRepairIntentRow, ConversationRow, ConversationTurnRow,
                         MissionTaskRow, ModelRunRow, WorkspaceRow)
from agentic_company.mission_coordination import saved_actor_can_approve
from agentic_company.projects import named_repair_project

LOG = logging.getLogger(__name__)
TERMINAL_RUN_STATES = ("completed", "failed", "blocked", "unknown", "cancelled", "invalid")


def save_task(session, wid, actor, conversation, turn, proposal):
    digest = proposal_hash(turn, proposal, 0)
    existing = session.get(AssistantActionReceiptRow, (wid, turn.id, 0))
    if existing:
        if existing.proposal_hash != digest:
            raise HTTPException(409, "Assistant proposal changed after saving")
        return
    task_id = session.scalar(select(MissionTaskRow.id).join(ConversationTurnRow,
            (ConversationTurnRow.id == MissionTaskRow.origin_turn_id) & (ConversationTurnRow.workspace_id == wid))
        .where(MissionTaskRow.workspace_id == wid, MissionTaskRow.mission_id.is_(None),
               MissionTaskRow.owner_principal_id == actor, ConversationTurnRow.conversation_id == conversation.id,
               MissionTaskRow.state.in_(("pending", "human_in_progress", "blocked", "needs_changes")),
               MissionTaskRow.title == proposal.title, MissionTaskRow.expected_result == proposal.expected_result)
        .order_by(MissionTaskRow.created_at, MissionTaskRow.id).limit(1))
    target = task_id or execute_action(session, wid, actor, conversation, turn, proposal, 0, digest)
    session.add(AssistantActionReceiptRow(workspace_id=wid, turn_id=turn.id, index=0,
                                          proposal_hash=digest, target_id=target))


def process_one_repair(factory, settings):
    with factory.begin() as session:
        candidate = session.execute(
            select(AssistantRepairIntentRow, ConversationTurnRow, ModelRunRow.state)
            .join(ConversationTurnRow, (ConversationTurnRow.id == AssistantRepairIntentRow.turn_id)
                  & (ConversationTurnRow.workspace_id == AssistantRepairIntentRow.workspace_id))
            .join(ModelRunRow, (ModelRunRow.id == ConversationTurnRow.run_id)
                  & (ModelRunRow.workspace_id == ConversationTurnRow.workspace_id))
            .where(AssistantRepairIntentRow.state == "waiting", ModelRunRow.state.in_(TERMINAL_RUN_STATES))
            .order_by(ConversationTurnRow.created_at, ConversationTurnRow.id)
            .limit(1).with_for_update(of=AssistantRepairIntentRow, skip_locked=True)
        ).one_or_none()
        if candidate is None:
            return False
        intent, turn, run_state = candidate
        if run_state != "completed":
            intent.state = "skipped"
            return True
        workspace = session.get(WorkspaceRow, intent.workspace_id, with_for_update={"read": True})
        conversation = session.get(ConversationRow, turn.conversation_id, with_for_update=True)
        if not workspace or workspace.archived_at is not None or not conversation or not conversation.assistant_mode:
            intent.state = "blocked"
            return True
        wid, tid, actor = intent.workspace_id, turn.id, conversation.owner_principal_id
        try:
            context = reauthorize_and_build_context(session, settings, actor, wid, conversation.id, turn.message_id)
            _, turn, actions = checked_turn(session, wid, tid, actor, lock=True)
            if intent.work_kind == "task":
                if len(actions) != 1 or not isinstance(actions[0], TaskProposal):
                    intent.state = "skipped"
                    return True
                with session.begin_nested():
                    save_task(session, wid, actor, conversation, turn, actions[0])
                intent.state = "saved"
                return True
            if len(actions) != 1 or not isinstance(actions[0], RepairMissionProposal):
                intent.state = "skipped"
                return True
            if any(receipt.turn_id != tid for receipt in open_repairs(session, wid, conversation.id)):
                intent.state = "skipped"
                return True
            action = actions[0]
            project_id = named_repair_project(session, wid, context.messages[-1].content.split(CONTEXT_START, 1)[0])
            with session.begin_nested():
                mid = prepare_repair_action(session, wid, turn, action, 0, proposal_hash(turn, action, 0),
                                            project_id=project_id)
            if project_id and intent.start_after_scope:
                coordinate_after_scope(session, turn, mid, actor=actor, project_id=project_id,
                                       may_approve=saved_actor_can_approve(session, settings, wid, actor))
        except (HTTPException, ConversationContextError):
            intent.state = "blocked"
        else:
            intent.state = "saved"
        return True


async def run_assistant_repairs(factory, settings, stop):
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=2)
        except TimeoutError:
            try:
                for _ in range(10):
                    if stop.is_set() or not await asyncio.to_thread(process_one_repair, factory, settings):
                        break
            except SQLAlchemyError:
                LOG.warning("Assistant repair database operation unavailable")
