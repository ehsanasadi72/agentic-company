"""Resolve an explicitly configured model and reviewed task preset.

This is a local configuration boundary only. It never falls back to another
profile, scrapes live prices, sends inference, or treats discovery as proof.
"""
from dataclasses import dataclass, field
import json
import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from agentic_company.db import (
    AgentModelBindingRow, AgentModelPresetRow, AgentProfileRow,
    ModelConnectionRow, ModelProfileRow,
)
from agentic_company.model_connections import cipher, read_bound_envelope, validate_url


class ModelResolutionError(Exception):
    """A sanitized, stable reason why an agent cannot be resolved."""
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


PRESET_REQUIREMENTS = {
    "economy": (),
    "balanced": (),
    "vision": ("vision",),
    "tool_use": ("tools",),
    "structured_output": ("structured_output",),
}
PRESET_KEYS = frozenset(PRESET_REQUIREMENTS)


@dataclass(frozen=True)
class ModelRuntimeConfig:
    workspace_id: str
    agent_id: str
    agent_version: int
    binding_version: int
    profile_id: str
    profile_version: int
    connection_id: str
    connection_version: int
    provider_kind: str
    transport: str
    base_url: str = field(repr=False)
    model_id: str
    reasoning_effort: str
    timeout_seconds: int
    api_key: str = field(repr=False, compare=False)
    image_input_enabled: bool = False
    response_model_id: str | None = None
    tool_calling_enabled: bool = True
    structured_output_enabled: bool = False
    selection_preset: str = "default"
    selection_preset_version: int = 0

    def public_snapshot(self) -> dict:
        """Credential-free identity and version data pinned to the Run."""
        snapshot = {
            "workspace_id": self.workspace_id, "agent_id": self.agent_id,
            "agent_version": self.agent_version, "binding_version": self.binding_version,
            "profile_id": self.profile_id, "profile_version": self.profile_version,
            "connection_id": self.connection_id, "connection_version": self.connection_version,
            "provider_kind": self.provider_kind, "transport": self.transport,
            "model_id": self.model_id, "reasoning_effort": self.reasoning_effort,
            "timeout_seconds": self.timeout_seconds,
        }
        # Omitted fields retain the historical default snapshot contract.
        if self.image_input_enabled:
            snapshot["image_input_enabled"] = True
        if self.response_model_id is not None:
            snapshot["response_model_id"] = self.response_model_id
        if not self.tool_calling_enabled:
            snapshot["tool_calling_enabled"] = False
        if self.structured_output_enabled:
            snapshot["structured_output_enabled"] = True
        if self.selection_preset != "default":
            snapshot["selection_preset"] = self.selection_preset
            snapshot["selection_preset_version"] = self.selection_preset_version
        return snapshot


def _preset_profile(session: Session, workspace_id: str, agent_id: str, selection_preset: str):
    if selection_preset == "default":
        return None, 0
    if selection_preset not in PRESET_KEYS:
        raise ModelResolutionError("MODEL_PRESET_INVALID")
    row = session.scalar(select(AgentModelPresetRow).where(
        AgentModelPresetRow.workspace_id == workspace_id,
        AgentModelPresetRow.agent_id == agent_id,
        AgentModelPresetRow.preset_key == selection_preset,
    ))
    if not row:
        raise ModelResolutionError("MODEL_PRESET_NOT_CONFIGURED")
    if not row.enabled:
        raise ModelResolutionError("MODEL_PRESET_DISABLED")
    try:
        requirements = json.loads(row.required_capabilities_json)
    except (TypeError, ValueError):
        raise ModelResolutionError("MODEL_PRESET_INVALID") from None
    if requirements != list(PRESET_REQUIREMENTS[selection_preset]):
        raise ModelResolutionError("MODEL_PRESET_INVALID")
    return row, row.version


def _validate_profile_capabilities(profile: ModelProfileRow, selection_preset: str,
                                   required: tuple[str, ...] = ()) -> None:
    if "vision" in required and not profile.image_input_enabled:
        raise ModelResolutionError("MODEL_VISION_UNSUPPORTED")
    if "tools" in required and not profile.tool_calling_enabled:
        raise ModelResolutionError("MODEL_TOOLS_UNSUPPORTED")
    if "structured_output" in required and not profile.structured_output_enabled:
        raise ModelResolutionError("MODEL_STRUCTURED_OUTPUT_UNSUPPORTED")
    if selection_preset == "default" and not profile.enabled:
        raise ModelResolutionError("MODEL_DISABLED")


def resolve_agent_model(session: Session, workspace_id: str, agent_id: str, *,
                        selection_preset: str = "default") -> ModelRuntimeConfig:
    """Resolve without fallback; preset mappings are explicit and versioned."""
    agent = session.get(AgentProfileRow, agent_id)
    if not agent or agent.workspace_id != workspace_id:
        raise ModelResolutionError("AGENT_NOT_FOUND")
    if not agent.enabled:
        raise ModelResolutionError("AGENT_DISABLED")
    binding = session.get(AgentModelBindingRow, agent_id)
    if not binding or binding.workspace_id != workspace_id or not binding.model_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    preset, preset_version = _preset_profile(session, workspace_id, agent_id, selection_preset)
    profile_id = preset.model_profile_id if preset is not None else binding.model_id
    profile = session.get(ModelProfileRow, profile_id)
    if not profile or profile.workspace_id != workspace_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    if not profile.enabled:
        raise ModelResolutionError("MODEL_DISABLED")
    required = PRESET_REQUIREMENTS.get(selection_preset, ())
    _validate_profile_capabilities(profile, selection_preset, required)
    if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", profile.model_id)
            or (profile.response_model_id is not None and not
                re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", profile.response_model_id))
            or profile.reasoning_effort not in {"none", "low", "medium", "high", "xhigh"}
            or not 5 <= profile.timeout_seconds <= 300):
        raise ModelResolutionError("MODEL_INVALID")
    connection = session.get(ModelConnectionRow, profile.connection_id)
    if not connection or connection.workspace_id != workspace_id:
        raise ModelResolutionError("CONNECTION_NOT_CONFIGURED")
    if not connection.enabled:
        raise ModelResolutionError("CONNECTION_DISABLED")
    if profile.connection_version != connection.version:
        raise ModelResolutionError("MODEL_CONNECTION_CHANGED")
    if connection.transport != "openai_chat" or connection.provider_kind not in {"nine_router", "openai_compatible"}:
        raise ModelResolutionError("TRANSPORT_UNSUPPORTED")
    try:
        if validate_url(connection.base_url) != connection.base_url:
            raise ValueError("Noncanonical endpoint")
    except ValueError:
        raise ModelResolutionError("CONNECTION_INVALID") from None
    try:
        secret = read_bound_envelope(cipher(), connection)["api_key"]
    except HTTPException:
        raise ModelResolutionError("CREDENTIAL_UNAVAILABLE") from None
    return ModelRuntimeConfig(
        workspace_id=workspace_id, agent_id=agent_id, agent_version=agent.version,
        binding_version=binding.version, profile_id=profile.id, profile_version=profile.version,
        connection_id=connection.id, connection_version=connection.version,
        provider_kind=connection.provider_kind, transport=connection.transport,
        base_url=connection.base_url, model_id=profile.model_id,
        reasoning_effort=profile.reasoning_effort, timeout_seconds=profile.timeout_seconds,
        api_key=secret, image_input_enabled=profile.image_input_enabled,
        response_model_id=profile.response_model_id, tool_calling_enabled=profile.tool_calling_enabled,
        structured_output_enabled=profile.structured_output_enabled,
        selection_preset=selection_preset, selection_preset_version=preset_version,
    )


def run_selection_preset(run) -> str:
    try:
        snapshot = json.loads(run.config_snapshot_json)
    except (TypeError, ValueError):
        raise ModelResolutionError("RUN_CONFIG_CHANGED") from None
    preset = snapshot.get("selection_preset", "default")
    if not isinstance(preset, str) or preset not in {"default", *PRESET_KEYS}:
        raise ModelResolutionError("MODEL_PRESET_INVALID")
    return preset


def lock_and_resolve_agent_model(session: Session, workspace_id: str, agent_id: str, *,
                                 selection_preset: str = "default") -> ModelRuntimeConfig:
    """Lock the selected provider/profile/binding/preset until dispatch claim commits."""
    def locked(model, *conditions):
        return session.scalar(select(model).where(*conditions).with_for_update()
                              .execution_options(populate_existing=True))

    agent = locked(AgentProfileRow, AgentProfileRow.id == agent_id, AgentProfileRow.workspace_id == workspace_id)
    if not agent:
        raise ModelResolutionError("AGENT_NOT_FOUND")
    binding = session.get(AgentModelBindingRow, agent_id)
    if not binding or binding.workspace_id != workspace_id or not binding.model_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    preset_candidate = None
    if selection_preset == "default":
        model_id = binding.model_id
    else:
        preset_candidate, _ = _preset_profile(session, workspace_id, agent_id, selection_preset)
        model_id = preset_candidate.model_profile_id
    candidate = session.get(ModelProfileRow, model_id)
    if not candidate or candidate.workspace_id != workspace_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    connection_id = candidate.connection_id
    connection = locked(ModelConnectionRow, ModelConnectionRow.id == connection_id,
                        ModelConnectionRow.workspace_id == workspace_id)
    if not connection:
        raise ModelResolutionError("CONNECTION_NOT_CONFIGURED")
    model = locked(ModelProfileRow, ModelProfileRow.id == model_id, ModelProfileRow.workspace_id == workspace_id)
    binding = locked(AgentModelBindingRow, AgentModelBindingRow.agent_id == agent_id,
                     AgentModelBindingRow.workspace_id == workspace_id)
    if not model or model.connection_id != connection_id or not binding:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    if selection_preset != "default":
        # Preset writers serialize on the already locked agent row. Keep worker preset access read-only.
        preset = session.scalar(select(AgentModelPresetRow).where(
            AgentModelPresetRow.workspace_id == workspace_id,
            AgentModelPresetRow.agent_id == agent_id,
            AgentModelPresetRow.preset_key == selection_preset).execution_options(populate_existing=True))
        if (not preset or not preset.enabled or not preset_candidate or
                preset.version != preset_candidate.version or preset.model_profile_id != model_id):
            raise ModelResolutionError("MODEL_PRESET_CHANGED")
    elif binding.model_id != model_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    return resolve_agent_model(session, workspace_id, agent_id, selection_preset=selection_preset)
