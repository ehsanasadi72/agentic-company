"""Atomically reserve a priced run and bind it to one private response turn."""
import json
from sqlalchemy import select
from uuid import NAMESPACE_URL, uuid4, uuid5
from sqlalchemy.orm import Session

from agentic_company.chat_transcript import ChatTranscript, reauthorize_and_build_chat_transcript
from agentic_company.context_preview import ContextSelection
from agentic_company.conversation_runs import link_queued_run
from agentic_company.db import (AgentProfileRow, AssistantRepairIntentRow, ConversationMessageRow, ConversationRow,
                                ConversationTurnRow, ModelCapacityRevisionRow, ModelRunRow)
from agentic_company.agent_test_policy import AGENT_TEST_PROMPT, AGENT_TEST_MAX_OUTPUT_TOKENS
from agentic_company.model_budgets import lock_workspace_budget
from agentic_company.model_capacity import confirmed_capacity
from agentic_company.model_prices import confirmed_price
from agentic_company.model_run_calls import run_call_limit
from agentic_company.model_runs import ModelRunError, claim_model_dispatch, prepare_priced_model_run
from agentic_company.model_runtime_config import ModelRuntimeConfig, resolve_agent_model
from agentic_company.oidc import SecuritySettings
from agentic_company.run_references import checked_preview, pin_selected_references, selected_messages
from agentic_company.runtime_prompt_skills import prompt_skills_for_agent
from agentic_company.chat_tool_grant import admitted_call_limit, require_active_chat_grant
from agentic_company.chat_admission import MAX_REQUEST_OUTPUT_TOKENS
from agentic_company.project_scope import validate_project_conversation, validate_project_run
from agentic_company.run_capabilities import resolve_turn_capabilities, validate_pinned_capabilities
from agentic_company.native_work_policy import checked_native_work_policy, make_native_work_policy
from agentic_company.harness_profiles import HarnessName
from agentic_company.native_continuations import (ResumeBoundaryError, build_resume_checkpoint,
                                                   resume_context_message, same_resume_budget, verify_resume_boundary)

def assistant_followup_matches(session: Session, turn: ConversationTurnRow,
                               followup: tuple[str, bool] | None) -> bool:
    intent = session.get(AssistantRepairIntentRow, turn.id)
    if intent is None:
        return followup is None
    return (intent.workspace_id == turn.workspace_id and
            followup == (intent.work_kind, intent.start_after_scope))


def prepare_linked_chat_run(session: Session, settings: SecuritySettings,
                            actor_principal_id: str, workspace_id: str,
                            conversation_id: str, turn_id: str,
                            input_token_upper_bound: int,
                            output_token_upper_bound: int,
                            capacity_revision_id: str | None = None,
                            selected_references: ContextSelection | None = None,
                            tool_grant_id: str | None = None,
                            attachment_manifest_sha256: str | None = None,
                            skill_scope: str = "conversation",
                            tool_grant_ids: tuple[str, ...] | None = None,
                            expected_capability_sha256: str | None = None,
                            expected_native_quote_sha256: str | None = None,
                            selection_preset: str = "default",
                            harness_name: HarnessName | None = None,
                            assistant_followup: tuple[str, bool] | None = None) -> tuple[ModelRunRow, ChatTranscript]:
    """One transaction owns membership, transcript, price, reservation and link.

    The caller must prove the token bounds. This function is not an API endpoint,
    does not count model tokens, and must not trigger provider dispatch by itself.
    """
    if session.new or session.dirty or session.deleted:
        raise ModelRunError("PREPARE_REQUIRES_CLEAN_SESSION")
    session.expire_all()
    # The budget row is the serialization point shared with claim/cancel/settle.
    # Take it before the turn and membership locks to avoid an inverse lock order.
    budget = lock_workspace_budget(session, workspace_id)
    if not budget:
        raise ModelRunError("BUDGET_NOT_CONFIGURED")
    turn = session.scalar(select(ConversationTurnRow).where(
        ConversationTurnRow.id == turn_id,
        ConversationTurnRow.workspace_id == workspace_id,
        ConversationTurnRow.conversation_id == conversation_id).with_for_update())
    conversation = session.get(ConversationRow, conversation_id)
    if (not turn or not conversation or conversation.workspace_id != workspace_id or
            conversation.owner_principal_id != actor_principal_id or not conversation.agent_id or
            turn.state not in {"blocked", "queued"}):
        raise ModelRunError("CHAT_TURN_NOT_ELIGIBLE")
    from agentic_company.task_native_admission import task_native_conversation_bound
    if task_native_conversation_bound(session, workspace_id, conversation_id):
        raise ModelRunError("TASK_NATIVE_CHANGED")
    if assistant_followup is not None and not conversation.assistant_mode:
        raise ModelRunError("ASSISTANT_FOLLOWUP_CONFLICT")
    if conversation.test_agent_version is not None:
        profile = session.get(AgentProfileRow, conversation.agent_id, populate_existing=True)
        message = session.get(ConversationMessageRow, turn.message_id)
        if (not profile or profile.workspace_id != workspace_id or not profile.enabled or
                profile.version != conversation.test_agent_version or conversation.assistant_mode or
                not message or message.sequence != 1 or message.content != AGENT_TEST_PROMPT or
                message.attachments_json or turn.run_id or selected_references is not None or
                tool_grant_id or tool_grant_ids is not None or attachment_manifest_sha256 or
                output_token_upper_bound > AGENT_TEST_MAX_OUTPUT_TOKENS or selection_preset != "default"):
            raise ModelRunError("AGENT_TEST_SCOPE_CHANGED")
    transcript = reauthorize_and_build_chat_transcript(session, settings, actor_principal_id,
        workspace_id, conversation_id, turn.message_id)
    grant = None
    capabilities = None
    if harness_name is not None and tool_grant_ids is None:
        raise ModelRunError("HARNESS_PROFILE_INVALID")
    if tool_grant_ids is not None:
        if (not tool_grant_ids or tool_grant_id or selected_references is not None
                or attachment_manifest_sha256 is not None):
            raise ModelRunError("TOOL_BUNDLE_INVALID")
        capabilities = resolve_turn_capabilities(session, turn, workspace_id, conversation.agent_id,
                                                 conversation_id, actor_principal_id, tool_grant_ids,
                                                 harness_name=harness_name)
        if capabilities.sha256 != expected_capability_sha256 or not expected_native_quote_sha256:
            raise ModelRunError("TOOL_BUNDLE_CHANGED")
        # Retain the legacy marker for accounting and the existing call fence.
        tool_grant_id = str(capabilities.capabilities[0].grant_id)
    if tool_grant_id is not None:
        if selected_references is not None:
            raise ModelRunError("TOOL_AND_REFERENCES_UNSUPPORTED")
        grant = require_active_chat_grant(session, workspace_id, conversation.agent_id, tool_grant_id,
                                          allow_exhausted=bool(capabilities and capabilities.resume_checkpoint_sha256))
    scope, member = validate_project_conversation(session, workspace_id, conversation_id, actor_principal_id,
                                                  grant=grant)
    if conversation.test_agent_version is not None and scope is not None:
        raise ModelRunError("AGENT_TEST_SCOPE_CHANGED")
    previous = session.scalar(select(ModelRunRow).where(
        ModelRunRow.workspace_id == workspace_id, ModelRunRow.request_key == turn.request_key))
    resume_parent = None
    resume_checkpoint_sha256 = None
    request_key = turn.request_key
    already_queued = previous is not None and previous.id == turn.run_id and previous.state == turn.state == "queued"
    if previous is not None and (already_queued or assistant_followup is not None):
        if not assistant_followup_matches(session, turn, assistant_followup):
            raise ModelRunError("ASSISTANT_FOLLOWUP_CONFLICT")
    if previous is not None and not already_queued:
        if (previous.state != "paused" or turn.run_id != previous.id or
                turn.state != "blocked" or turn.blocked_reason != "RUN_PAUSED"):
            raise ModelRunError("REQUEST_ALREADY_SETTLED")
        try:
            checkpoint = build_resume_checkpoint(session, previous, project_id=scope.project_id if scope else None)
        except ResumeBoundaryError:
            raise ModelRunError("RESUME_REVIEW_REQUIRED") from None
        resume_parent = previous
        resume_checkpoint_sha256 = checkpoint.sha256
        request_key = (str(uuid5(NAMESPACE_URL, f"native-resume:{previous.id}:{checkpoint.sha256}"))
                       if capabilities is not None and capabilities.resume_checkpoint_sha256 else str(uuid4()))
    call_limit = capabilities.model_call_limit if capabilities is not None else (
        run_call_limit(previous) if previous else admitted_call_limit(grant))
    prior_policy = checked_native_work_policy(previous) if previous else None
    if previous:
        if (prior_policy is None) != (capabilities is None):
            raise ModelRunError("RESUME_REVIEW_REQUIRED" if resume_parent else "REQUEST_CONFLICT")
        if prior_policy is not None:
            if prior_policy.manifest.harness_profile != capabilities.harness_profile:
                raise ModelRunError("RESUME_REVIEW_REQUIRED" if resume_parent else "REQUEST_CONFLICT")
            parent_pins = sorted(
                (str(pin.grant_id), pin.tool_key, pin.grant_version, str(pin.expires_at))
                for pin in prior_policy.manifest.capabilities
            )
            current_pins = sorted(
                (str(pin.grant_id), pin.tool_key, pin.grant_version, str(pin.expires_at))
                for pin in capabilities.capabilities
            )
            if resume_parent:
                if parent_pins != current_pins:
                    raise ModelRunError("RESUME_REVIEW_REQUIRED")
            elif (prior_policy.manifest.sha256 != capabilities.sha256 or
                  prior_policy.quote_sha256 != expected_native_quote_sha256):
                raise ModelRunError("REQUEST_CONFLICT")
    skills = prompt_skills_for_agent(session, workspace_id, conversation.agent_id, skill_scope)
    if previous and (previous.context_sha256 != transcript.sha256 or
                     previous.attachment_manifest_sha256 != attachment_manifest_sha256 or
                     previous.capacity_revision_id != capacity_revision_id or
                     previous.tool_grant_id != tool_grant_id or
                     previous.prompt_skill_pins_json != (
                         skills.pin if skills.revisions or skill_scope == "planning" else None)):
        raise ModelRunError("RESUME_REVIEW_REQUIRED" if resume_parent else "REQUEST_CONFLICT")
    run = prepare_priced_model_run(session, workspace_id, request_key,
        conversation.agent_id, input_token_upper_bound, output_token_upper_bound,
        steps=call_limit,
        project_binding=(scope.conversation_id, member.version) if scope else None,
        selection_preset=selection_preset)
    if already_queued:
        pin_selected_references(session, run, workspace_id, actor_principal_id, selected_references,
                                transcript, input_token_upper_bound, is_new_run=False,
                                project_id=scope.project_id if scope else None)
        link_queued_run(session, settings, actor_principal_id, workspace_id,
                        conversation_id, turn_id, run.id)
        return run, transcript
    if conversation.test_agent_version is not None and json.loads(run.config_snapshot_json).get("agent_version") != conversation.test_agent_version:
        raise ModelRunError("AGENT_TEST_SCOPE_CHANGED")
    run.capacity_revision_id = capacity_revision_id
    run.tool_grant_id = tool_grant_id
    run.context_sha256 = transcript.sha256
    run.attachment_manifest_sha256 = attachment_manifest_sha256
    if resume_parent:
        if (run.config_snapshot_json != resume_parent.config_snapshot_json or
                run.price_revision_id != resume_parent.price_revision_id or
                run.capacity_revision_id != resume_parent.capacity_revision_id or
                not same_resume_budget(resume_parent, run,
                    reduced=bool(capabilities and capabilities.resume_checkpoint_sha256))):
            raise ModelRunError("RESUME_REVIEW_REQUIRED")
        run.prompt_skill_pins_json = resume_parent.prompt_skill_pins_json
    elif skills.revisions or skill_scope == "planning":
        run.prompt_skill_pins_json = skills.pin
    messages = pin_selected_references(session, run, workspace_id, actor_principal_id,
        selected_references, transcript, input_token_upper_bound, is_new_run=True,
        project_id=scope.project_id if scope else None)
    if resume_parent and (
            run.reference_claims_json != resume_parent.reference_claims_json or
            run.reference_preview_sha256 != resume_parent.reference_preview_sha256):
        raise ModelRunError("RESUME_REVIEW_REQUIRED")
    skills.messages(messages, input_token_upper_bound // call_limit)
    if capabilities is not None:
        policy = make_native_work_policy(run, turn, capabilities)
        if policy.quote_sha256 != expected_native_quote_sha256:
            raise ModelRunError("NATIVE_POLICY_QUOTE_CHANGED")
        if resume_parent and prior_policy is not None:
            parent_pins = sorted(
                (str(pin.grant_id), pin.tool_key, pin.grant_version, str(pin.expires_at))
                for pin in prior_policy.manifest.capabilities
            )
            current_pins = sorted(
                (str(pin.grant_id), pin.tool_key, pin.grant_version, str(pin.expires_at))
                for pin in policy.manifest.capabilities
            )
            if parent_pins != current_pins:
                raise ModelRunError("RESUME_REVIEW_REQUIRED")
        run.native_policy_json = policy.canonical_json()
        run.native_policy_sha256 = policy.sha256
    if resume_parent is not None:
        run.resume_from_run_id = resume_parent.id
        run.resume_checkpoint_sha256 = resume_checkpoint_sha256
        try:
            resume_context_message(session, run, project_id=scope.project_id if scope else None,
                                   allow_pending_link=True)
        except ResumeBoundaryError:
            raise ModelRunError("RESUME_REVIEW_REQUIRED") from None
    from agentic_company.config_run_pins import record_admission_pin
    record_admission_pin(session, run, skills)
    # The native link owner requires a clean session; immutable provenance
    # must be flushed in this same transaction, not committed separately.
    session.flush()
    link_queued_run(session, settings, actor_principal_id, workspace_id,
                    conversation_id, turn_id, run.id)
    if previous is None and assistant_followup is not None:
        work_kind, start_after_scope = assistant_followup
        session.add(AssistantRepairIntentRow(turn_id=turn_id, workspace_id=workspace_id,
                                             work_kind=work_kind, start_after_scope=start_after_scope))
    session.flush()
    return run, transcript


def claim_linked_chat_dispatch(session: Session, settings: SecuritySettings,
                               workspace_id: str, run_id: str
                               ) -> tuple[bool, ChatTranscript | None, ModelRuntimeConfig | None]:
    """Recheck private context and authority before claiming a single dispatch.

    The caller must commit the claim before sending. No provider call or token
    counting occurs here; an unproven token bound must never reach this function.
    """
    if session.new or session.dirty or session.deleted:
        raise ModelRunError("CLAIM_REQUIRES_CLEAN_SESSION")
    session.expire_all()
    budget = lock_workspace_budget(session, workspace_id)
    if not budget:
        raise ModelRunError("RESERVATION_UNAVAILABLE")
    run = session.scalar(select(ModelRunRow).where(
        ModelRunRow.id == run_id, ModelRunRow.workspace_id == workspace_id))
    if not run:
        raise ModelRunError("RUN_NOT_FOUND")
    if run.state != "queued":
        return False, None, None
    turn = session.scalar(select(ConversationTurnRow).where(
        ConversationTurnRow.run_id == run_id,
        ConversationTurnRow.workspace_id == workspace_id).with_for_update())
    if not turn or turn.state != "queued" or not run.context_sha256:
        raise ModelRunError("CHAT_RUN_NOT_READY")
    conversation = session.get(ConversationRow, turn.conversation_id)
    if not conversation or conversation.workspace_id != workspace_id or conversation.agent_id != run.agent_id:
        raise ModelRunError("CHAT_RUN_NOT_READY")
    transcript = reauthorize_and_build_chat_transcript(session, settings,
        conversation.owner_principal_id, workspace_id, conversation.id, turn.message_id)
    # Membership reauthorization expires objects; refresh the run under the same
    # budget lock before comparing its immutable preparation snapshot.
    session.refresh(run, with_for_update=True)
    if run.state != "queued":
        return False, None, None
    if conversation.test_agent_version is not None:
        profile = session.get(AgentProfileRow, conversation.agent_id, populate_existing=True)
        if (not profile or not profile.enabled or profile.version != conversation.test_agent_version or
                json.loads(run.config_snapshot_json).get("agent_version") != conversation.test_agent_version or
                run.tool_grant_id or run.reference_claims_json or run.attachment_manifest_sha256 or
                run.output_token_bound is None or run.output_token_bound > AGENT_TEST_MAX_OUTPUT_TOKENS or
                run.resume_from_run_id):
            raise ModelRunError("AGENT_TEST_SCOPE_CHANGED")
    if transcript.sha256 != run.context_sha256:
        raise ModelRunError("CHAT_CONTEXT_CHANGED")
    from agentic_company.routine_admission import require_routine_run_current
    require_routine_run_current(session, settings, run, turn, conversation)
    from agentic_company.task_native_admission import require_task_native_run_current
    require_task_native_run_current(session, settings, run, turn, conversation)
    try:
        policy = checked_native_work_policy(run, turn=turn, require_current=True)
        if policy is not None:
            validate_pinned_capabilities(session, run, policy.manifest, require_initial=True)
            scope = validate_project_run(session, workspace_id, run_id, conversation.id, conversation.owner_principal_id)
        else:
            grant = require_active_chat_grant(session, workspace_id, run.agent_id, run.tool_grant_id) if run.tool_grant_id else None
            scope = validate_project_run(session, workspace_id, run_id, conversation.id, conversation.owner_principal_id,
                                         grant=grant)
        if run.resume_from_run_id:
            verify_resume_boundary(session, run, project_id=scope.project_id if scope else None)
    except ResumeBoundaryError:
        raise ModelRunError("RESUME_REVIEW_REQUIRED") from None
    except ModelRunError:
        if run.resume_from_run_id:
            raise ModelRunError("RESUME_REVIEW_REQUIRED") from None
        raise
    preview = checked_preview(session, workspace_id, conversation.owner_principal_id,
        run.reference_claims_json, run.reference_preview_sha256, agent_id=run.agent_id,
        project_id=scope.project_id if scope else None)
    if preview is not None:
        selected_messages(transcript, preview, run.input_token_bound or 0)
    if not claim_model_dispatch(session, workspace_id, run_id, track_calls=True):
        return False, None, None
    try:
        selection_preset = json.loads(run.config_snapshot_json).get("selection_preset", "default")
    except (TypeError, ValueError):
        raise ModelRunError("RUN_CONFIG_CHANGED") from None
    config = resolve_agent_model(session, workspace_id, run.agent_id, selection_preset=selection_preset)
    current_price = confirmed_price(session, workspace_id, config.profile_id)
    if not current_price or current_price.id != run.price_revision_id:
        raise ModelRunError("PRICE_CHANGED")
    if run.capacity_revision_id is not None:
        capacity = session.get(ModelCapacityRevisionRow, run.capacity_revision_id)
        current = confirmed_capacity(session, workspace_id, config.profile_id)
        if (not capacity or not current or capacity.id != current.id or
                capacity.workspace_id != workspace_id or capacity.connection_id != config.connection_id or
                run.input_token_bound != capacity.context_tokens * run_call_limit(run) or
                run.output_token_bound is None or run.output_token_bound % run_call_limit(run) or
                not 1 <= run.output_token_bound <= min(MAX_REQUEST_OUTPUT_TOKENS, capacity.output_tokens) * run_call_limit(run)):
            raise ModelRunError("CAPACITY_CHANGED")
    return True, transcript, config
