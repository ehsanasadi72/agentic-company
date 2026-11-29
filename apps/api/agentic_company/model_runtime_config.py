"""Resolve a stored agent model selection without starting an execution.

This is a local configuration boundary only. Network egress, inference, budgets,
run persistence and post-resolution revalidation are separate requirements.
"""
from dataclasses import dataclass, field
import re

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from agentic_company.db import AgentModelBindingRow, AgentProfileRow, ModelConnectionRow, ModelProfileRow
from agentic_company.model_connections import cipher, read_bound_envelope, validate_url


class ModelResolutionError(Exception):
    """A sanitized, stable reason why an agent cannot be resolved."""
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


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

    def public_snapshot(self) -> dict:
        """Only non-credential identity and version data, not an inference result."""
        snapshot = {"workspace_id": self.workspace_id, "agent_id": self.agent_id,
                "agent_version": self.agent_version, "binding_version": self.binding_version,
                "profile_id": self.profile_id, "profile_version": self.profile_version,
                "connection_id": self.connection_id, "connection_version": self.connection_version,
                "provider_kind": self.provider_kind, "transport": self.transport,
                "model_id": self.model_id, "reasoning_effort": self.reasoning_effort,
                "timeout_seconds": self.timeout_seconds}
        # Omitted fields mean safe defaults, including on existing queued runs.
        if self.image_input_enabled:
            snapshot["image_input_enabled"] = True
        if self.response_model_id is not None:
            snapshot["response_model_id"] = self.response_model_id
        return snapshot


def resolve_agent_model(session: Session, workspace_id: str, agent_id: str) -> ModelRuntimeConfig:
    """Resolve without fallback. Caller must revalidate on execution, never cache as authority."""
    agent = session.get(AgentProfileRow, agent_id)
    if not agent or agent.workspace_id != workspace_id:
        raise ModelResolutionError("AGENT_NOT_FOUND")
    if not agent.enabled:
        raise ModelResolutionError("AGENT_DISABLED")
    binding = session.get(AgentModelBindingRow, agent_id)
    if not binding or binding.workspace_id != workspace_id or not binding.model_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    profile = session.get(ModelProfileRow, binding.model_id)
    if not profile or profile.workspace_id != workspace_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    if not profile.enabled:
        raise ModelResolutionError("MODEL_DISABLED")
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
    return ModelRuntimeConfig(workspace_id=workspace_id, agent_id=agent_id, agent_version=agent.version,
        binding_version=binding.version, profile_id=profile.id, profile_version=profile.version,
        connection_id=connection.id, connection_version=connection.version, provider_kind=connection.provider_kind,
        transport=connection.transport, base_url=connection.base_url, model_id=profile.model_id,
        reasoning_effort=profile.reasoning_effort, timeout_seconds=profile.timeout_seconds, api_key=secret,
        image_input_enabled=profile.image_input_enabled, response_model_id=profile.response_model_id)


def lock_and_resolve_agent_model(session: Session, workspace_id: str, agent_id: str) -> ModelRuntimeConfig:
    """Lock configuration rows until the caller commits a dispatch claim.

    On PostgreSQL, existing configuration mutations acquire conflicting row locks.
    This does not revoke a claim already committed or authorize a provider call.
    """
    def locked(model, *conditions):
        return session.scalar(select(model).where(*conditions).with_for_update()
                              .execution_options(populate_existing=True))

    agent = locked(AgentProfileRow, AgentProfileRow.id == agent_id, AgentProfileRow.workspace_id == workspace_id)
    if not agent:
        raise ModelResolutionError("AGENT_NOT_FOUND")
    binding = session.get(AgentModelBindingRow, agent_id)
    if not binding or binding.workspace_id != workspace_id or not binding.model_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    # Read identifiers first, then use the same provider-before-profile-before-binding
    # lock order as the configuration mutation endpoints.
    candidate = session.get(ModelProfileRow, binding.model_id)
    if not candidate or candidate.workspace_id != workspace_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    connection_id, model_id = candidate.connection_id, candidate.id
    connection = locked(ModelConnectionRow, ModelConnectionRow.id == connection_id,
                        ModelConnectionRow.workspace_id == workspace_id)
    if not connection:
        raise ModelResolutionError("CONNECTION_NOT_CONFIGURED")
    model = locked(ModelProfileRow, ModelProfileRow.id == model_id, ModelProfileRow.workspace_id == workspace_id)
    binding = locked(AgentModelBindingRow, AgentModelBindingRow.agent_id == agent_id,
                     AgentModelBindingRow.workspace_id == workspace_id)
    if not model or model.connection_id != connection_id or not binding or binding.model_id != model_id:
        raise ModelResolutionError("MODEL_NOT_CONFIGURED")
    return resolve_agent_model(session, workspace_id, agent_id)
