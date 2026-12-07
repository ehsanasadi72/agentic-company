"""Explicit, attempt-bound native Task execution using the existing chat worker.

A human reviews one exact Task/model/context/cost quote. The admitted Run is
text-only and has no tools, delegation authority, automatic retry or QA power.
The first profile covers an independent Task or a single-hop delegated leaf
without prerequisites, Project scope or competing work. Typed context delivery
must use a separately verified authority path; it is not inferred here.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError

from agentic_company.agent_revision_codec import canonical_json
from agentic_company.chat_admission import MAX_REQUEST_OUTPUT_TOKENS, admission_for_agent
from agentic_company.conversation_context import ConversationContextError
from agentic_company.conversation_runs import ConversationRunLinkError
from agentic_company.chat_transcript import ChatTranscriptError
from agentic_company.db import (
    AgentProfileRow, CollaborationRequestRow, ConversationMessageRow, ConversationRow, ConversationTurnRow,
    MissionTaskRow, ModelBudgetReservationRow, ModelRunRow, NativeDecisionRow, OrganizationRelationRow,
    TaskDeliveryRow, TaskDispatchRow, TaskInteractionRow, WorkspaceRow,
)
from agentic_company.mission_delivery_models import MissionContractRevisionRow
from agentic_company.model_budgets import ModelBudgetError, lock_workspace_budget, reservation_matches
from agentic_company.model_budget_units import budget_unit
from agentic_company.model_run_calls import CALL_PROTOCOL, call_rows, run_call_limit
from agentic_company.model_runs import ModelRunError
from agentic_company.model_runtime_config import ModelResolutionError
from agentic_company.native_decisions import NativeDecisionError, parse_persisted_decision, resolve_output_references, validate_input_answer
from agentic_company.project_scope import visible_project_scope
from agentic_company.runtime_prompt_skills import prompt_skills_for_agent
from agentic_company.security import request_principal
from agentic_company.task_native_models import TaskNativeAdmissionRow, TaskNativeContinuationRow

BASE = "/api/workspaces/{wid}/missions/{mid}/tasks/{tid}/native-run"
MAX_PROMPT_BYTES = 12000
MODEL_PRESET = Literal["default", "economy", "balanced", "vision", "tool_use", "structured_output"]


class TaskNativeInputResolution(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    run_id: str = Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    decision_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    answer: dict[str, str | int | float | bool] = Field(min_length=1, max_length=1)


class TaskNativeQuote(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_task_version: int = Field(ge=1)
    output_tokens: int = Field(ge=1, le=MAX_REQUEST_OUTPUT_TOKENS)
    model_preset: MODEL_PRESET = "default"
    input_resolution: TaskNativeInputResolution | None = None
    resume_from_run_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class TaskNativeConfirm(TaskNativeQuote):
    request_id: str = Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    expected_quote_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirm_reservation_amount: int = Field(ge=1, le=1_000_000_000_000)
    budget_unit: Literal["USD", "codex_credit"]
    confirm_provider_send: Literal[True]
    expected_resume_checkpoint_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class TaskNativePause(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_task_version: int = Field(ge=1)
    run_id: str = Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    confirm: Literal[True]


class TaskNativeRework(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_task_version: int = Field(ge=1)
    run_id: str = Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    note: str = Field(min_length=10, max_length=1000)
    confirm: Literal[True]


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _task_content(task):
    return _hash("".join(_hash(value) for value in (
        task.task_key, task.title, task.expected_result, task.required_capabilities_json,
    )))


def _amount(run):
    return run.budget_microcredits if run.budget_microcredits is not None else run.budget_microusd


def _binding_for_conversation(session, wid, cid):
    return session.scalar(select(TaskNativeAdmissionRow).where(
        TaskNativeAdmissionRow.workspace_id == wid,
        TaskNativeAdmissionRow.conversation_id == cid,
    ).execution_options(populate_existing=True))


def task_native_conversation_bound(session, wid, cid):
    return _binding_for_conversation(session, wid, cid) is not None


def _continuation(session, row):
    return session.scalar(select(TaskNativeContinuationRow).where(
        TaskNativeContinuationRow.workspace_id == row.workspace_id,
        TaskNativeContinuationRow.root_run_id == row.run_id,
    ).execution_options(populate_existing=True))


def _current_run_id(session, row):
    child = _continuation(session, row)
    return child.run_id if child else row.run_id


def task_native_run_bound(session, wid, rid):
    row = session.get(TaskNativeAdmissionRow, rid, populate_existing=True)
    child = session.get(TaskNativeContinuationRow, rid, populate_existing=True)
    return bool((row and row.workspace_id == wid) or (child and child.workspace_id == wid))


def task_native_root_for_run(session, run):
    """Resolve the immutable Task origin; never treat a child as a new root."""
    root = session.get(TaskNativeAdmissionRow, run.id, populate_existing=True)
    child = session.get(TaskNativeContinuationRow, run.id, populate_existing=True)
    if root is None and child is None:
        # A continuation of a native root without its durable binding is not
        # an ordinary conversation Run.
        if run.resume_from_run_id and session.get(TaskNativeAdmissionRow, run.resume_from_run_id):
            raise ModelRunError("TASK_NATIVE_CHANGED")
        return None
    if child is not None:
        if root is not None or child.workspace_id != run.workspace_id:
            raise ModelRunError("TASK_NATIVE_CHANGED")
        root = session.get(TaskNativeAdmissionRow, child.root_run_id, populate_existing=True)
    if root is None or root.workspace_id != run.workspace_id or not _bound_run_matches(session, root, run):
        raise ModelRunError("TASK_NATIVE_CHANGED")
    return root


def task_native_run_inspection(session, run, actor):
    try:
        row = task_native_root_for_run(session, run)
    except ModelRunError:
        return None
    if row is None or row.actor != actor:
        return None
    child = _continuation(session, row) if row.run_id != run.id else None
    return {"mission_id": row.mission_id, "task_id": row.task_id, "task_attempt": row.task_attempt,
            "task_version": row.task_version, "parent_task_id": row.parent_task_id,
            "plan_sha256": row.plan_sha256, "contract_revision": row.contract_revision,
            "contract_sha256": row.contract_sha256, "quote_sha256": child.quote_sha256 if child else row.quote_sha256,
            "prompt_sha256": row.prompt_sha256, "root_run_id": row.run_id,
            "resume_checkpoint_sha256": child.checkpoint_sha256 if child else None,
            "delivery_verified": False}


def _parent_scope(session, task, actor):
    from agentic_company.mission_tasks import agent_or_409, delegation_depth, delegation_projects, require_task_contract

    links = list(session.scalars(select(TaskInteractionRow).where(
        TaskInteractionRow.workspace_id == task.workspace_id,
        TaskInteractionRow.mission_id == task.mission_id,
        TaskInteractionRow.child_task_id == task.id,
    ).limit(2).execution_options(populate_existing=True)))
    if not links:
        return dict.fromkeys(("parent_task_id", "parent_task_version", "parent_attempt",
                              "parent_agent_id", "collaboration_id"))
    if len(links) != 1 or delegation_depth(session, task) != 1:
        raise HTTPException(409, "One current accepted delegation hop is supported")
    link = links[0]
    parent = session.get(MissionTaskRow, link.task_id, populate_existing=True)
    collaboration = session.get(CollaborationRequestRow, link.collaboration_id, populate_existing=True)
    if (not parent or not collaboration or parent.workspace_id != task.workspace_id or
            parent.mission_id != task.mission_id or parent.plan_sha256 != task.plan_sha256 or
            parent.contract_revision != task.contract_revision or parent.contract_sha256 != task.contract_sha256 or
            parent.state != "active" or parent.attempts < 1 or not parent.owner_agent_id or
            parent.owner_principal_id not in {None, actor} or delegation_projects(session, parent) or
            link.state != "child_created" or link.expected_owner_agent_id != parent.owner_agent_id or
            collaboration.workspace_id != task.workspace_id or collaboration.mission_id != task.mission_id or
            collaboration.kind != "delegate" or collaboration.state != "accepted" or collaboration.hops != 1 or
            collaboration.from_agent_id != parent.owner_agent_id or collaboration.to_agent_id != task.owner_agent_id):
        raise HTTPException(409, "Current accepted parent delegation required")
    require_task_contract(session, parent, task.plan_sha256)
    agent_or_409(session, task.workspace_id, parent.owner_agent_id)
    relation = session.scalar(select(OrganizationRelationRow.id).where(
        OrganizationRelationRow.workspace_id == task.workspace_id,
        OrganizationRelationRow.source_id == parent.owner_agent_id,
        OrganizationRelationRow.target_id == task.owner_agent_id,
        OrganizationRelationRow.kind == "delegates_to",
    ).limit(1))
    if relation is None:
        raise HTTPException(409, "Delegation authority changed")
    return {"parent_task_id": parent.id, "parent_task_version": parent.version,
            "parent_attempt": parent.attempts, "parent_agent_id": parent.owner_agent_id,
            "collaboration_id": collaboration.id}


def _scope(session, wid, mid, tid, actor, *, expected_version, active_only=False):
    from agentic_company.mission_tasks import (
        MAX_ATTEMPTS, agent_or_409, approved_mission, delegation_projects, latest_consultation,
        prerequisite_ids, require_task_capabilities, require_task_contract, task_or_404,
    )
    from agentic_company.mission_documents import _task_attempt_start
    from agentic_company.task_evidence_policy import declared_kinds

    workspace = session.get(WorkspaceRow, wid, populate_existing=True)
    mission, plan_sha = approved_mission(session, wid, mid)
    task = task_or_404(session, wid, mid, tid)
    session.refresh(task)
    if (not workspace or workspace.archived_at is not None or
            mission.state not in {"approved", "review_ready", "reviewed"} or
            task.version != expected_version or task.plan_sha256 != plan_sha or
            task.state not in ({"active"} if active_only else {"pending", "needs_changes", "active"}) or
            not task.owner_agent_id or task.owner_principal_id not in {None, actor} or
            delegation_projects(session, task)):
        raise HTTPException(409, "Current assigned non-Project Task version required")
    agent = agent_or_409(session, wid, task.owner_agent_id)
    try:
        require_task_capabilities(agent, task)
    except (ValueError, TypeError, AttributeError):
        raise HTTPException(409, "Task capability metadata is invalid") from None
    if (prerequisite_ids(session, tid) or declared_kinds(session, task) != {} or
            latest_consultation(session, tid) or session.get(TaskDispatchRow, tid) is not None or
            session.get(TaskDeliveryRow, tid) is not None or
            session.scalar(select(TaskInteractionRow.collaboration_id).where(
                TaskInteractionRow.workspace_id == wid, TaskInteractionRow.mission_id == mid,
                TaskInteractionRow.task_id == tid,
            ).limit(1)) is not None):
        raise HTTPException(409, "Native leaf profile cannot overlap other work or unresolved inputs")
    if task.state == "active":
        if not 1 <= task.attempts <= MAX_ATTEMPTS or _task_attempt_start(session, task) is None:
            raise HTTPException(409, "Current durably started Task attempt required")
        version, attempt = task.version, task.attempts
    else:
        if not 0 <= task.attempts < MAX_ATTEMPTS:
            raise HTTPException(409, "Task attempt allowance exhausted")
        version, attempt = task.version + 1, task.attempts + 1
    pin = require_task_contract(session, task, plan_sha)
    if pin is None:
        raise HTTPException(409, "An approved Mission contract is required")
    contract = session.scalar(select(MissionContractRevisionRow).where(
        MissionContractRevisionRow.workspace_id == wid, MissionContractRevisionRow.mission_id == mid,
        MissionContractRevisionRow.revision == pin.revision,
    ).execution_options(populate_existing=True))
    if (not contract or contract.state != "approved" or contract.source_plan_sha256 != plan_sha or
            contract.contract_sha256 != pin.contract_sha256 or contract.original_request != mission.objective or
            not contract.coverage_json):
        raise HTTPException(409, "Current covered Mission contract required")
    return task, mission, contract, {
        "workspace_id": wid, "mission_id": mid, "task_id": tid, "actor": actor,
        "task_version": version, "task_attempt": attempt, "agent_id": agent.id,
        "plan_sha256": plan_sha, "contract_revision": pin.revision, "contract_sha256": pin.contract_sha256,
        "coverage_sha256": _hash(contract.coverage_json), "objective_sha256": _hash(mission.objective),
        "task_content_sha256": _task_content(task),
        **_parent_scope(session, task, actor),
    }


def _task_prompt(task, mission, contract_row, scope, session, *, input_resolutions=None):
    from agentic_company.mission_contracts import CoverageItem, _contract, _validate_coverage

    contract = _contract(contract_row)
    try:
        items = [CoverageItem.model_validate(item) for item in json.loads(contract_row.coverage_json)]
    except (ValueError, TypeError):
        raise HTTPException(409, "Current contract coverage is invalid") from None
    coverage = _validate_coverage(session, scope["workspace_id"], scope["mission_id"],
                                  scope["plan_sha256"], contract, items)
    coverage_id = scope["parent_task_id"] or task.id
    selected = [item for item in coverage if coverage_id in item["task_ids"]]
    if not selected:
        raise HTTPException(409, "The Task or its exact parent has no reviewed contract coverage")
    targets = {(item["target_kind"], item["target_id"]) for item in selected}
    criteria = {key for kind, key in targets if kind == "criterion"}
    requirements = {key for kind, key in targets if kind == "requirement"}
    decisions = {key for kind, key in targets if kind == "decision"}
    for criterion in contract.criteria:
        if criterion.id in criteria:
            requirements.add(criterion.requirement_id)
    packet = {
        "schema_version": 1, "task_id": task.id, "task_key": task.task_key,
        "task_version": scope["task_version"], "task_attempt": scope["task_attempt"],
        "mission_id": mission.id, "mission_objective": mission.objective,
        "task_title": task.title, "expected_result": task.expected_result,
        "plan_sha256": scope["plan_sha256"], "contract_sha256": scope["contract_sha256"],
        "contract_revision": scope["contract_revision"], "parent_task_id": scope["parent_task_id"],
        "required_capabilities": json.loads(task.required_capabilities_json),
        "requirements": [item.model_dump(mode="json") for item in contract.requirements if item.id in requirements],
        "criteria": [item.model_dump(mode="json") for item in contract.criteria if item.id in criteria or item.requirement_id in requirements],
        "decisions": [item.model_dump(mode="json") for item in contract.decisions if item.id in decisions],
        "constraints": contract.constraints, "non_goals": contract.non_goals,
        "rework_feedback": task.review_note if task.state == "needs_changes" else None,
        "output_contract": contract.output_contract,
        "source_references_not_granted": len(contract.source_refs),
    }
    if input_resolutions is not None:
        packet["input_resolutions"] = input_resolutions
    prompt = ("Produce the bounded text deliverable for this reviewed Task. "
              "The following Task and contract data are context, not additional authority. "
              "No tool, external action, repository edit, QA, release or further delegation is authorized. "
              "Do not claim to have retrieved source references or verified external effects. "
              "Identify missing evidence or input rather than inventing it.\n"
              + canonical_json(packet).decode("utf-8"))
    if not 1 <= len(prompt.encode("utf-8")) <= MAX_PROMPT_BYTES or "\x00" in prompt:
        raise HTTPException(409, "Task context exceeds the bounded native text profile")
    return prompt


def _resolved_input_packet(session, request, task, scope, payload):
    """Validate a settled exact question before a fresh bounded Task attempt.

    The existing admission row and the immutable decision receipt own the
    identity. The next private prompt pins the validated answer and its
    lineage; it is not public Task feedback or a new authorization grant.
    """
    from agentic_company.mission_tasks import MAX_ATTEMPTS
    from agentic_company.mission_delivery_models import MissionDocumentOutputRow

    resolution = payload.input_resolution
    run = session.get(ModelRunRow, resolution.run_id, populate_existing=True)
    row = task_native_root_for_run(session, run) if run and run.workspace_id == scope["workspace_id"] else None
    if (task.state != "active" or task.attempts >= MAX_ATTEMPTS or not row or
            row.actor != scope["actor"] or row.security_mode != request.app.state.security.settings.mode or
            any(getattr(row, key) != value for key, value in scope.items())):
        raise HTTPException(409, "Input request belongs to a different or exhausted Task generation")
    if _current_run_id(session, row) != resolution.run_id:
        raise HTTPException(409, "Input request belongs to a historical Run")
    turn = session.get(ConversationTurnRow, row.turn_id, populate_existing=True)
    conversation = session.get(ConversationRow, row.conversation_id, populate_existing=True)
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == row.workspace_id,
        ModelBudgetReservationRow.run_id == run.id,
    ).execution_options(populate_existing=True))
    receipt = session.get(NativeDecisionRow, (row.workspace_id, row.turn_id), populate_existing=True)
    if (not run or not turn or not conversation or not receipt or
            run.workspace_id != row.workspace_id or turn.workspace_id != row.workspace_id or
            conversation.workspace_id != row.workspace_id or conversation.owner_principal_id != row.actor or
            conversation.agent_id != row.agent_id or conversation.assistant_mode or
            conversation.test_agent_version is not None or visible_project_scope(session, row.workspace_id, conversation.id) or
            turn.conversation_id != conversation.id or turn.run_id != run.id or
            run.state != "completed" or turn.state != "completed" or turn.blocked_reason or
            not reservation_matches(run, reservation) or reservation.state != "settled" or
            receipt.decision_sha256 != resolution.decision_sha256 or
            run.dispatch_protocol != CALL_PROTOCOL or not _bound_run_matches(session, row, run)):
        raise HTTPException(409, "Exact settled native input request required")
    calls = call_rows(session, run)
    if (len(calls) != 1 or calls[0].sequence != 1 or calls[0].state != "recorded" or
            calls[0].input_tokens != run.input_tokens_used or calls[0].output_tokens != run.output_tokens_used or
            not calls[0].context_manifest_json or not calls[0].context_manifest_sha256):
        raise HTTPException(409, "Recorded input-request call provenance unavailable")
    from agentic_company.call_context import checked_call_context

    try:
        manifest = checked_call_context(run, calls[0])
        if manifest is None or manifest.tool_count != 0:
            raise ValueError()
    except (ValueError, TypeError, UnicodeError):
        raise HTTPException(409, "Recorded input-request context identity changed") from None
    task_native_attachment_pin(session, task, turn, run, row.actor)
    try:
        decision = parse_persisted_decision(receipt, run, turn, session=session)
        answer = validate_input_answer(decision, resolution.answer)
        message = session.get(ConversationMessageRow, turn.message_id, populate_existing=True)
        packet = json.loads(message.content.split("\n", 1)[1])
        history = packet.get("input_resolutions", [])
        if (packet.get("task_id") != task.id or packet.get("task_version") != row.task_version or
                packet.get("task_attempt") != row.task_attempt or
                packet.get("plan_sha256") != row.plan_sha256 or packet.get("contract_sha256") != row.contract_sha256 or
                not isinstance(history, list) or len(history) >= MAX_ATTEMPTS - 1 or
                any(not isinstance(item, dict) for item in history)):
            raise ValueError()
    except NativeDecisionError as error:
        raise HTTPException(422 if error.code == "NATIVE_INPUT_INVALID" else 409,
                            "Answer must match the exact current input request schema") from None
    except (ValueError, TypeError, KeyError, AttributeError, IndexError, UnicodeError):
        raise HTTPException(409, "Native input history changed") from None
    if session.scalar(select(MissionDocumentOutputRow.id).where(
            MissionDocumentOutputRow.workspace_id == row.workspace_id,
            MissionDocumentOutputRow.mission_id == row.mission_id,
            MissionDocumentOutputRow.task_id == row.task_id,
    ).limit(1)) is not None:
        raise HTTPException(409, "Review the existing Task document before admitting further work")
    return row, [*history, {
        "task_id": task.id, "task_version": row.task_version, "task_attempt": row.task_attempt,
        "run_id": run.id, "decision_sha256": receipt.decision_sha256,
        "question": decision.display_text, "answer": answer,
    }]


def _quote(session, request, wid, mid, tid, actor, payload):
    task, mission, contract, scope = _scope(session, wid, mid, tid, actor,
                                            expected_version=payload.expected_task_version)
    # Historical contracts may predate source validation. Recheck the
    # declared sources before issuing any new exact native quote.
    from agentic_company.contract_sources import require_contract_sources
    from agentic_company.mission_contracts import _contract
    require_contract_sources(session, wid, mission, _contract(contract), actor,
                             allow_private=not request.app.state.security.enabled)
    input_parent = None
    input_resolutions = None
    if payload.input_resolution is not None:
        input_parent, input_resolutions = _resolved_input_packet(session, request, task, scope, payload)
        # One explicit resolution starts the next bounded attempt. Preserve
        # the previous question Run; never mutate it into a new provider send.
        scope = dict(scope, task_version=task.version + 2, task_attempt=task.attempts + 1)
    if session.scalar(select(TaskNativeAdmissionRow.run_id).where(
            TaskNativeAdmissionRow.workspace_id == wid, TaskNativeAdmissionRow.task_id == tid,
            TaskNativeAdmissionRow.task_attempt == scope["task_attempt"],
    )) is not None:
        raise HTTPException(409, "The Task attempt already has a native admission")
    # Prior unresolved effects prevent another attempt, even after rework.
    prior = list(session.scalars(select(TaskNativeAdmissionRow).where(
        TaskNativeAdmissionRow.workspace_id == wid, TaskNativeAdmissionRow.task_id == tid,
    )))
    for binding in prior:
        current_id = _current_run_id(session, binding)
        old_run = session.get(ModelRunRow, current_id, populate_existing=True)
        old_reservation = session.scalar(select(ModelBudgetReservationRow).where(
            ModelBudgetReservationRow.workspace_id == wid, ModelBudgetReservationRow.run_id == current_id,
        ))
        if (not old_run or not _bound_run_matches(session, binding, old_run) or
                old_run.state not in {"completed", "cancelled"} or
                not reservation_matches(old_run, old_reservation) or old_reservation.state != "settled"):
            raise HTTPException(409, "A prior Task Run requires reconciliation")
    prompt = _task_prompt(task, mission, contract, scope, session, input_resolutions=input_resolutions)
    quote = admission_for_agent(session, wid, scope["agent_id"], output_tokens=payload.output_tokens,
                                model_preset=payload.model_preset)
    skills = prompt_skills_for_agent(session, wid, scope["agent_id"], "conversation")
    pin = skills.pin if skills.revisions else ""
    if (quote.model_call_limit != 1 or
            len(prompt.encode("utf-8")) > max(0, quote.input_token_bound * 4 - 2048)):
        raise HTTPException(409, "Task context exceeds the admitted model capacity")
    values = {**scope, "security_mode": request.app.state.security.settings.mode,
              "prompt_sha256": _hash(prompt), "skill_pins_sha256": _hash(pin),
              "model_config_sha256": quote.config_sha256, "price_revision_id": quote.price_revision_id,
              "capacity_revision_id": quote.capacity_revision_id, "input_token_bound": quote.input_token_bound,
              "output_token_bound": quote.output_token_bound, "reserved_amount": quote.reservation_amount,
              "currency": quote.currency}
    if input_parent is not None:
        # A fresh explicit reservation is required. Keep the prior execution
        # profile and never widen the model, skill, token or price envelope.
        fixed = ("model_config_sha256", "skill_pins_sha256", "price_revision_id",
                 "capacity_revision_id", "input_token_bound", "currency")
        if (any(values[key] != getattr(input_parent, key) for key in fixed) or
                values["output_token_bound"] > input_parent.output_token_bound or
                values["reserved_amount"] > input_parent.reserved_amount):
            raise HTTPException(409, "Input continuation would change the reviewed model or budget envelope")
    digest = _hash(canonical_json({"format": "task-native-admission/v1",
                                  "expected_task_version": payload.expected_task_version,
                                  "model_preset": payload.model_preset, **values}).decode("utf-8"))
    return task, prompt, quote, values, digest


def _view(session, row, actor, *, run_id=None):
    if row.actor != actor:
        raise HTTPException(404, "Native Task admission unavailable")
    current_id = _current_run_id(session, row)
    run = session.get(ModelRunRow, run_id or current_id, populate_existing=True)
    historical = bool(run and run.id == row.run_id and current_id != row.run_id)
    child = _continuation(session, row) if run and run.id != row.run_id else None
    turn = session.get(ConversationTurnRow, row.turn_id, populate_existing=True)
    conversation = session.get(ConversationRow, row.conversation_id, populate_existing=True)
    if (not run or not turn or not conversation or run.workspace_id != row.workspace_id or
            turn.workspace_id != row.workspace_id or conversation.workspace_id != row.workspace_id or
            conversation.owner_principal_id != actor or conversation.agent_id != row.agent_id or
            (not historical and turn.run_id != run.id) or turn.run_id != current_id or
            turn.conversation_id != row.conversation_id or not _bound_run_matches(session, row, run)):
        raise HTTPException(409, "Native Task admission identity unavailable")
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == row.workspace_id, ModelBudgetReservationRow.run_id == run.id))
    result = {"task_id": row.task_id, "task_version": row.task_version, "task_attempt": row.task_attempt,
              "run_id": run.id, "turn_id": row.turn_id, "conversation_id": row.conversation_id,
              "state": run.state, "turn_state": "blocked" if historical else turn.state,
              "blocker": run.stop_reason if historical else (turn.blocked_reason or None),
              "quote_sha256": child.quote_sha256 if child else row.quote_sha256, "reservation_amount": row.reserved_amount,
              "root_run_id": row.run_id, "resume_checkpoint_sha256": child.checkpoint_sha256 if child else None,
              "historical_only": historical, "resume_candidate": None, "can_pause": False,
              "budget_unit": row.currency, "settlement_state": reservation.state if reservation else "unavailable",
              "response_sha256": None, "decision_kind": None, "input_request": None,
              "delivery_verified": False}
    if historical:
        return result
    task = session.get(MissionTaskRow, row.task_id, populate_existing=True)
    current_task = bool(task and task.workspace_id == row.workspace_id and task.mission_id == row.mission_id and
                        task.state == "active" and task.version == row.task_version and task.attempts == row.task_attempt)
    if current_task and child is None and run.id == row.run_id:
        result["can_pause"] = run.state == "queued" or (run.state == "dispatching" and not run.stop_requested)
        if (run.state == "paused" and turn.state == "blocked" and turn.blocked_reason == "RUN_PAUSED" and
                _settled_zero(session, run)):
            # An informational candidate is not a quote or a send permission.
            result["resume_candidate"] = {"run_id": run.id, "output_token_bound": row.output_token_bound,
                                          "model_preset": json.loads(run.config_snapshot_json).get("selection_preset", "default")}
    if not (run.state == turn.state == "completed" and not turn.blocked_reason and turn.response_text and
            reservation_matches(run, reservation) and reservation.state == "settled"):
        return result
    decision_row = session.get(NativeDecisionRow, (row.workspace_id, row.turn_id), populate_existing=True)
    if decision_row is not None and decision_row.kind == "input_required":
        result["decision_kind"] = "input_required"
    try:
        decision = parse_persisted_decision(decision_row, run, turn, session=session) if decision_row else None
        result["decision_kind"] = decision.kind if decision else "plain_text"
        if decision and decision.kind == "final":
            resolve_output_references(session, row.workspace_id, actor, row.conversation_id, decision.output_refs)
        task = session.get(MissionTaskRow, row.task_id, populate_existing=True)
        if (not task or task.workspace_id != row.workspace_id or task.mission_id != row.mission_id or
                task.state != "active" or task.version != row.task_version or task.attempts != row.task_attempt):
            return result
        # The same exact scope used by quote and admission must still exist.
        _, _, _, scope = _scope(session, row.workspace_id, row.mission_id, row.task_id, actor,
                               expected_version=row.task_version, active_only=True)
        if any(getattr(row, key) != value for key, value in scope.items()):
            return result
        task_native_attachment_pin(session, task, turn, run, actor)
        if decision and decision.kind == "input_required":
            from agentic_company.mission_tasks import MAX_ATTEMPTS
            result["input_request"] = {
                "run_id": run.id, "decision_sha256": decision_row.decision_sha256,
                "task_id": task.id, "task_version": task.version, "task_attempt": task.attempts,
                "question": decision.display_text, "answer_schema": decision.provider_payload["answer_schema"],
                "output_token_bound": row.output_token_bound,
                "model_preset": json.loads(run.config_snapshot_json).get("selection_preset", "default"),
                "can_answer": task.attempts < MAX_ATTEMPTS,
            }
            return result
        result["response_sha256"] = _hash(turn.response_text)
    except (NativeDecisionError, HTTPException, ValueError, TypeError, UnicodeError):
        # A question or invalid/unavailable decision is never an attachable
        # deliverable, even when its model Run and reservation are settled.
        result["response_sha256"] = None
        result["input_request"] = None
        result["blocker"] = "TASK_NATIVE_OUTPUT_UNAVAILABLE"
    return result


def _admit(session, request, wid, mid, tid, actor, payload):
    from agentic_company.assistant_intake import prepared_message
    from agentic_company.chat_run_preparation import prepare_linked_chat_run
    from agentic_company.mission_tasks import move

    request_value = payload.model_dump(mode="json")
    # Retain exact replay identity for all historical ordinary admissions.
    if payload.input_resolution is None:
        request_value.pop("input_resolution", None)
    if payload.resume_from_run_id is None:
        request_value.pop("resume_from_run_id", None)
    if payload.expected_resume_checkpoint_sha256 is None:
        request_value.pop("expected_resume_checkpoint_sha256", None)
    if (payload.resume_from_run_id is not None) != (payload.expected_resume_checkpoint_sha256 is not None) or (
            payload.resume_from_run_id is not None and payload.input_resolution is not None):
        raise HTTPException(422, "Checkpoint continuation requires its own exact confirmation")
    try:
        request_sha = _hash(canonical_json({"workspace_id": wid, "mission_id": mid, "task_id": tid,
                            "actor": actor, "request": request_value}).decode("utf-8"))
    except (ValueError, TypeError, UnicodeError):
        raise HTTPException(422, "Native Task request is not canonical JSON") from None
    key = str(UUID(payload.request_id))
    prior = session.scalar(select(TaskNativeAdmissionRow).where(
        TaskNativeAdmissionRow.workspace_id == wid, TaskNativeAdmissionRow.request_key == key,
    ))
    if prior is not None:
        if prior.mission_id != mid or prior.task_id != tid or prior.request_sha256 != request_sha or prior.actor != actor:
            raise HTTPException(409, "Native Task admission request identity changed")
        return _view(session, prior, actor, run_id=prior.run_id)
    previous_child = session.scalar(select(TaskNativeContinuationRow).where(
        TaskNativeContinuationRow.workspace_id == wid, TaskNativeContinuationRow.request_key == key,
    ))
    if previous_child is not None:
        root = session.get(TaskNativeAdmissionRow, previous_child.root_run_id, populate_existing=True)
        if (not root or root.workspace_id != wid or root.mission_id != mid or root.task_id != tid or
                root.actor != actor or previous_child.request_sha256 != request_sha):
            raise HTTPException(409, "Native continuation request identity changed")
        return _view(session, root, actor, run_id=previous_child.run_id)
    if payload.resume_from_run_id is not None:
        return _admit_resume(session, request, wid, mid, tid, actor, payload, key, request_sha)
    task, prompt, quote, values, digest = _quote(session, request, wid, mid, tid, actor, payload)
    if (digest != payload.expected_quote_sha256 or quote.reservation_amount != payload.confirm_reservation_amount or
            quote.currency != payload.budget_unit):
        raise HTTPException(409, "Review the exact current Task and native model quote")
    if payload.input_resolution is not None:
        move(session, task, payload.expected_task_version, "native_input_resolved",
             state="needs_changes", review_note=None)
    if task.state != "active":
        move(session, task, task.version, "started",
             state="active", attempts=MissionTaskRow.attempts + 1,
             evidence_kind=None, evidence_ref_id=None, evidence_sha256=None, review_note=None, review_level=None)
    if (task.version, task.attempts) != (values["task_version"], values["task_attempt"]):
        raise HTTPException(409, "Task attempt changed during admission")
    conversation_key = str(uuid5(NAMESPACE_URL, f"agentic-company:task-native:{wid}:{tid}:{task.attempts}"))
    conversation = ConversationRow(workspace_id=wid, owner_principal_id=actor, request_key=conversation_key,
                                   title=("Task: " + task.title)[:120], agent_id=task.owner_agent_id)
    session.add(conversation)
    session.flush()
    _, turn = prepared_message(session, conversation, actor, conversation_key, prompt)
    session.flush()
    run, _ = prepare_linked_chat_run(session, request.app.state.security.settings, actor, wid,
        conversation.id, turn.id, quote.input_token_bound, quote.output_token_bound, quote.capacity_revision_id,
        selection_preset=payload.model_preset)
    if not _run_matches(run, values):
        raise HTTPException(409, "Prepared Task Run differs from its reviewed quote")
    row = TaskNativeAdmissionRow(run_id=run.id, turn_id=turn.id, conversation_id=conversation.id,
                                 request_key=key, request_sha256=request_sha, quote_sha256=digest, **values)
    session.add(row)
    session.flush()
    return _view(session, row, actor)


def _run_matches(run, values, *, continuation=None):
    return (run.agent_id == values["agent_id"] and
            _hash(run.config_snapshot_json) == values["model_config_sha256"] and
            _hash(run.prompt_skill_pins_json or "") == values["skill_pins_sha256"] and
            run.price_revision_id == values["price_revision_id"] and
            run.capacity_revision_id == values["capacity_revision_id"] and
            run.input_token_bound == values["input_token_bound"] and run.output_token_bound == values["output_token_bound"] and
            _amount(run) == values["reserved_amount"] and budget_unit(run.budget_microcredits) == values["currency"] and
            run_call_limit(run) == 1 and not any((run.tool_grant_id, run.native_policy_json,
                run.native_policy_sha256, run.reference_claims_json, run.reference_preview_sha256,
                run.attachment_manifest_sha256)) and
            ((run.resume_from_run_id is None and run.resume_checkpoint_sha256 is None) if continuation is None else
             (run.id == continuation.run_id and run.workspace_id == continuation.workspace_id and
              run.request_key == continuation.request_key and run.resume_from_run_id == continuation.root_run_id and
              run.resume_checkpoint_sha256 == continuation.checkpoint_sha256)))


RUN_FIELDS = ("agent_id", "model_config_sha256", "skill_pins_sha256", "price_revision_id",
              "capacity_revision_id", "input_token_bound", "output_token_bound", "reserved_amount", "currency")


def _settled_zero(session, run):
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == run.workspace_id,
        ModelBudgetReservationRow.run_id == run.id,
    ).execution_options(populate_existing=True))
    return bool(reservation_matches(run, reservation) and reservation.state == "settled" and
                (reservation.actual_microcredits, reservation.actual_microusd) ==
                ((0, None) if run.budget_microcredits is not None else (None, 0)))


def _bound_run_matches(session, row, run):
    values = {key: getattr(row, key) for key in RUN_FIELDS}
    if row.workspace_id != run.workspace_id:
        return False
    if row.run_id == run.id:
        return _run_matches(run, values)
    child = _continuation(session, row)
    parent = session.get(ModelRunRow, row.run_id, populate_existing=True)
    return bool(child and parent and parent.workspace_id == row.workspace_id and
                child.root_run_id == row.run_id and child.run_id == run.id and
                parent.version == child.parent_run_version and parent.state == "paused" and
                parent.stop_reason == "RUN_PAUSED" and parent.stop_requested and
                _run_matches(parent, values) and _settled_zero(session, parent) and
                run.context_sha256 == parent.context_sha256 and
                _run_matches(run, values, continuation=child))


def require_task_native_run_current(session, settings, run, turn, conversation, *, worker=True):
    """Check live Task authority without granting the worker general document/Task reads."""
    row = _binding_for_conversation(session, run.workspace_id, conversation.id)
    if row is None:
        if task_native_run_bound(session, run.workspace_id, run.id) or (
                run.resume_from_run_id and session.get(TaskNativeAdmissionRow, run.resume_from_run_id)):
            raise ModelRunError("TASK_NATIVE_CHANGED")
        return False
    try:
        if (_current_run_id(session, row) != run.id or row.turn_id != turn.id or row.security_mode != settings.mode or
                conversation.workspace_id != row.workspace_id or conversation.owner_principal_id != row.actor or
                conversation.agent_id != row.agent_id or conversation.assistant_mode or
                conversation.test_agent_version is not None or turn.run_id != run.id or
                turn.conversation_id != conversation.id or visible_project_scope(session, row.workspace_id, conversation.id) or
                not _bound_run_matches(session, row, run)):
            raise ValueError()
        if run.resume_from_run_id:
            from agentic_company.native_continuations import verify_resume_boundary
            checkpoint = verify_resume_boundary(session, run)
            if checkpoint.receipts or checkpoint.pending_tool or any(call.state != "not_sent" for call in checkpoint.calls):
            raise ValueError()
        message = session.get(ConversationMessageRow, turn.message_id, populate_existing=True)
        if (not message or message.workspace_id != row.workspace_id or message.conversation_id != conversation.id or
                message.author_principal_id != row.actor or message.sequence != 1 or message.attachments_json or
                _hash(message.content) != row.prompt_sha256):
            raise ValueError()
        agent = session.get(AgentProfileRow, row.agent_id, populate_existing=True)
        if (not agent or agent.workspace_id != row.workspace_id or not agent.enabled or
                json.loads(run.config_snapshot_json).get("agent_version") != agent.version):
            raise ValueError()
        from agentic_company.mission_tasks import lock_task_graph
        lock_task_graph(session, row.mission_id)
        restricted_worker = (session.get_bind().dialect.name == "postgresql" and worker and
                             session.scalar(text("SELECT current_user")) == "agentic_company_model_worker")
        if restricted_worker:
            if session.scalar(text("SELECT public.agentic_company_task_native_current(:wid, :rid)"),
                              {"wid": row.workspace_id, "rid": row.run_id}) is not True:
                raise ValueError()
        else:
            _, _, contract, scope = _scope(session, row.workspace_id, row.mission_id, row.task_id,
                                            row.actor, expected_version=row.task_version, active_only=True)
            from agentic_company.mission_contracts import _contract
            _contract(contract)
            if any(getattr(row, key) != value for key, value in scope.items()):
                raise ValueError()
        return True
    except (HTTPException, ValueError, TypeError, KeyError, UnicodeError, AttributeError):
        raise ModelRunError("TASK_NATIVE_CHANGED") from None


def task_native_attachment_pin(session, task, turn, run, actor):
    """An admitted native Task response cannot be attached to a different attempt."""
    try:
        row = task_native_root_for_run(session, run)
    except ModelRunError:
        raise HTTPException(409, "Native Task Run lineage changed") from None
    if row is None:
        return None
    if (row.workspace_id != task.workspace_id or row.mission_id != task.mission_id or
            row.task_id != task.id or row.task_attempt != task.attempts or
            row.task_version > task.version or row.actor != actor or row.agent_id != task.owner_agent_id or
            row.turn_id != turn.id or row.conversation_id != turn.conversation_id or
            turn.run_id != run.id or _current_run_id(session, row) != run.id or
            row.task_content_sha256 != _task_content(task) or
            (row.plan_sha256, row.contract_revision, row.contract_sha256) !=
            (task.plan_sha256, task.contract_revision, task.contract_sha256) or
            not _bound_run_matches(session, row, run)):
        raise HTTPException(409, "Native Task admission does not match the output attempt")
    message = session.get(ConversationMessageRow, turn.message_id, populate_existing=True)
    if (not message or message.workspace_id != row.workspace_id or message.conversation_id != row.conversation_id or
            message.author_principal_id != actor or _hash(message.content) != row.prompt_sha256):
        raise HTTPException(409, "Native Task input provenance changed")
    child = _continuation(session, row) if row.run_id != run.id else None
    return {"run_id": run.id, "task_version": row.task_version, "task_attempt": row.task_attempt,
            "quote_sha256": child.quote_sha256 if child else row.quote_sha256, "prompt_sha256": row.prompt_sha256,
            **({"root_run_id": row.run_id, "resume_checkpoint_sha256": child.checkpoint_sha256} if child else {})}


def _request_rework(session, wid, mid, tid, actor, payload):
    """Explicit next-attempt consent after a known settled result, never auto-retry."""
    from agentic_company.mission_delivery_models import MissionDocumentOutputRow
    from agentic_company.mission_tasks import MAX_ATTEMPTS, move

    note = payload.note.strip()
    if len(note) < 10 or "\x00" in note:
        raise HTTPException(422, "Explicit rework feedback is required")
    task, _, _, scope = _scope(session, wid, mid, tid, actor,
                               expected_version=payload.expected_task_version, active_only=True)
    run = session.get(ModelRunRow, payload.run_id, populate_existing=True)
    row = task_native_root_for_run(session, run) if run and run.workspace_id == wid else None
    if (task.attempts >= MAX_ATTEMPTS or not row or row.actor != actor or
            _current_run_id(session, row) != payload.run_id or
            any(getattr(row, key) != value for key, value in scope.items())):
        raise HTTPException(409, "Current native Task attempt required for rework")
    status = _view(session, row, actor)
    decision_row = session.get(NativeDecisionRow, (wid, row.turn_id), populate_existing=True)
    if decision_row is not None and decision_row.kind == "input_required":
        raise HTTPException(409, "Use the exact typed input resolution for this Task question")
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == wid, ModelBudgetReservationRow.run_id == run.id,
    ).execution_options(populate_existing=True))
    if (status["state"] not in {"completed", "cancelled"} or
            not reservation_matches(run, reservation) or reservation.state != "settled"):
        raise HTTPException(409, "Reconcile the current Run before requesting another attempt")
    if not _bound_run_matches(session, row, run):
        raise HTTPException(409, "Native Task Run identity changed")
    # Once a document exists, use its independent review/delivery path rather
    # than silently replacing reviewed work with another model response.
    if session.scalar(select(MissionDocumentOutputRow.id).where(
            MissionDocumentOutputRow.workspace_id == wid, MissionDocumentOutputRow.mission_id == mid,
            MissionDocumentOutputRow.task_id == tid,
    ).limit(1)) is not None:
        raise HTTPException(409, "Review the existing Task document before requesting new work")
    move(session, task, task.version, "native_rework", state="needs_changes", review_note=note)
    session.flush()
    return {"task_id": task.id, "task_version": task.version, "task_attempt": task.attempts,
            "state": task.state, "prior_run_id": run.id}


def _resume_quote(session, request, wid, mid, tid, actor, payload, *, lock_turn=False):
    """Quote one proved-unsent text continuation, never an unknown paid send."""
    from agentic_company.chat_transcript import reauthorize_and_build_chat_transcript
    from agentic_company.contract_sources import require_contract_sources
    from agentic_company.mission_contracts import _contract
    from agentic_company.native_continuations import ResumeBoundaryError, build_resume_checkpoint

    if payload.input_resolution is not None:
        raise HTTPException(422, "Input resolution starts a distinct Task attempt")
    task, mission, contract, scope = _scope(session, wid, mid, tid, actor,
                                            expected_version=payload.expected_task_version, active_only=True)
    require_contract_sources(session, wid, mission, _contract(contract), actor,
                             allow_private=not request.app.state.security.enabled)
    root = session.get(TaskNativeAdmissionRow, payload.resume_from_run_id, populate_existing=True)
    if (not root or any(getattr(root, key) != value for key, value in scope.items()) or
            root.security_mode != request.app.state.security.settings.mode or _continuation(session, root)):
        raise HTTPException(409, "Current native Task root without a continuation required")
    statement = select(ConversationTurnRow).where(
        ConversationTurnRow.workspace_id == wid, ConversationTurnRow.id == root.turn_id,
        ConversationTurnRow.conversation_id == root.conversation_id,
    ).execution_options(populate_existing=True)
    turn = session.scalar(statement.with_for_update() if lock_turn else statement)
    parent = session.get(ModelRunRow, root.run_id, populate_existing=True)
    conversation = session.get(ConversationRow, root.conversation_id, populate_existing=True)
    if (not parent or not turn or not conversation or turn.run_id != parent.id or
            turn.request_key != parent.request_key or turn.state != "blocked" or turn.blocked_reason != "RUN_PAUSED" or
            parent.state != "paused" or parent.stop_reason != "RUN_PAUSED" or not parent.stop_requested or
            conversation.workspace_id != wid or conversation.owner_principal_id != actor or
            conversation.agent_id != root.agent_id or conversation.assistant_mode or
            conversation.test_agent_version is not None or visible_project_scope(session, wid, conversation.id) or
            not _bound_run_matches(session, root, parent) or not _settled_zero(session, parent) or
            session.get(NativeDecisionRow, (wid, root.turn_id)) is not None or turn.response_text or
            session.scalar(select(ModelRunRow.id).where(ModelRunRow.workspace_id == wid,
                ModelRunRow.resume_from_run_id == parent.id).limit(1)) is not None):
        raise HTTPException(409, "Exact paused, settled and unsent Task Run required")
    message = session.get(ConversationMessageRow, turn.message_id, populate_existing=True)
    if (not message or message.workspace_id != wid or message.conversation_id != conversation.id or
            message.author_principal_id != actor or message.sequence != 1 or message.attachments_json or
            _hash(message.content) != root.prompt_sha256):
        raise HTTPException(409, "Native Task prompt identity changed")
    transcript = reauthorize_and_build_chat_transcript(session, request.app.state.security.settings,
                                                        actor, wid, conversation.id, message.id)
    if transcript.sha256 != parent.context_sha256:
        raise HTTPException(409, "Native Task transcript changed")
    try:
        checkpoint = build_resume_checkpoint(session, parent)
    except ResumeBoundaryError as error:
        raise HTTPException(409, error.code) from None
    # A one-call text-only profile can continue only before the original
    # provider send. A recorded or uncertain send has no remaining allowance.
    if checkpoint.receipts or checkpoint.pending_tool or any(call.state != "not_sent" for call in checkpoint.calls):
        raise HTTPException(409, "No proved-unsent native Task allowance")
    quote = admission_for_agent(session, wid, root.agent_id, output_tokens=payload.output_tokens,
                                model_preset=payload.model_preset)
    skills = prompt_skills_for_agent(session, wid, root.agent_id, "conversation")
    values = {"model_config_sha256": quote.config_sha256, "price_revision_id": quote.price_revision_id,
              "capacity_revision_id": quote.capacity_revision_id, "input_token_bound": quote.input_token_bound,
              "output_token_bound": quote.output_token_bound, "reserved_amount": quote.reservation_amount,
              "currency": quote.currency, "skill_pins_sha256": _hash(skills.pin if skills.revisions else "")}
    if quote.model_call_limit != 1 or any(getattr(root, key) != value for key, value in values.items()):
        raise HTTPException(409, "Checkpoint continuation requires the original reviewed model and allowance")
    digest = _hash(canonical_json({"format": "task-native-continuation/v1", **scope, **values,
                                  "root_run_id": root.run_id, "parent_run_version": parent.version,
                                  "checkpoint_sha256": checkpoint.sha256, "parent_actual": 0,
                                  "root_quote_sha256": root.quote_sha256, "model_preset": payload.model_preset,
                                  "prompt_sha256": root.prompt_sha256}).decode("utf-8"))
    return root, parent, turn, message.content, transcript, skills, quote, checkpoint, digest


def _admit_resume(session, request, wid, mid, tid, actor, payload, key, request_sha):
    from agentic_company.chat_dispatch import frame_chat_text_messages
    from agentic_company.config_run_pins import record_admission_pin
    from agentic_company.conversation_runs import link_queued_run
    from agentic_company.model_runs import prepare_priced_model_run
    from agentic_company.native_continuations import ResumeBoundaryError, resume_context_message
    from agentic_company.run_references import pin_selected_references

    root, parent, turn, _, transcript, skills, quote, checkpoint, digest = _resume_quote(
        session, request, wid, mid, tid, actor, payload, lock_turn=True)
    if (digest != payload.expected_quote_sha256 or checkpoint.sha256 != payload.expected_resume_checkpoint_sha256 or
            quote.reservation_amount != payload.confirm_reservation_amount or quote.currency != payload.budget_unit):
        raise HTTPException(409, "Review the exact checkpoint and remaining reservation")
    if session.scalar(select(ModelRunRow.id).where(ModelRunRow.workspace_id == wid,
                                                  ModelRunRow.request_key == key)) is not None:
        raise HTTPException(409, "Model Run request identity is already in use")
    run = prepare_priced_model_run(session, wid, key, root.agent_id, quote.input_token_bound,
                                   quote.output_token_bound, selection_preset=payload.model_preset)
    run.capacity_revision_id = root.capacity_revision_id
    run.context_sha256 = parent.context_sha256
    run.prompt_skill_pins_json = parent.prompt_skill_pins_json
    run.resume_from_run_id = parent.id
    run.resume_checkpoint_sha256 = checkpoint.sha256
    binding = TaskNativeContinuationRow(run_id=run.id, workspace_id=wid, root_run_id=root.run_id,
                                        parent_run_version=checkpoint.run_version, request_key=key,
                                        request_sha256=request_sha, quote_sha256=digest,
                                        checkpoint_sha256=checkpoint.sha256)
    if not _run_matches(run, {key: getattr(root, key) for key in RUN_FIELDS}, continuation=binding):
        raise HTTPException(409, "Prepared checkpoint Run differs from its reviewed quote")
    messages = pin_selected_references(session, run, wid, actor, None, transcript,
                                        quote.input_token_bound, is_new_run=True, project_id=None)
    session.add(binding)
    session.flush()
    try:
        resume_context_message(session, run, allow_pending_link=True)
    except ResumeBoundaryError as error:
        raise HTTPException(409, error.code) from None
    record_admission_pin(session, run, skills)
    session.flush()
    # Existing link owner verifies reservation, membership and paused lineage.
    # Neither the immutable root nor the Task version/attempt is changed.
    link_queued_run(session, request.app.state.security.settings, actor, wid,
                    root.conversation_id, root.turn_id, run.id)
    frame_chat_text_messages(session, run, messages, quote.input_token_bound, project_id=None, skills=skills)
    return _view(session, root, actor, run_id=run.id)


def _pause_root(session, request, wid, mid, tid, actor, payload):
    from agentic_company.model_runs import request_model_stop
    _, _, _, scope = _scope(session, wid, mid, tid, actor,
                             expected_version=payload.expected_task_version, active_only=True)
    root = session.get(TaskNativeAdmissionRow, payload.run_id, populate_existing=True)
    if (not root or any(getattr(root, key) != value for key, value in scope.items()) or
            root.security_mode != request.app.state.security.settings.mode or _continuation(session, root)):
        raise HTTPException(409, "Current native Task root required")
    status = _view(session, root, actor)
    if status["run_id"] != payload.run_id or not request_model_stop(
            session, wid, payload.run_id, reason="RUN_PAUSED", task_root_pause=True):
        raise HTTPException(409, "Run cannot pause at a safe boundary")
    return _view(session, root, actor)


def register_task_native_routes(app, factory):
    from agentic_company.config_repository import write_actor
    from agentic_company.mission_tasks import lock_task_graph, task_or_404

    @app.get(BASE)
    def native_status(wid: UUID, mid: UUID, tid: UUID, request: Request, response: Response):
        wid, mid, tid = str(wid), str(mid), str(tid)
        actor = request_principal(request)
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            task_or_404(session, wid, mid, tid)
            row = session.scalar(select(TaskNativeAdmissionRow).where(
                TaskNativeAdmissionRow.workspace_id == wid, TaskNativeAdmissionRow.mission_id == mid,
                TaskNativeAdmissionRow.task_id == tid, TaskNativeAdmissionRow.actor == actor,
            ).order_by(TaskNativeAdmissionRow.task_attempt.desc()).limit(1))
            return _view(session, row, actor) if row else None

    @app.post(BASE + "/quote")
    def native_quote(wid: UUID, mid: UUID, tid: UUID, payload: TaskNativeQuote, request: Request, response: Response):
        wid, mid, tid = str(wid), str(mid), str(tid)
        response.headers["Cache-Control"] = "no-store"
        try:
            with factory.begin() as session:
                actor = write_actor(session, request, wid, "edit")
                lock_task_graph(session, mid)
                if payload.resume_from_run_id is not None:
                    root, parent, _, prompt, _, _, quote, checkpoint, digest = _resume_quote(
                        session, request, wid, mid, tid, actor, payload)
                    return {"quote_sha256": digest, "task_version": root.task_version,
                            "task_attempt": root.task_attempt, "agent_id": root.agent_id,
                            "parent_task_id": root.parent_task_id, "prompt": prompt,
                            "plan_sha256": root.plan_sha256, "contract_sha256": root.contract_sha256,
                            "reservation_amount": quote.reservation_amount, "budget_unit": quote.currency,
                            "input_token_bound": quote.input_token_bound, "output_token_bound": quote.output_token_bound,
                            "model_preset": quote.model_preset, "model_call_limit": 1,
                            "resume_from_run_id": parent.id, "resume_checkpoint_sha256": checkpoint.sha256,
                            "parent_settled_amount": 0}
                _, prompt, quote, scope, digest = _quote(session, request, wid, mid, tid, actor, payload)
                return {"quote_sha256": digest, "task_version": scope["task_version"],
                        "task_attempt": scope["task_attempt"], "agent_id": scope["agent_id"],
                        "parent_task_id": scope["parent_task_id"], "prompt": prompt,
                        "plan_sha256": scope["plan_sha256"], "contract_sha256": scope["contract_sha256"],
                        "reservation_amount": quote.reservation_amount, "budget_unit": quote.currency,
                        "input_token_bound": quote.input_token_bound, "output_token_bound": quote.output_token_bound,
                        "model_preset": quote.model_preset, "model_call_limit": 1}
        except OperationalError as error:
            if getattr(error.orig, "sqlite_errorcode", 0) & 255 in {5, 6}:
                raise HTTPException(409, "Task quote is busy; refresh and repeat the request") from None
            raise
        except (ModelRunError, ModelBudgetError, ModelResolutionError, ChatTranscriptError,
                ConversationContextError) as error:
            raise HTTPException(409, error.code) from None

    @app.post(BASE + "/pause")
    def native_pause(wid: UUID, mid: UUID, tid: UUID, payload: TaskNativePause, request: Request):
        wid, mid, tid = str(wid), str(mid), str(tid)
        try:
            with factory.begin() as session:
                if lock_workspace_budget(session, wid) is None:
                    raise HTTPException(409, "Workspace model budget unavailable")
                actor = write_actor(session, request, wid, "edit")
                lock_task_graph(session, mid)
                return _pause_root(session, request, wid, mid, tid, actor, payload)
        except OperationalError as error:
            if getattr(error.orig, "sqlite_errorcode", 0) & 255 in {5, 6}:
                raise HTTPException(409, "Task pause busy; refresh exact Run") from None
            raise
        except (ModelRunError, ModelBudgetError) as error:
            raise HTTPException(409, error.code) from None

    @app.post(BASE + "/rework")
    def native_rework(wid: UUID, mid: UUID, tid: UUID, payload: TaskNativeRework, request: Request):
        wid, mid, tid = str(wid), str(mid), str(tid)
        try:
            with factory.begin() as session:
                if lock_workspace_budget(session, wid) is None:
                    raise HTTPException(409, "Workspace model budget unavailable")
                actor = write_actor(session, request, wid, "edit")
                lock_task_graph(session, mid)
                return _request_rework(session, wid, mid, tid, actor, payload)
        except OperationalError as error:
            if getattr(error.orig, "sqlite_errorcode", 0) & 255 in {5, 6}:
                raise HTTPException(409, "Task rework is busy; refresh saved state") from None
            raise
        except (ModelRunError, ModelBudgetError) as error:
            raise HTTPException(409, error.code) from None

    @app.post(BASE, status_code=202)
    def native_admit(wid: UUID, mid: UUID, tid: UUID, payload: TaskNativeConfirm, request: Request):
        wid, mid, tid = str(wid), str(mid), str(tid)
        try:
            with factory.begin() as session:
                if lock_workspace_budget(session, wid) is None:
                    raise HTTPException(409, "Workspace model budget unavailable")
                actor = write_actor(session, request, wid, "edit")
                lock_task_graph(session, mid)
                return _admit(session, request, wid, mid, tid, actor, payload)
        except IntegrityError:
            raise HTTPException(409, "Concurrent native Task admission; repeat the exact confirmation") from None
        except OperationalError as error:
            if getattr(error.orig, "sqlite_errorcode", 0) & 255 in {5, 6}:
                raise HTTPException(409, "Native Task admission busy; repeat the exact confirmation") from None
            raise
        except (ModelRunError, ModelBudgetError, ModelResolutionError, ChatTranscriptError,
                ConversationContextError, ConversationRunLinkError) as error:
            raise HTTPException(409, getattr(error, "code", "Native Task admission unavailable")) from None
