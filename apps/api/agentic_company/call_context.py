"""Bounded input provenance attached atomically to the provider send fence.

Capture the exact application payload that the worker will send, but retain
only hashes, counts and scoped identities. A fence is an intent, not proof
that a provider received or executed that payload.
"""
from datetime import datetime, timezone
import hashlib
import json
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
        from agentic_company.native_continuations import ResumeBoundaryError, build_resume_checkpoint
        parent = session.get(ModelRunRow, str(resume_from_run_id))
        if parent is None:
            raise ValueError("Resume parent unavailable")
        try:
            checkpoint = build_resume_checkpoint(session, parent)
        except ResumeBoundaryError:
            raise ValueError("Resume checkpoint is no longer current") from None
        if checkpoint.sha256 != resume_checkpoint_sha256:
            raise ValueError("Resume checkpoint changed")
    tool_inputs = []
    for item in messages:
        if not isinstance(item, dict):
            raise ValueError("Invalid message")
        if item.get("role") != "tool":
            continue
        call_id = item.get("tool_call_id")
        if not isinstance(call_id, str) or not 1 <= len(call_id) <= 80:
            raise ValueError("Invalid tool call identity")
        request_key = str(uuid5(NAMESPACE_URL, run.id + ":" + call_id))
        receipt = session.scalar(select(ToolInvocationRow).where(
            ToolInvocationRow.workspace_id == run.workspace_id,
            ToolInvocationRow.run_id == run.id, ToolInvocationRow.request_key == request_key,
        ))
        content = item.get("content")
        if (not receipt or receipt.state != "completed" or not isinstance(content, str) or
                content != receipt.result_json or _text_hash(content) != receipt.result_sha256):
            raise ValueError("Tool context is not backed by its exact receipt")
        tool_inputs.append(ToolContextPin(
            receipt_id=UUID(receipt.id), grant_id=UUID(receipt.grant_id),
            tool_key=receipt.tool_key, request_sha256=receipt.request_sha256,
            result_sha256=receipt.result_sha256, result_utf8_bytes=len(content.encode("utf-8")),
        ))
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
            checkpoint = build_resume_checkpoint(session, parent) if parent else None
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
