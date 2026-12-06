"""Explicit user-confirmed admission of one saved private turn to the model queue."""
import json
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import sessionmaker

from agentic_company.assistant_images import DEFAULT_IMAGE_OUTPUT_TOKENS, quote_assistant_images
from agentic_company.chat_admission import MAX_CHAT_OUTPUT_TOKENS, MAX_REQUEST_OUTPUT_TOKENS, admission_for_agent
from agentic_company.chat_run_preparation import assistant_followup_matches, prepare_linked_chat_run
from agentic_company.chat_transcript import ChatTranscriptError
from agentic_company.conversation_context import ConversationContextError
from agentic_company.conversation_runs import ConversationRunLinkError
from agentic_company.conversation_turns import view
from agentic_company.conversations import principal
from agentic_company.context_preview import ContextSelection
from agentic_company.db import ConversationRow, ConversationTurnRow, ModelCapacityRevisionRow, ModelPriceRevisionRow, ModelRunRow
from agentic_company.mission_coordination import can_approve_repair
from agentic_company.model_budgets import ModelBudgetError, lock_workspace_budget
from agentic_company.model_budget_units import BudgetUnit, budget_unit
from agentic_company.model_run_calls import run_call_limit
from agentic_company.model_runs import ModelRunError
from agentic_company.model_runtime_config import ModelResolutionError
from agentic_company.run_references import canonical_claims
from agentic_company.project_scope import ProjectScopeError, visible_project_scope
from agentic_company.skill_improvements import check_improvement_admission
from agentic_company.run_capabilities import MAX_CAPABILITIES, resolve_turn_capabilities
from agentic_company.native_work_policy import checked_native_work_policy
from agentic_company.harness_profiles import HarnessName


class StartTurnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_capacity_revision: int = Field(ge=1)
    expected_price_revision: int = Field(ge=1)
    model_preset: Literal["default", "economy", "balanced", "vision", "tool_use", "structured_output"] = "default"
    expected_model_preset_version: int = Field(default=0, ge=0)
    confirm_max_reservation_microusd: int | None = Field(default=None, ge=1)
    confirm_max_reservation_microcredits: int | None = Field(default=None, ge=1)
    output_tokens: int | None = Field(default=None, ge=1, le=MAX_REQUEST_OUTPUT_TOKENS)
    expected_context_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    confirm_image_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    selected_references: ContextSelection | None = None
    confirm_reference_send: bool = False
    tool_grant_id: str | None = Field(default=None,
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    tool_grant_ids: list[str] | None = Field(default=None, min_length=1, max_length=MAX_CAPABILITIES)
    harness_profile: HarnessName | None = None
    expected_capability_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    expected_native_quote_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    confirm_workspace_read: bool = False
    prepare_repair_plan: bool = False
    save_proposed_task: bool = False
    start_repair_after_scope: bool = False

    @model_validator(mode="after")
    def explicit_reference_consent(self):
        if (self.confirm_max_reservation_microusd is None) == (self.confirm_max_reservation_microcredits is None):
            raise ValueError("Confirm the maximum reservation in one currency")
        if (self.selected_references is None) != (not self.confirm_reference_send):
            raise ValueError("Reference send confirmation must match the selection")
        bundle = self.tool_grant_ids is not None
        has_tools = self.tool_grant_id is not None or bundle
        if self.harness_profile is not None and not bundle:
            raise ValueError("A harness profile requires an explicitly quoted capability bundle")
        if bundle:
            if (self.tool_grant_id or not self.expected_capability_sha256 or
                    not self.expected_context_sha256 or not self.expected_native_quote_sha256):
                raise ValueError("Confirm the exact quoted capability bundle and conversation context")
            try:
                ids = [str(UUID(item)) for item in self.tool_grant_ids]
            except (TypeError, ValueError, AttributeError):
                raise ValueError("Invalid grant ID") from None
            if len(set(ids)) != len(ids):
                raise ValueError("Duplicate grant")
            self.tool_grant_ids = ids
        elif self.expected_capability_sha256 is not None or self.expected_native_quote_sha256 is not None:
            raise ValueError("Capability quote requires a bundle")
        if has_tools != self.confirm_workspace_read:
            raise ValueError("Tool read confirmation must match the selected grants")
        if has_tools and self.selected_references is not None:
            raise ValueError("Select either references or read tool grants")
        if self.confirm_image_manifest_sha256 and (has_tools or self.selected_references is not None
                                                   or not self.expected_context_sha256):
            raise ValueError("Confirm the image request with its quoted conversation context")
        if self.start_repair_after_scope and not self.prepare_repair_plan:
            raise ValueError("Confirm automatic repair preparation before authorizing work")
        if self.save_proposed_task and self.prepare_repair_plan:
            raise ValueError("Choose one kind of Assistant follow-up work")
        return self

    @property
    def unit(self) -> BudgetUnit:
        return budget_unit(self.confirm_max_reservation_microcredits)

    @property
    def confirmed_amount(self) -> int:
        return (self.confirm_max_reservation_microcredits if self.confirm_max_reservation_microcredits is not None
                else self.confirm_max_reservation_microusd)


def register_conversation_start_routes(app: FastAPI, factory: sessionmaker):
    route = "/api/workspaces/{workspace_id}/conversations/{conversation_id}/turns/{turn_id}/start"

    @app.post(route, status_code=202)
    def start_turn(workspace_id: str, conversation_id: UUID, turn_id: UUID,
                   payload: StartTurnRequest, request: Request):
        actor = principal(request)
        cid, tid = str(conversation_id), str(turn_id)
        with factory.begin() as session:
            conversation = session.get(ConversationRow, cid)
            turn = session.get(ConversationTurnRow, tid)
            if (not conversation or conversation.workspace_id != workspace_id or
                    conversation.owner_principal_id != actor or not turn or
                    turn.workspace_id != workspace_id or turn.conversation_id != cid):
                raise HTTPException(404, "Conversation turn not found")
            # Both first admission and continuation must share the reservation
            # serialization point. Read the Turn again *after* obtaining it;
            # otherwise two requests can prepare the same model request key.
            try:
                budget = lock_workspace_budget(session, workspace_id)
                if not budget:
                    raise HTTPException(409, "Model budget is unavailable")
                session.refresh(turn, with_for_update=True)
                session.refresh(conversation)
            except OperationalError as error:
                if session.get_bind().dialect.name == "sqlite" and (
                        getattr(error.orig, "sqlite_errorcode", 0) & 255) in {5, 6}:
                    raise HTTPException(409, "Run admission is busy; repeat the same request") from None
                raise
            if (turn.workspace_id != workspace_id or turn.conversation_id != cid or
                    conversation.workspace_id != workspace_id or conversation.owner_principal_id != actor):
                raise HTTPException(404, "Conversation turn not found")
            from agentic_company.task_native_admission import task_native_conversation_bound
            if task_native_conversation_bound(session, workspace_id, cid):
                raise HTTPException(409, "Task-bound Runs require the native Task admission path")
            from agentic_company.routine_admission import routine_turn_bound
            if routine_turn_bound(session, workspace_id, tid):
                raise HTTPException(409, "Routine occurrences cannot be replayed or resumed as ordinary chat turns")
            if conversation.test_agent_version is not None:
                if (payload.output_tokens is None or payload.output_tokens > 256 or not payload.expected_context_sha256 or
                        payload.model_preset != "default" or payload.selected_references or payload.tool_grant_id or
                        payload.tool_grant_ids or payload.confirm_image_manifest_sha256 or payload.prepare_repair_plan or
                        payload.save_proposed_task or payload.start_repair_after_scope or
                        turn.blocked_reason == "RUN_PAUSED"):
                    raise HTTPException(409, "Agent test requires one bounded quoted response without tools or references")
            work_kind = "repair" if payload.prepare_repair_plan else "task" if payload.save_proposed_task else None
            assistant_followup = (work_kind, payload.start_repair_after_scope) if work_kind else None
            if work_kind and (not conversation.assistant_mode or not payload.expected_context_sha256
                    or payload.selected_references or payload.tool_grant_id or payload.tool_grant_ids):
                raise HTTPException(422, "Automatic follow-up requires a quoted Assistant request")
            current_run = session.get(ModelRunRow, turn.run_id) if turn.run_id else None
            if turn.run_id and (not (turn.state == "blocked" and turn.blocked_reason == "RUN_PAUSED") or
                                (current_run is not None and current_run.resume_from_run_id)):
                # Return the already linked child for the exact continuation
                # intent, even if it has stopped. A different quote conflicts.
                run = current_run
                if not run or run.workspace_id != workspace_id:
                    raise HTTPException(409, "Queued request unavailable")
                try:
                    run_snapshot = json.loads(run.config_snapshot_json)
                except (TypeError, ValueError):
                    raise HTTPException(409, "Queued model selection is unavailable") from None
                price = session.get(ModelPriceRevisionRow, run.price_revision_id) if run.price_revision_id else None
                capacity = session.get(ModelCapacityRevisionRow, run.capacity_revision_id) if run.capacity_revision_id else None
                if (not price or not capacity or price.workspace_id != workspace_id or
                        capacity.workspace_id != workspace_id or price.revision != payload.expected_price_revision or
                        capacity.revision != payload.expected_capacity_revision):
                    raise HTTPException(409, "Price or capacity differs from the admitted request")
                if (run_snapshot.get("selection_preset", "default") != payload.model_preset or
                        run_snapshot.get("selection_preset_version", 0) != payload.expected_model_preset_version):
                    raise HTTPException(409, "Queued model preset differs from the confirmed selection")
                try:
                    policy = checked_native_work_policy(run, turn=turn)
                except ModelRunError:
                    raise HTTPException(409, "Queued work policy unavailable") from None
                if policy is not None:
                    if (payload.tool_grant_id or payload.tool_grant_ids is None or
                            set(payload.tool_grant_ids) != {str(pin.grant_id) for pin in policy.manifest.capabilities} or
                            payload.harness_profile != (policy.manifest.harness_profile.name if policy.manifest.harness_profile else None) or
                            payload.expected_capability_sha256 != policy.manifest.sha256 or
                            payload.expected_native_quote_sha256 != policy.quote_sha256):
                        raise HTTPException(409, "Capability bundle differs from the queued request")
                elif payload.tool_grant_ids is not None:
                    raise HTTPException(409, "Capability bundle differs from the queued request")
                if (
                        run.reference_claims_json != canonical_claims(payload.selected_references) or
                        run.attachment_manifest_sha256 != payload.confirm_image_manifest_sha256 or
                        (policy is None and run.tool_grant_id != (str(payload.tool_grant_id) if payload.tool_grant_id else None)) or
                        budget_unit(run.budget_microcredits) != payload.unit or
                        (run.budget_microcredits or run.budget_microusd) != payload.confirmed_amount or
                        (payload.output_tokens is not None and
                         run.output_token_bound != payload.output_tokens * run_call_limit(run))):
                    raise HTTPException(409, "Reservation, output limit or reference selection differs from the queued request")
                if payload.expected_context_sha256 and run.context_sha256 != payload.expected_context_sha256:
                    raise HTTPException(409, "Conversation context differs from the queued request")
                if not assistant_followup_matches(session, turn, assistant_followup):
                    raise HTTPException(409, "Assistant follow-up consent differs from the queued request")
                return view(turn)
            if turn.state != "blocked" or not conversation.agent_id:
                raise HTTPException(409, "Conversation turn is not ready")
            if payload.start_repair_after_scope and not can_approve_repair(request, workspace_id):
                raise HTTPException(403, "A workspace reviewer must authorize automatic repair coordination.")
            check_improvement_admission(session, workspace_id, tid, extra_context=(
                payload.tool_grant_id or payload.tool_grant_ids or payload.selected_references or payload.confirm_image_manifest_sha256))
            try:
                scope = visible_project_scope(session, workspace_id, cid)
                image_quote = quote_assistant_images(session, conversation, turn)
                image_digest = image_quote['manifest_sha256'] if image_quote else None
                if image_digest != payload.confirm_image_manifest_sha256:
                    raise HTTPException(409, "Confirm the current message's image inputs before starting")
                capabilities = None
                if payload.tool_grant_ids is not None:
                    if image_digest:
                        raise HTTPException(422, "Image input and capability bundles cannot be combined")
                    capabilities = resolve_turn_capabilities(session, turn, workspace_id, conversation.agent_id,
                        cid, actor, payload.tool_grant_ids, lock=False, harness_name=payload.harness_profile)
                    if capabilities.sha256 != payload.expected_capability_sha256:
                        raise HTTPException(409, "Capability scope or limits changed; refresh the quote")
                admission = admission_for_agent(session, workspace_id, conversation.agent_id,
                    tool_grant_id=str(payload.tool_grant_id) if payload.tool_grant_id else None,
                    project_id=scope.project_id if scope else None, output_tokens=payload.output_tokens,
                    default_output_tokens=DEFAULT_IMAGE_OUTPUT_TOKENS if image_digest else MAX_CHAT_OUTPUT_TOKENS,
                    capabilities=capabilities, model_preset=payload.model_preset,
                    requires_vision=bool(image_digest))
                if (admission.model_preset_version != payload.expected_model_preset_version or
                        admission.capacity_revision != payload.expected_capacity_revision or
                        admission.price_revision != payload.expected_price_revision or
                        admission.currency != payload.unit or admission.reservation_amount != payload.confirmed_amount):
                    raise HTTPException(409, "Model cost or limits changed; refresh before starting")
                run, transcript = prepare_linked_chat_run(session, request.app.state.security.settings, actor,
                    workspace_id, cid, tid, admission.input_token_bound,
                    admission.output_token_bound, admission.capacity_revision_id,
                    selected_references=payload.selected_references,
                    tool_grant_id=str(payload.tool_grant_id) if payload.tool_grant_id else None,
                    attachment_manifest_sha256=image_digest,
                    tool_grant_ids=tuple(payload.tool_grant_ids) if payload.tool_grant_ids is not None else None,
                    expected_capability_sha256=payload.expected_capability_sha256,
                    expected_native_quote_sha256=payload.expected_native_quote_sha256,
                    selection_preset=payload.model_preset, harness_name=payload.harness_profile,
                    assistant_followup=assistant_followup)
                if (transcript.compaction_sha256 and not payload.expected_context_sha256
                        or payload.expected_context_sha256 and transcript.sha256 != payload.expected_context_sha256):
                    raise HTTPException(409, "Conversation context changed; refresh before starting")
                snapshot = json.loads(run.config_snapshot_json)
                if (run.price_revision_id != admission.price_revision_id or
                        snapshot.get("profile_id") != admission.profile_id or
                        snapshot.get("selection_preset", "default") != payload.model_preset or
                        snapshot.get("selection_preset_version", 0) != payload.expected_model_preset_version or
                        budget_unit(run.budget_microcredits) != admission.currency or
                        (run.budget_microcredits or run.budget_microusd) != admission.reservation_amount or
                        run_call_limit(run) != admission.model_call_limit):
                    raise ModelRunError("ADMISSION_CHANGED")
            except (ModelRunError, ModelBudgetError) as error:
                if error.code.endswith("_MODEL_QUOTA_EXCEEDED"):
                    raise HTTPException(409, "Native Run capacity is full for this scope. Wait for settlement or reconcile unknown outcomes, then refresh.") from None
                if error.code == "ASSISTANT_FOLLOWUP_CONFLICT":
                    raise HTTPException(409, "Assistant follow-up consent differs from the original request") from None
                if error.code in {"MODEL_PRESET_NOT_CONFIGURED", "MODEL_PRESET_DISABLED", "MODEL_PRESET_CHANGED",
                                  "MODEL_TOOLS_UNSUPPORTED", "MODEL_VISION_UNSUPPORTED",
                                  "MODEL_STRUCTURED_OUTPUT_UNSUPPORTED"}:
                    raise HTTPException(409, "The selected model preset is unavailable or lacks the required capability. Choose a compatible configured preset and request a new quote.") from None
                if error.code in {"RESUME_REVIEW_REQUIRED", "RUN_NOT_RESUMABLE", "RESUME_CHECKPOINT_CHANGED"}:
                    raise HTTPException(409, "The paused execution boundary or its authority changed. Review the current model, context and permissions before resuming.") from None
                if error.code.startswith("HARNESS_"):
                    raise HTTPException(409, "The selected read harness does not permit this tool or token capacity. Review a new quote.") from None
                if error.code in {"TOOL_BUNDLE_CHANGED", "NATIVE_POLICY_QUOTE_CHANGED"}:
                    raise HTTPException(409, "The capability, model, context or cost quote changed; review a fresh quote") from None
                if error.code == "SKILL_CONTEXT_TOO_LARGE":
                    raise HTTPException(413, "Active Skills and conversation exceed the declared context capacity") from None
                if error.code.startswith("ATTACHMENT_"):
                    raise HTTPException(409, "The current attachments cannot be sent with this model request") from None
                if error.code == "REFERENCE_CONTEXT_TOO_LARGE":
                    raise HTTPException(413, "Selected references exceed the declared context byte ceiling") from None
                if error.code.startswith("PROJECT_BUDGET_"):
                    raise HTTPException(409, "Project budget is missing or has insufficient balance") from None
                raise HTTPException(409, "Model execution is not ready; refresh setup or conversation") from None
            except IntegrityError as error:
                # A database uniqueness fence is the final replay guard. Only
                # the known request-key conflict is a retryable admission.
                constraint = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
                if (constraint == "uq_model_run_request" or
                        "UNIQUE constraint failed: model_runs.workspace_id, model_runs.request_key" in str(error.orig)):
                    raise HTTPException(409, "Run admission changed; repeat the same request") from None
                raise
            except OperationalError as error:
                if session.get_bind().dialect.name == "sqlite" and (
                        getattr(error.orig, "sqlite_errorcode", 0) & 255) in {5, 6}:
                    raise HTTPException(409, "Run admission is busy; repeat the same request") from None
                raise
            except ProjectScopeError:
                raise HTTPException(409, "Project execution target, access or tool is unavailable") from None
            except (ModelResolutionError,
                    ConversationRunLinkError, ConversationContextError, ChatTranscriptError):
                raise HTTPException(409, "Model execution is not ready; refresh setup or conversation") from None
            return view(turn)
