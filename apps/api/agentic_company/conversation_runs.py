"""Attach an authorized private turn to one already-reserved run.

This records domain linkage only. It does not authorize provider dispatch, infer
token limits, or turn a queued run into a completed answer.
"""
import json
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from agentic_company.conversation_context import reauthorize_and_build_context
from agentic_company.db import (ConversationRow, ConversationTurnRow, ModelBudgetReservationRow,
                         ModelRunRow)
from agentic_company.oidc import SecuritySettings
from agentic_company.model_budgets import reservation_matches


class ConversationRunLinkError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _id(value: str) -> str:
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ConversationRunLinkError("INVALID_ID") from None


def link_queued_run(session: Session, settings: SecuritySettings, actor_principal_id: str,
                    workspace_id: str, conversation_id: str, turn_id: str, run_id: str) -> ConversationTurnRow:
    """Link in the caller's transaction after independent cost and token gates.

    No external request may be made merely because this function returns. The
    dispatcher must separately reauthorize, validate cost and claim the run.
    """
    if session.new or session.dirty or session.deleted:
        raise ConversationRunLinkError("LINK_REQUIRES_CLEAN_SESSION")
    session.expire_all()
    turn_id, run_id = _id(turn_id), _id(run_id)
    turn = session.scalar(select(ConversationTurnRow).where(
        ConversationTurnRow.id == turn_id, ConversationTurnRow.workspace_id == workspace_id,
        ConversationTurnRow.conversation_id == conversation_id).with_for_update())
    if not turn:
        raise ConversationRunLinkError("TURN_NOT_FOUND")
    from agentic_company.conversation_compaction_models import ConversationCompactionRow
    if session.get(ConversationCompactionRow, turn.message_id) is not None:
        from agentic_company.chat_transcript import reauthorize_and_build_chat_transcript
        context = reauthorize_and_build_chat_transcript(session, settings, actor_principal_id,
                                                        workspace_id, conversation_id, turn.message_id)
    else:
        context = reauthorize_and_build_context(session, settings, actor_principal_id,
                                                 workspace_id, conversation_id, turn.message_id)
    conversation = session.get(ConversationRow, conversation_id)
    run = session.get(ModelRunRow, run_id)
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == workspace_id,
        ModelBudgetReservationRow.run_id == run_id))
    resume_parent = None
    already_linked = turn.run_id == run_id and turn.state == "queued"
    if turn.run_id is not None and not already_linked:
        resume_parent = session.get(ModelRunRow, turn.run_id)
        if (turn.state != "blocked" or turn.blocked_reason != "RUN_PAUSED" or
                not resume_parent or resume_parent.workspace_id != workspace_id or
                resume_parent.state != "paused" or run is None or
                run.resume_from_run_id != resume_parent.id or
                not run.resume_checkpoint_sha256 or
                turn.request_key != resume_parent.request_key or
                run.request_key == resume_parent.request_key):
            raise ConversationRunLinkError("TURN_NOT_RESUMABLE")
    elif not already_linked and (turn.state != "blocked" or turn.blocked_reason not in {
        "MODEL_EXECUTION_UNAVAILABLE", "AGENT_UNAVAILABLE", "AGENT_NOT_SELECTED",
    }):
        raise ConversationRunLinkError("TURN_NOT_ELIGIBLE")
    if (not conversation or conversation.agent_id is None or not run or run.workspace_id != workspace_id or
            run.agent_id != conversation.agent_id or run.state != "queued" or
            (resume_parent is None and run.request_key != turn.request_key) or
            not reservation_matches(run, reservation) or reservation.state != "reserved"):
        raise ConversationRunLinkError("RUN_NOT_ELIGIBLE")
    if getattr(context, "compaction_sha256", None) and run.context_sha256 != context.sha256:
        raise ConversationRunLinkError("CHAT_CONTEXT_CHANGED")
    if resume_parent and (
            run.config_snapshot_json != resume_parent.config_snapshot_json or
            run.price_revision_id != resume_parent.price_revision_id or
            run.capacity_revision_id != resume_parent.capacity_revision_id):
        raise ConversationRunLinkError("RESUME_REVIEW_REQUIRED")
    try:
        snapshot = json.loads(run.config_snapshot_json)
    except (TypeError, ValueError):
        raise ConversationRunLinkError("RUN_NOT_ELIGIBLE") from None
    if (not isinstance(snapshot, dict) or snapshot.get("workspace_id") != workspace_id or
            snapshot.get("agent_id") != conversation.agent_id or context.through_message_id != turn.message_id):
        raise ConversationRunLinkError("RUN_NOT_ELIGIBLE")
    if already_linked:
        return turn
    if resume_parent is None and turn.run_id is not None:
        raise ConversationRunLinkError("TURN_NOT_ELIGIBLE")
    turn.request_key = run.request_key
    turn.run_id = run_id
    turn.state = "queued"
    turn.blocked_reason = ""
    session.flush()
    return turn
