"""Read-only, bounded projections of existing, reauthorized context pins.

The existing transcript, reference, Skill and attachment pins remain the
authoritative admission record. This module never expands context, grants
access, sends a provider request or substitutes current inputs for historical
ones. A manifest is a description of inputs, not evidence that they were sent.
"""
import hashlib
import json

from fastapi import HTTPException


SCHEMA_VERSION = 1
MAX_MANIFEST_ITEMS = 18


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _message_digest(messages: list[dict]) -> str:
    return _sha256(json.dumps(messages, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":"), allow_nan=False).encode("utf-8"))


def reference_manifest_items(items: list[dict]) -> list[dict]:
    """Project only a successful preview, without its quote, title or note text."""
    result = []
    for number, item in enumerate(items, 1):
        content = item["text"].encode("utf-8")
        view = {
            "kind": item["kind"], "number": number,
            "object_id": item["source_id"] if item["kind"] == "knowledge_quote" else item["record_id"],
            "revision": item["revision"], "content_sha256": item["content_sha256"],
            "included_sha256": _sha256(content), "included_utf8_bytes": len(content),
            "purpose": "selected_reference", "availability": "current",
        }
        if item["kind"] == "knowledge_quote":
            view.update(start=item["start"], end=item["end"])
        result.append(view)
    return result


def reference_preview_manifest(workspace_id: str, items: list[dict], digest: str,
                               utf8_bytes: int) -> dict:
    return {
        "schema_version": SCHEMA_VERSION, "kind": "selected_reference_preview",
        "scope": {"workspace_id": workspace_id}, "state": "current",
        "reference_preview_sha256": digest, "preview_utf8_bytes": utf8_bytes,
        "items": reference_manifest_items(items),
        "model_context_granted": False,
    }


def _unavailable(kind: str, reason: str) -> dict:
    # Do not expose a failed pin's ID, digest, text, title or raw exception.
    return {"kind": kind, "availability": "unavailable", "reason": reason}


def _image_items(session, run, conversation, turn):
    from agentic_company.assistant_images import MAX_IMAGE_INPUT_BYTES, _manifest
    from agentic_company.db import ConversationMessageRow
    from agentic_company.managed_artifacts import IMAGE_MEDIA_TYPES, verified_content, visible_artifact
    from agentic_company.model_runs import ModelRunError

    if not conversation.assistant_mode or run.tool_grant_id or run.reference_claims_json:
        raise ModelRunError("ATTACHMENT_INVALID")
    message = session.get(ConversationMessageRow, turn.message_id, populate_existing=True)
    if (not message or message.workspace_id != run.workspace_id or
            message.conversation_id != conversation.id or
            message.author_principal_id != conversation.owner_principal_id):
        raise ModelRunError("ATTACHMENT_INVALID")
    digest, refs = _manifest(message.attachments_json)
    if digest != run.attachment_manifest_sha256:
        raise ModelRunError("ATTACHMENT_INVALID")
    # Verify existing byte identities, never return or encode image content.
    result, total = [], 0
    for ref in refs:
        artifact = visible_artifact(session, run.workspace_id, str(ref.artifact_id),
                                    conversation.owner_principal_id, owner_only=True)
        if (artifact.visibility != "private" or artifact.media_type not in IMAGE_MEDIA_TYPES or
                artifact.sha256 != ref.sha256 or not 1 <= artifact.size_bytes <= MAX_IMAGE_INPUT_BYTES):
            raise ModelRunError("ATTACHMENT_INVALID")
        total += artifact.size_bytes
        if total > MAX_IMAGE_INPUT_BYTES:
            raise ModelRunError("ATTACHMENT_INVALID")
        verified_content(artifact)
        result.append({
            "kind": "image", "object_id": artifact.id, "content_sha256": artifact.sha256,
            "included_utf8_bytes": None, "included_bytes": artifact.size_bytes,
            "media_type": artifact.media_type, "purpose": "current_message_image",
            "availability": "current",
        })
    return result


def admitted_context_manifest(session, workspace_id: str, turn, run, actor: str) -> dict:
    """Describe the first call's admitted pins using current owner/Project access.

    Invoke from the already Workspace-authorized owner-only inspection route.
    Never use a manifest as an execution token. The live admission/dispatch
    functions retain their exact authorization, token and send boundaries.
    """
    from agentic_company.chat_dispatch import frame_chat_text_messages
    from agentic_company.chat_transcript import ChatTranscriptError, build_chat_transcript
    from agentic_company.conversation_context import ConversationContextError
    from agentic_company.db import AgentProfileRow, ConversationRow
    from agentic_company.model_run_calls import MAX_MODEL_CALLS, run_call_limit
    from agentic_company.model_runs import ModelRunError
    from agentic_company.project_scope import ProjectScopeError, validate_project_run
    from agentic_company.run_references import checked_preview, selected_messages
    from agentic_company.runtime_prompt_skills import checked_run_prompt_skills

    result = {
        "schema_version": SCHEMA_VERSION, "kind": "admitted_initial_context",
        "state": "unavailable", "scope": {}, "items": [], "exclusions": [],
        "model_context_granted": False,
        "subsequent_tool_context": "not_recorded",
    }
    if turn.workspace_id != workspace_id or run.workspace_id != workspace_id or turn.run_id != run.id:
        return result
    conversation = session.get(ConversationRow, turn.conversation_id, populate_existing=True)
    if (not conversation or conversation.workspace_id != workspace_id or
            conversation.owner_principal_id != actor or conversation.agent_id != run.agent_id):
        return result
    try:
        project = validate_project_run(session, workspace_id, run.id, conversation.id, actor)
    except ProjectScopeError:
        result["exclusions"].append(_unavailable("context", "PROJECT_SCOPE_UNAVAILABLE"))
        return result
    agent = session.get(AgentProfileRow, run.agent_id, populate_existing=True)
    if not agent or agent.workspace_id != workspace_id or not agent.enabled:
        result["exclusions"].append(_unavailable("context", "AGENT_UNAVAILABLE"))
        return result

    project_id = project.project_id if project else None
    result["scope"] = {"workspace_id": workspace_id, "conversation_id": conversation.id,
                       "turn_id": turn.id, "run_id": run.id, "agent_id": run.agent_id,
                       "project_id": project_id}
    result["current_knowledge_policy_revision"] = agent.knowledge_policy_revision
    if not run.context_sha256:
        result["state"] = "not_recorded"
        result["exclusions"].append({"kind": "history", "availability": "not_recorded"})
        return result
    call_limit = run_call_limit(run)
    per_call_input = None
    if (type(call_limit) is int and 1 <= call_limit <= MAX_MODEL_CALLS and
            type(run.input_token_bound) is int and run.input_token_bound > 0 and
            run.input_token_bound % call_limit == 0):
        per_call_input = run.input_token_bound // call_limit
    result["budget"] = {
        "declared_total_input_token_bound": run.input_token_bound,
        "declared_total_output_token_bound": run.output_token_bound,
        "model_call_limit": call_limit,
        "declared_initial_input_token_bound": per_call_input,
        "provider_token_count_verified": False,
    }

    transcript = preview = skills = None
    try:
        current = build_chat_transcript(session, workspace_id, conversation.id, actor,
                                        turn.message_id, allow_completed_turn=True)
        if current.sha256 != run.context_sha256:
            raise ModelRunError("CHAT_CONTEXT_CHANGED")
        transcript = current
        result["items"].append({
            "kind": "history", "object_id": conversation.id,
            "through_message_id": current.through_message_id,
            "content_sha256": current.sha256,
            "included_utf8_bytes": current.utf8_bytes,
            "user_message_count": current.user_count,
            "assistant_message_count": current.assistant_count,
            "purpose": "conversation_history", "availability": "current",
            **({"compaction_sha256": current.compaction_sha256} if current.compaction_sha256 else {}),
        })
        if current.omitted_assistant_count:
            result["exclusions"].append({"kind": "history", "availability": "excluded",
                                         "reason": "PRIOR_RESPONSE_UNAVAILABLE",
                                         "count": current.omitted_assistant_count})
    except (ModelRunError, ChatTranscriptError, ConversationContextError, ProjectScopeError):
        result["exclusions"].append(_unavailable("history", "HISTORY_CHANGED_OR_UNAVAILABLE"))
    try:
        preview = checked_preview(session, workspace_id, actor, run.reference_claims_json,
                                  run.reference_preview_sha256, agent_id=run.agent_id,
                                  project_id=project_id)
        if preview is not None:
            result["items"].extend(reference_manifest_items(preview["items"]))
            result["reference_preview_sha256"] = preview["sha256"]
    except ModelRunError:
        result["exclusions"].append(_unavailable("references", "REFERENCES_CHANGED_OR_UNAVAILABLE"))
    try:
        skills = checked_run_prompt_skills(session, run)
        for revision, _, generation in skills.revisions:
            result["items"].append({
                "kind": "skill", "object_id": revision.id, "revision": revision.version,
                "generation": generation, "content_sha256": revision.content_sha256,
                "purpose": skills.scope, "availability": "current",
            })
    except ModelRunError:
        result["exclusions"].append(_unavailable("skills", "SKILLS_CHANGED_OR_UNAVAILABLE"))
    if run.attachment_manifest_sha256 is not None:
        try:
            result["items"].extend(_image_items(session, run, conversation, turn))
            result["attachment_manifest_sha256"] = run.attachment_manifest_sha256
        except (HTTPException, ModelRunError):
            result["exclusions"].append(_unavailable("images", "ATTACHMENTS_CHANGED_OR_UNAVAILABLE"))

    incomplete = any(item["availability"] == "unavailable" for item in result["exclusions"])
    if not incomplete and transcript is not None and skills is not None and per_call_input is not None:
        try:
            # The worker adds image bytes after the common text framing.
            messages = selected_messages(transcript, preview, run.input_token_bound)
            messages = frame_chat_text_messages(session, run, messages, per_call_input,
                                                project_id=project_id, skills=skills)
            result["initial_text_messages_sha256"] = _message_digest(messages)
        except (ModelRunError, ValueError, UnicodeError):
            incomplete = True
            result["exclusions"].append(_unavailable("context", "CONTEXT_BUDGET_OR_INTEGRITY_UNAVAILABLE"))
    elif per_call_input is None:
        incomplete = True
        result["exclusions"].append(_unavailable("context", "TOKEN_BOUND_UNAVAILABLE"))
    if len(result["items"]) > MAX_MANIFEST_ITEMS:
        result["items"] = []
        result["exclusions"] = [_unavailable("context", "CONTEXT_MANIFEST_LIMIT")]
        return result
    result["state"] = "partial" if incomplete else "current"
    return result
