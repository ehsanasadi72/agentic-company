"""Bounded, private two-way chat history from recorded human and settled Agent turns."""
from dataclasses import dataclass, field
import hashlib
import json

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from agentic_company.conversation_context import build_conversation_context, reauthorize_and_build_context
from agentic_company.db import (ASSISTANT_PROJECT_CLARIFICATION, ConversationMessageRow, ConversationRow, ConversationTurnRow,
                         ModelBudgetReservationRow, ModelRunRow)
from agentic_company.model_runs import ModelRunError
from agentic_company.oidc import SecuritySettings
from agentic_company.project_scope import visible_project_scope
from agentic_company.run_references import checked_preview
from agentic_company.tool_invocation import completed_read_context_is_current

MAX_TRANSCRIPT_BYTES = 120_000


class ChatTranscriptError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ChatItem:
    role: str
    content: str = field(repr=False)


@dataclass(frozen=True)
class ChatTranscript:
    workspace_id: str
    conversation_id: str
    through_message_id: str
    user_count: int
    assistant_count: int
    omitted_assistant_count: int
    utf8_bytes: int
    sha256: str
    items: tuple[ChatItem, ...] = field(repr=False)

    def snapshot(self) -> dict:
        return {"workspace_id": self.workspace_id, "conversation_id": self.conversation_id,
                "through_message_id": self.through_message_id, "user_count": self.user_count,
                "assistant_count": self.assistant_count, "utf8_bytes": self.utf8_bytes,
                "sha256": self.sha256}


def _transcript_digest(workspace_id: str, conversation_id: str, through_message_id: str,
                       items: list[ChatItem]) -> str:
    canonical = json.dumps({"workspace_id": workspace_id, "conversation_id": conversation_id,
                            "through_message_id": through_message_id,
                            "items": [[item.role, item.content] for item in items]},
                           ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def build_chat_transcript(session: Session, workspace_id: str, conversation_id: str,
                          owner_principal_id: str, through_message_id: str, *, allow_completed_turn=False) -> ChatTranscript:
    """Include only responses with a completed run and settled budget reservation.

    An earlier unknown or queued turn blocks the next response; skipping one
    would make the model's view of the conversation differ from the user's.
    The caller must recheck current Workspace authority before calling this.
    """
    context = build_conversation_context(session, workspace_id, conversation_id,
                                         owner_principal_id, through_message_id)
    conversation = session.get(ConversationRow, conversation_id)
    project = visible_project_scope(session, workspace_id, conversation_id)
    project_id = project.project_id if project else None
    rows = session.execute(select(ConversationMessageRow.sequence, ConversationMessageRow.id.label("message_id"),
                                  ConversationTurnRow.state.label("turn_state"),
                                  ConversationTurnRow.response_text, ConversationTurnRow.blocked_reason,
                                  ConversationTurnRow.grounding_state,
                                  ConversationTurnRow.run_id,
                                  ModelRunRow.state.label("run_state"),
                                  ModelBudgetReservationRow.state.label("reservation_state"),
                                  ModelRunRow.context_sha256, ModelRunRow.reference_claims_json,
                                  ModelRunRow.reference_preview_sha256, ModelRunRow.tool_grant_id,
                                  ModelRunRow.usage_steps_json)
        .select_from(ConversationTurnRow)
        .join(ConversationMessageRow, ConversationTurnRow.message_id == ConversationMessageRow.id)
        .outerjoin(ModelRunRow, and_(ConversationTurnRow.run_id == ModelRunRow.id,
                                     ModelRunRow.workspace_id == workspace_id))
        .outerjoin(ModelBudgetReservationRow, and_(ModelBudgetReservationRow.run_id == ModelRunRow.id,
                                                   ModelBudgetReservationRow.workspace_id == workspace_id))
        .where(ConversationTurnRow.workspace_id == workspace_id,
               ConversationTurnRow.conversation_id == conversation_id,
               ConversationMessageRow.workspace_id == workspace_id,
               ConversationMessageRow.conversation_id == conversation_id,
               ConversationMessageRow.sequence <= context.through_sequence))
    turns = {row.sequence: row for row in rows}
    items: list[ChatItem] = []
    assistant_count = 0
    omitted_assistant_count = 0
    history_changed = False
    for message in context.messages:
        items.append(ChatItem("user", message.content))
        turn = turns.get(message.sequence)
        if not turn:
            continue
        state, response = turn.turn_state, turn.response_text
        if message.sequence == context.through_sequence:
            if state == "completed" and not allow_completed_turn:
                raise ChatTranscriptError("TURN_ALREADY_COMPLETED")
            continue
        if state in {"queued", "unknown"}:
            raise ChatTranscriptError("PRIOR_TURN_UNRESOLVED")
        if state == "blocked":
            continue
        if state == "completed" and not turn.run_id and turn.blocked_reason == ASSISTANT_PROJECT_CLARIFICATION:
            continue
        if (state == "completed" and turn.run_state == "completed" and turn.reservation_state == "settled"
                and response is None and turn.blocked_reason in {"REFERENCE_INVALID", "TOOL_SOURCE_INVALID", "PROJECT_SCOPE_INVALID"}):
            history_changed = True
            omitted_assistant_count += 1
            continue
        if (state != "completed" or not turn.run_id or turn.run_state != "completed" or
                turn.reservation_state != "settled" or
                type(response) is not str or not 1 <= len(response) <= 12000 or "\x00" in response):
            raise ChatTranscriptError("PRIOR_RESPONSE_UNVERIFIED")
        try:
            response.encode("utf-8")
        except UnicodeError:
            raise ChatTranscriptError("PRIOR_RESPONSE_UNVERIFIED") from None
        # A subsequent reply can be reused only if its Run was made from the
        # surviving prefix. This also lets a freshly rebuilt thread continue.
        if history_changed and turn.context_sha256 != _transcript_digest(
                workspace_id, conversation_id, turn.message_id, items):
            omitted_assistant_count += 1
            continue
        try:
            checked_preview(session, workspace_id, owner_principal_id,
                            turn.reference_claims_json, turn.reference_preview_sha256,
                            agent_id=conversation.agent_id, project_id=project_id)
        except ModelRunError:
            history_changed = True
            omitted_assistant_count += 1
            continue
        if turn.tool_grant_id and not completed_read_context_is_current(
                session, workspace_id, turn.run_id, turn.tool_grant_id, turn.usage_steps_json,
                project_id=project_id):
            history_changed = True
            omitted_assistant_count += 1
            continue
        if turn.grounding_state == "conflicting_sources":
            response = "The previous model reply reported conflicting references:\n" + response
        items.append(ChatItem("assistant", response))
        assistant_count += 1
    try:
        size = sum(len(item.content.encode("utf-8")) for item in items)
    except UnicodeError:
        raise ChatTranscriptError("TRANSCRIPT_INVALID") from None
    if size > MAX_TRANSCRIPT_BYTES:
        raise ChatTranscriptError("TRANSCRIPT_BYTE_LIMIT")
    return ChatTranscript(workspace_id=workspace_id, conversation_id=conversation_id,
                          through_message_id=through_message_id, user_count=context.message_count,
                          assistant_count=assistant_count, omitted_assistant_count=omitted_assistant_count,
                          utf8_bytes=size,
                          sha256=_transcript_digest(workspace_id, conversation_id, through_message_id, items),
                          items=tuple(items))


def reauthorize_and_build_chat_transcript(session: Session, settings: SecuritySettings,
                                           actor_principal_id: str, workspace_id: str,
                                           conversation_id: str, through_message_id: str) -> ChatTranscript:
    """Lock current membership before reading private two-way context."""
    reauthorize_and_build_context(session, settings, actor_principal_id,
                                  workspace_id, conversation_id, through_message_id)
    return build_chat_transcript(session, workspace_id, conversation_id,
                                 actor_principal_id, through_message_id)
