"""Bounded input provenance attached atomically to the provider send fence.

Capture the exact application payload that the worker will send, but retain
only hashes, counts and scoped identities. A fence is an intent, not proof
that a provider received or executed that payload.
"""
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from agentic_company.db import ModelRunRow

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from sqlalchemy import select

from agentic_company.tool_models import ToolInvocationRow


MAX_CONTEXT_MANIFEST_BYTES = 16384
MAX_PAYLOAD_BYTES = 8 * 1024 * 1024
MAX_MESSAGES = 224


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _hash(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _text_hash(value: str | None):
    return _hash(value.encode("utf-8")) if value is not None else None


class ToolContextPin(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    receipt_id: UUID
    grant_id: UUID
    tool_key: str = Field(min_length=1, max_length=80)
    request_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    result_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    result_utf8_bytes: StrictInt = Field(ge=1, le=8000)


class CallContextManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    workspace_id: UUID
    run_id: UUID
    agent_id: UUID
    sequence: StrictInt = Field(ge=1, le=4)
    kind: Literal["conversation", "planning", "consultation"]
    payload_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    messages_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    tools_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    payload_utf8_bytes: StrictInt = Field(ge=1, le=MAX_PAYLOAD_BYTES)
    message_count: StrictInt = Field(ge=1, le=MAX_MESSAGES)
    tool_choice: Literal["auto", "none"] | None = None
    tool_count: StrictInt = Field(ge=0, le=3)
    input_token_bound: StrictInt = Field(ge=1, le=10000000)
    output_token_bound: StrictInt = Field(ge=1, le=10000000)
    context_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    config_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    prompt_skills_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    reference_preview_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    attachment_manifest_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    native_policy_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    resume_from_run_id: UUID | None = None
    resume_checkpoint_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    tool_inputs: tuple[ToolContextPin, ...] = Field(max_length=3)

    @model_validator(mode="after")
    def consistent(self):
        if ((self.resume_from_run_id is None) != (self.resume_checkpoint_sha256 is None) or
                (self.resume_from_run_id is not None and self.resume_from_run_id == self.run_id)):
            raise ValueError("Invalid resume checkpoint identity")
        if len(self.tool_inputs) != self.sequence - 1:
            raise ValueError("Missing or repeated tool context")
        if len({item.receipt_id for item in self.tool_inputs}) != len(self.tool_inputs):
            raise ValueError("Repeated tool receipt")
        if (self.tools_sha256 is None) != (self.tool_count == 0):
            raise ValueError("Invalid tool schema identity")
        return self

    def canonical_bytes(self):
        payload = self.model_dump(mode="json")
        # Preserve the byte identity of manifests written before resume lineage
        # fields existed. New manifests explicitly set both fields, including null.
        if ("resume_from_run_id" not in self.model_fields_set and
                "resume_checkpoint_sha256" not in self.model_fields_set):
            payload.pop("resume_from_run_id", None)
            payload.pop("resume_checkpoint_sha256", None)
        return _canonical(payload)


def _linked_tool_inputs(session, run, sequence):
    """Return exact ordered preceding call fences and pins, not arbitrary Run receipts."""
    from agentic_company.model_run_calls import call_rows

    previous = [call for call in call_rows(session, run) if call.sequence < sequence]
    if [call.sequence for call in previous] != list(range(1, sequence)):
        raise ValueError("Missing prior call fence")
    result = []
    for call in previous:
        if (call.state != "recorded" or not call.tool_invocation_id or
                not isinstance(call.tool_call_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", call.tool_call_id) or
                not isinstance(call.tool_proposal_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", call.tool_proposal_sha256)):
            raise ValueError("Prior tool proposal or receipt is not linked")
        receipt = session.scalar(select(ToolInvocationRow).where(
            ToolInvocationRow.id == call.tool_invocation_id,
            ToolInvocationRow.workspace_id == run.workspace_id,
            ToolInvocationRow.run_id == run.id,
            ToolInvocationRow.request_key == str(uuid5(NAMESPACE_URL, f"{run.id}:{call.tool_call_id}")),
        ).execution_options(populate_existing=True))
        if (not receipt or receipt.state != "completed" or receipt.tool_key != call.tool_key or
                not isinstance(receipt.result_json, str) or
                _text_hash(receipt.result_json) != receipt.result_sha256):
            raise ValueError("Tool context is not backed by its exact linked receipt")
        pin = ToolContextPin(
            receipt_id=UUID(receipt.id), grant_id=UUID(receipt.grant_id),
            tool_key=receipt.tool_key, request_sha256=receipt.request_sha256,
            result_sha256=receipt.result_sha256,
            result_utf8_bytes=len(receipt.result_json.encode("utf-8")),
        )
        result.append((call, receipt, pin))
    if len({item[2].receipt_id for item in result}) != len(result):
        raise ValueError("Repeated tool receipt")
    return result


def _unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate tool argument key")
        result[key] = value
    return result


def _verified_tool_messages(session, run, sequence, messages):
    from agentic_company.model_run_calls import tool_proposal_digest
    from agentic_company.tool_registry import READ_TOOL_INPUTS, function_name

    linked = _linked_tool_inputs(session, run, sequence)
    suffix_length = 2 * len(linked)
    prefix_end = len(messages) - suffix_length
    if prefix_end < 1:
        raise ValueError("Missing original context")
    if any(not isinstance(item, dict) for item in messages):
        raise ValueError("Invalid message")
    if any(item.get("role") == "tool" or item.get("tool_calls") or item.get("function_call")
           for item in messages[:prefix_end]):
        raise ValueError("Unexpected tool context outside the ordered continuation")
    pins = []
    for index, (call, receipt, pin) in enumerate(linked):
        # The next payload extends the exact previous text framing. A matching
        # receipt alone must not permit replacing the original admitted inputs.
        prior_manifest = checked_call_context(run, call)
        if (prior_manifest is None or
                prior_manifest.messages_sha256 != _hash(_canonical(messages[:prefix_end + 2 * index]))):
            raise ValueError("Prior provider message framing differs")
        assistant, tool = messages[prefix_end + 2 * index:prefix_end + 2 * index + 2]
        proposals = assistant.get("tool_calls")
        if (set(assistant) != {"role", "content", "tool_calls"} or
                assistant["role"] != "assistant" or assistant["content"] is not None or
                not isinstance(proposals, list) or len(proposals) != 1 or
                not isinstance(proposals[0], dict)):
            raise ValueError("Missing exact assistant tool proposal")
        proposal = proposals[0]
        function = proposal.get("function")
        if (set(proposal) != {"id", "type", "function"} or proposal["id"] != call.tool_call_id or
                proposal["type"] != "function" or not isinstance(function, dict) or
                set(function) != {"name", "arguments"} or call.tool_key not in READ_TOOL_INPUTS or
                function["name"] != function_name(call.tool_key) or
                not isinstance(function["arguments"], str) or len(function["arguments"].encode("utf-8")) > 8192):
            raise ValueError("Tool proposal identity differs")
        arguments = json.loads(function["arguments"], object_pairs_hook=_unique_pairs)
        normalized = READ_TOOL_INPUTS[call.tool_key].model_validate(arguments).model_dump(mode="json")
        if (function["arguments"] != _canonical(normalized).decode("utf-8") or
                tool_proposal_digest(call.tool_key, normalized) != call.tool_proposal_sha256):
            raise ValueError("Tool proposal arguments differ from recorded fence")
        if (set(tool) != {"role", "tool_call_id", "content"} or tool["role"] != "tool" or
                tool["tool_call_id"] != call.tool_call_id or tool["content"] != receipt.result_json):
            raise ValueError("Tool result differs from linked receipt")
        pins.append(pin)
    return tuple(pins)


def capture_call_context(session, run, sequence, payload, kind):
    """Use only the server-built payload and recorded tool receipts."""
    from agentic_company.model_run_calls import run_call_limit

    messages = payload["messages"]
    tools = payload.get("tools", [])
    raw = _canonical(payload)
    limit = run_call_limit(run)
    if (not isinstance(messages, list) or not 1 <= len(messages) <= MAX_MESSAGES or
            not isinstance(tools, list) or len(tools) > 3 or len(raw) > MAX_PAYLOAD_BYTES or
            not run.input_token_bound or not run.output_token_bound or not limit or
            run.input_token_bound % limit or run.output_token_bound % limit or
            payload.get("max_completion_tokens") != run.output_token_bound // limit):
        raise ValueError("Invalid context bounds")
    config = json.loads(run.config_snapshot_json)
    if payload.get("model") != config.get("model_id"):
        raise ValueError("Model payload differs from the admitted configuration")
    resume_from_run_id = UUID(run.resume_from_run_id) if run.resume_from_run_id else None
    resume_checkpoint_sha256 = run.resume_checkpoint_sha256
    if resume_from_run_id is not None:
        from agentic_company.native_continuations import ResumeBoundaryError, resume_context_message
        try:
            expected_resume = resume_context_message(session, run)
        except ResumeBoundaryError:
            raise ValueError("Resume checkpoint is no longer current") from None
        if sum(item == expected_resume for item in messages) != 1:
            raise ValueError("Exact continuation checkpoint is missing from the sent context")
    tool_inputs = _verified_tool_messages(session, run, sequence, messages)
    manifest = CallContextManifest(
        workspace_id=UUID(run.workspace_id), run_id=UUID(run.id), agent_id=UUID(run.agent_id),
        sequence=sequence, kind=kind, payload_sha256=_hash(raw),
        messages_sha256=_hash(_canonical(messages)),
        tools_sha256=_hash(_canonical(tools)) if tools else None,
        payload_utf8_bytes=len(raw), message_count=len(messages),
        tool_choice=payload.get("tool_choice"), tool_count=len(tools),
        input_token_bound=run.input_token_bound // limit,
        output_token_bound=run.output_token_bound // limit,
        context_sha256=run.context_sha256,
        config_sha256=_text_hash(run.config_snapshot_json),
        prompt_skills_sha256=_text_hash(run.prompt_skill_pins_json),
        reference_preview_sha256=run.reference_preview_sha256,
        attachment_manifest_sha256=run.attachment_manifest_sha256,
        native_policy_sha256=run.native_policy_sha256,
        resume_from_run_id=resume_from_run_id,
        resume_checkpoint_sha256=resume_checkpoint_sha256,
        tool_inputs=tuple(tool_inputs),
    )
    encoded = manifest.canonical_bytes()
    if len(encoded) > MAX_CONTEXT_MANIFEST_BYTES:
        raise ValueError("Context manifest too large")
    return encoded.decode("utf-8"), _hash(encoded)


def checked_call_context(run, call):
    """Reject corrupt or mismatched metadata; do not reconstruct old payloads."""
    from agentic_company.model_run_calls import run_call_limit

    raw, digest = call.context_manifest_json, call.context_manifest_sha256
    if raw is None and digest is None:
        return None
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_CONTEXT_MANIFEST_BYTES:
        raise ValueError("Invalid context manifest")
    encoded = raw.encode("utf-8")
    if _hash(encoded) != digest:
        raise ValueError("Context manifest integrity failed")
    manifest = CallContextManifest.model_validate_json(raw)
    limit = run_call_limit(run)
    if (manifest.canonical_bytes() != encoded or str(manifest.workspace_id) != run.workspace_id or
            call.workspace_id != run.workspace_id or str(manifest.run_id) != run.id or call.run_id != run.id or
            str(manifest.agent_id) != run.agent_id or manifest.sequence != call.sequence or
            not 1 <= call.sequence <= limit or
            manifest.context_sha256 != run.context_sha256 or
            manifest.config_sha256 != _text_hash(run.config_snapshot_json) or
            manifest.prompt_skills_sha256 != _text_hash(run.prompt_skill_pins_json) or
            manifest.reference_preview_sha256 != run.reference_preview_sha256 or
            manifest.attachment_manifest_sha256 != run.attachment_manifest_sha256 or
            manifest.native_policy_sha256 != run.native_policy_sha256 or
            manifest.resume_from_run_id != (UUID(run.resume_from_run_id) if run.resume_from_run_id else None) or
            manifest.resume_checkpoint_sha256 != run.resume_checkpoint_sha256 or
            manifest.input_token_bound * limit != run.input_token_bound or
            manifest.output_token_bound * limit != run.output_token_bound):
        raise ValueError("Context identity changed")
    return manifest


def _current_tool_inputs(session, run, manifest, project_id):
    from agentic_company.chat_tool_grant import require_active_chat_grant
    from agentic_company.native_work_policy import checked_native_work_policy
    from agentic_company.run_capabilities import validate_pinned_capabilities
    from agentic_company.tool_invocation import _read_receipt_is_current

    linked = _linked_tool_inputs(session, run, manifest.sequence)
    if tuple(item[2] for item in linked) != manifest.tool_inputs:
        return False
    policy = checked_native_work_policy(run)
    grants = {}
    if policy is not None:
        grants, _ = validate_pinned_capabilities(session, run, policy.manifest, lock=False)
    elif run.tool_grant_id:
        grant = require_active_chat_grant(session, run.workspace_id, run.agent_id,
                                          run.tool_grant_id, allow_exhausted=True)
        grants[grant.tool_key] = grant
    for item in manifest.tool_inputs:
        grant = grants.get(item.tool_key)
        if not grant or grant.id != str(item.grant_id):
            return False
        receipt = session.get(ToolInvocationRow, str(item.receipt_id), populate_existing=True)
        if (not receipt or receipt.workspace_id != run.workspace_id or receipt.run_id != run.id or
                receipt.grant_id != grant.id or receipt.tool_key != item.tool_key or
                receipt.request_sha256 != item.request_sha256 or receipt.result_sha256 != item.result_sha256 or
                not isinstance(receipt.result_json, str) or
                len(receipt.result_json.encode("utf-8")) != item.result_utf8_bytes or
                not _read_receipt_is_current(session, run.workspace_id, grant.id, receipt, project_id)):
            return False
    return True


def authorized_call_contexts(session, run, calls, initial_context):
    """Only expose context evidence after existing private context reauthorization."""
    from agentic_company.model_runs import ModelRunError
    from agentic_company.project_scope import ProjectScopeError

    result = []
    current = initial_context.get("state") == "current"
    project_id = initial_context.get("scope", {}).get("project_id")
    if current and run.resume_from_run_id:
        from agentic_company.native_continuations import ResumeBoundaryError, build_resume_checkpoint
        parent = session.get(ModelRunRow, run.resume_from_run_id)
        try:
            checkpoint = build_resume_checkpoint(session, parent) if (
                parent and parent.workspace_id == run.workspace_id and parent.agent_id == run.agent_id
            ) else None
        except ResumeBoundaryError:
            checkpoint = None
        if checkpoint is None or checkpoint.sha256 != run.resume_checkpoint_sha256:
            current = False
    for call in calls:
        if call.workspace_id != run.workspace_id or call.run_id != run.id:
            continue
        view = {"sequence": call.sequence, "send_state": "unknown" if
                call.state == "started" and run.state == "unknown" else call.state}
        if call.context_manifest_json is None and call.context_manifest_sha256 is None:
            result.append({**view, "availability": "not_recorded"})
            continue
        if not current:
            result.append({**view, "availability": "unavailable", "reason": "CONTEXT_SCOPE_CHANGED"})
            continue
        try:
            manifest = checked_call_context(run, call)
            if manifest is None or manifest.kind == "consultation" or not _current_tool_inputs(
                    session, run, manifest, project_id):
                raise ValueError("Context inputs unavailable")
            result.append({**view, "availability": "current",
                           "manifest_sha256": call.context_manifest_sha256,
                           **manifest.model_dump(mode="json")})
        except (ValueError, TypeError, AttributeError, HTTPException, ModelRunError, ProjectScopeError):
            result.append({**view, "availability": "unavailable", "reason": "CALL_CONTEXT_CHANGED"})
    return result
