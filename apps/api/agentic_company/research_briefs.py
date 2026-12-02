"""Export a settled research answer with currently authorized exact quotations."""
import hashlib
import json

from fastapi import HTTPException
from sqlalchemy import select

from agentic_company.assistant_message_scope import CONTEXT_START
from agentic_company.chat_transcript import ChatTranscriptError, build_chat_transcript
from agentic_company.conversation_context import ConversationContextError
from agentic_company.db import ConversationMessageRow, ConversationRow, ModelBudgetReservationRow
from agentic_company.model_runs import ModelRunError
from agentic_company.project_scope import ProjectScopeError, validate_project_run
from agentic_company.run_references import checked_preview


CITATION_KEYS = ("kind", "source_id", "revision", "content_sha256", "start", "end")


def citations(turn, preview):
    try:
        recorded = json.loads(turn.response_evidence_json or "[]")
        if not isinstance(recorded, list) or not recorded or not preview:
            raise ValueError()
        selected = {tuple(item[key] for key in CITATION_KEYS): item
                    for item in preview["items"] if item["kind"] == "knowledge_quote"}
        return [selected[tuple(item[key] for key in CITATION_KEYS)] for item in recorded]
    except (KeyError, TypeError, ValueError):
        raise HTTPException(409, "The answer needs current Knowledge citations to export a research brief") from None


def research_brief_context(session, workspace_id, conversation_id, actor, turn, run):
    """Authorize the exact settled answer without generating an export."""
    conversation = session.get(ConversationRow, conversation_id, populate_existing=True)
    if (not conversation or conversation.workspace_id != workspace_id or
            conversation.owner_principal_id != actor or conversation.agent_id != run.agent_id or
            turn.workspace_id != workspace_id or turn.conversation_id != conversation_id or
            turn.run_id != run.id or run.workspace_id != workspace_id):
        raise HTTPException(404, "Research answer not found")
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == workspace_id, ModelBudgetReservationRow.run_id == run.id))
    if (turn.state != "completed" or run.state != "completed" or not reservation or reservation.state != "settled" or
            not turn.response_text or turn.grounding_state not in {"cited", "conflicting_sources"}):
        raise HTTPException(409, "A settled answer with Knowledge citations is required")
    try:
        scope = validate_project_run(session, workspace_id, run.id, conversation_id, actor)
        transcript = build_chat_transcript(session, workspace_id, conversation_id, actor, turn.message_id,
                                           allow_completed_turn=True)
        preview = checked_preview(session, workspace_id, actor, run.reference_claims_json,
            run.reference_preview_sha256, agent_id=run.agent_id, project_id=scope.project_id if scope else None)
        if transcript.sha256 != run.context_sha256:
            raise ModelRunError("CHAT_CONTEXT_CHANGED")
    except (ChatTranscriptError, ConversationContextError, ModelRunError, ProjectScopeError):
        raise HTTPException(409, "The Project or cited sources changed. Recheck the evidence before exporting.") from None
    sources = citations(turn, preview)
    message = session.get(ConversationMessageRow, turn.message_id)
    if (not message or message.workspace_id != workspace_id or message.conversation_id != conversation_id or
            message.author_principal_id != actor):
        raise HTTPException(409, "The recorded research question is unavailable")
    question = message.content.partition(CONTEXT_START)[0] if conversation.assistant_mode else message.content
    return question, sources


def research_brief(session, workspace_id, conversation_id, actor, turn, run):
    question, sources = research_brief_context(session, workspace_id, conversation_id, actor, turn, run)
    lines = ["# Research brief", "", f"Run `{run.id}`", "", "## Question", "", question, "", "## Answer", ""]
    if turn.grounding_state == "conflicting_sources":
        lines.extend(["**The model reported conflicting sources. Review the excerpts before relying on the answer.**", ""])
    lines.extend([turn.response_text, "", "## Recorded evidence", ""])
    for index, item in enumerate(sources, start=1):
        title = " ".join(item["title"].splitlines())
        lines.extend([f"### {index}. {title}", "", f"Source `{item['source_id']}` · revision {item['revision']} "
            f"· characters {item['start']}–{item['end']} · SHA-256 `{item['content_sha256']}`", "",
            *(f"> {line}" for line in item["text"].splitlines()), ""])
    markdown = "\n".join(lines)
    return {"filename": f"research-brief-{turn.id[:8]}.md", "markdown": markdown,
            "sha256": hashlib.sha256(markdown.encode()).hexdigest()}
