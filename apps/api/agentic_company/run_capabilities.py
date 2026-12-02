"""Server-side read-capability bundles; never a source of new grants.

TOOL-01 builds an immutable, bounded manifest from explicitly approved grant
IDs. RUN-02 owns durable admission binding, and RUN-03 owns multi-tool
dispatch. The existing single-grant request and worker paths are unchanged.
"""
from datetime import datetime, timezone
import hashlib
import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agentic_company.agent_knowledge_policy import effective_knowledge
from agentic_company.chat_tool_grant import require_active_chat_grant
from agentic_company.db import (
    AgentProfileRow, ConversationRow, ConversationTurnRow, ModelRunRow, WorkspaceRow,
)
from agentic_company.model_run_calls import MAX_MODEL_CALLS, run_call_limit
from agentic_company.model_runs import ModelRunError
from agentic_company.project_scope import validate_project_conversation, validate_project_run
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow
from agentic_company.tool_registry import (
    KNOWLEDGE_READ_KEYS, READ_TOOL_INPUTS, TOOLS, function_name, function_schema,
    granted_knowledge_scope,
)


MAX_CAPABILITIES = MAX_MODEL_CALLS - 1


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class ReadCapabilityPin(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    grant_id: UUID
    tool_key: str = Field(min_length=1, max_length=80)
    tool_version: StrictInt = Field(ge=1)
    grant_version: StrictInt = Field(ge=1)
    scope_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expires_at: datetime
    remaining_calls: StrictInt = Field(ge=1, le=20)
    knowledge_source_ids: tuple[UUID, ...] | None = Field(default=None, max_length=32)

    @model_validator(mode="after")
    def validate_pin(self):
        spec = TOOLS.get(self.tool_key)
        if not spec or spec.effect != "read" or self.tool_key not in READ_TOOL_INPUTS:
            raise ValueError("Unsupported read capability")
        if self.expires_at.tzinfo is None:
            raise ValueError("Capability expiry must be timezone aware")
        if self.knowledge_source_ids is not None:
            if self.tool_key not in KNOWLEDGE_READ_KEYS:
                raise ValueError("Knowledge scope is only valid for knowledge tools")
            if tuple(sorted(set(self.knowledge_source_ids))) != self.knowledge_source_ids:
                raise ValueError("Knowledge source IDs must be unique and sorted")
        return self


class RunCapabilityManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal[1] = 1
    workspace_id: UUID
    agent_id: UUID
    conversation_id: UUID
    actor_principal_id: str = Field(min_length=1, max_length=64)
    project_id: UUID | None = None
    project_executor_version: StrictInt | None = Field(default=None, ge=1)
    knowledge_policy_revision: StrictInt = Field(ge=0)
    capabilities: tuple[ReadCapabilityPin, ...] = Field(max_length=MAX_CAPABILITIES)
    model_call_limit: StrictInt = Field(ge=1, le=MAX_MODEL_CALLS)

    @model_validator(mode="after")
    def validate_bundle(self):
        if (self.project_id is None) != (self.project_executor_version is None):
            raise ValueError("Project and executor revision must be pinned together")
        keys = [pin.tool_key for pin in self.capabilities]
        if keys != sorted(set(keys)):
            raise ValueError("Each read tool must have exactly one unambiguous grant")
        if len({pin.grant_id for pin in self.capabilities}) != len(keys):
            raise ValueError("Duplicate grant")
        if self.model_call_limit != min(
            MAX_MODEL_CALLS, 1 + sum(pin.remaining_calls for pin in self.capabilities)
        ):
            raise ValueError("Invalid bundle call limit")
        return self

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), allow_nan=False)

    @property
    def sha256(self) -> str:
        return _digest(self.canonical_json())

    def provider_tools(self) -> list[dict]:
        """Only registered function schemas; never send grant IDs or authority."""
        return [function_schema(pin.tool_key) for pin in self.capabilities]


def _conversation_agent(session, workspace_id, agent_id, conversation_id, actor):
    workspace = session.get(WorkspaceRow, workspace_id, populate_existing=True)
    conversation = session.get(ConversationRow, conversation_id, populate_existing=True)
    agent = session.get(AgentProfileRow, agent_id, populate_existing=True)
    if (not workspace or workspace.archived_at is not None or not conversation or
            conversation.workspace_id != workspace_id or conversation.agent_id != agent_id or
            conversation.owner_principal_id != actor or not agent or
            agent.workspace_id != workspace_id or not agent.enabled):
        raise ModelRunError("TOOL_GRANT_UNAVAILABLE")
    return agent


def _locked_grants(session, workspace_id, agent_id, ids):
    """Use a stable grant-lock order inside the caller's admission transaction."""
    if not ids:
        return []
    rows = list(session.scalars(select(ToolGrantRow).where(
        ToolGrantRow.workspace_id == workspace_id, ToolGrantRow.agent_id == agent_id,
        ToolGrantRow.id.in_(ids)
    ).order_by(ToolGrantRow.id).with_for_update().execution_options(populate_existing=True)))
    if len(rows) != len(ids):
        raise ModelRunError("TOOL_GRANT_UNAVAILABLE")
    return rows


def _effective_source_ids(session, workspace_id, agent_id, project_id, row):
    if row.tool_key not in KNOWLEDGE_READ_KEYS:
        return None
    effective = effective_knowledge(session, workspace_id, agent_id, project_id).sources
    scope = granted_knowledge_scope(row.scope_json)
    if scope is not None:
        explicit = frozenset(map(str, scope.source_ids))
        effective = explicit if effective is None else explicit & effective
    # None preserves the existing workspace-visible legacy read restriction;
    # it does not mean access to private sources or arbitrary tools.
    return None if effective is None else tuple(sorted(UUID(item) for item in effective))


def resolve_run_capabilities(session: Session, workspace_id: str, agent_id: str,
                             conversation_id: str, actor_principal_id: str,
                             approved_grant_ids: tuple[str, ...] | list[str]) -> RunCapabilityManifest:
    """Resolve explicit operator-approved IDs, not model-proposed authority.

    Call only after the existing authenticated Workspace admission check and
    with the normal budget/turn locks held. The caller owns commit/rollback.
    This function performs no provider calls, writes or reservations.
    """
    if not isinstance(approved_grant_ids, (list, tuple)) or len(approved_grant_ids) > MAX_CAPABILITIES:
        raise ModelRunError("TOOL_BUNDLE_INVALID")
    try:
        if any(not isinstance(item, str) for item in approved_grant_ids):
            raise ValueError("Invalid grant ID")
        ids = tuple(str(UUID(item)) for item in approved_grant_ids)
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate grant")
    except (ValueError, TypeError, AttributeError):
        raise ModelRunError("TOOL_BUNDLE_INVALID") from None

    agent = _conversation_agent(session, workspace_id, agent_id, conversation_id, actor_principal_id)
    scope, member = validate_project_conversation(session, workspace_id, conversation_id, actor_principal_id)
    project_id = scope.project_id if scope else None
    pins = []
    for row in _locked_grants(session, workspace_id, agent_id, ids):
        grant = require_active_chat_grant(session, workspace_id, agent_id, row.id)
        validate_project_conversation(session, workspace_id, conversation_id, actor_principal_id, grant=grant)
        pins.append(ReadCapabilityPin(
            grant_id=UUID(grant.id), tool_key=grant.tool_key,
            tool_version=grant.tool_version, grant_version=grant.version,
            scope_sha256=_digest(grant.scope_json), expires_at=_utc(grant.expires_at),
            remaining_calls=grant.max_calls - grant.used_calls,
            knowledge_source_ids=_effective_source_ids(session, workspace_id, agent_id, project_id, grant),
        ))
    if len({pin.tool_key for pin in pins}) != len(pins):
        raise ModelRunError("TOOL_BUNDLE_AMBIGUOUS")
    return RunCapabilityManifest(
        workspace_id=UUID(workspace_id), agent_id=UUID(agent_id),
        conversation_id=UUID(conversation_id), actor_principal_id=actor_principal_id,
        project_id=UUID(project_id) if project_id else None,
        project_executor_version=member.version if member else None,
        knowledge_policy_revision=agent.knowledge_policy_revision,
        capabilities=tuple(sorted(pins, key=lambda pin: pin.tool_key)),
        model_call_limit=min(MAX_MODEL_CALLS, 1 + sum(pin.remaining_calls for pin in pins)),
    )


def resolve_pinned_read_grant(session: Session, run_id: str,
                              manifest: RunCapabilityManifest, expected_sha256: str,
                              proposed_function: str) -> ToolGrantRow:
    """Resolve a model's function name against a trusted admitted manifest.

    The expected digest must come from the server's persisted Run policy,
    never a request or model output. The caller must reauthorize Workspace
    membership and retain the transaction through the ordinary invocation.
    No grant ID supplied by the model is accepted. A changed or revoked pin
    fails closed even when the proposed function itself is still available.
    """
    if not isinstance(manifest, RunCapabilityManifest) or manifest.sha256 != expected_sha256:
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    selected = next((pin for pin in manifest.capabilities
                     if function_name(pin.tool_key) == proposed_function), None)
    if selected is None:
        raise ModelRunError("TOOL_PROPOSAL_INVALID")
    wid, aid, cid = map(str, (manifest.workspace_id, manifest.agent_id, manifest.conversation_id))
    run = session.scalar(select(ModelRunRow).where(
        ModelRunRow.workspace_id == wid, ModelRunRow.id == run_id
    ).with_for_update().execution_options(populate_existing=True))
    if (not run or run.agent_id != aid or run.state != "dispatching" or
            run_call_limit(run) != manifest.model_call_limit):
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    turn = session.scalar(select(ConversationTurnRow).where(
        ConversationTurnRow.workspace_id == wid, ConversationTurnRow.run_id == run_id,
        ConversationTurnRow.conversation_id == cid))
    if not turn:
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    agent = _conversation_agent(session, wid, aid, cid, manifest.actor_principal_id)
    if (any(pin.tool_key in KNOWLEDGE_READ_KEYS for pin in manifest.capabilities) and
            agent.knowledge_policy_revision != manifest.knowledge_policy_revision):
        raise ModelRunError("TOOL_BUNDLE_CHANGED")

    ids = tuple(str(pin.grant_id) for pin in manifest.capabilities)
    _locked_grants(session, wid, aid, ids)
    project_id = str(manifest.project_id) if manifest.project_id else None
    chosen = None
    for pin in manifest.capabilities:
        grant = require_active_chat_grant(session, wid, aid, str(pin.grant_id), allow_exhausted=True)
        scope, member = validate_project_conversation(session, wid, cid, manifest.actor_principal_id, grant=grant)
        validate_project_run(session, wid, run_id, cid, manifest.actor_principal_id, grant=grant)
        if ((scope.project_id if scope else None) != project_id or
                (member.version if member else None) != manifest.project_executor_version or
                grant.tool_key != pin.tool_key or grant.tool_version != pin.tool_version or
                grant.version != pin.grant_version or _digest(grant.scope_json) != pin.scope_sha256 or
                _utc(grant.expires_at) != pin.expires_at or
                _effective_source_ids(session, wid, aid, project_id, grant) != pin.knowledge_source_ids):
            raise ModelRunError("TOOL_BUNDLE_CHANGED")
        if pin == selected:
            chosen = grant
    if chosen is None or chosen.used_calls >= chosen.max_calls:
        raise ModelRunError("TOOL_GRANT_UNAVAILABLE")
    # The Run lock serializes receipt accounting. Do not allow replenished
    # grants or another bundle member to enlarge the admitted call ceiling.
    counts = dict(session.execute(select(ToolInvocationRow.grant_id, func.count()).where(
        ToolInvocationRow.workspace_id == wid, ToolInvocationRow.run_id == run_id
    ).group_by(ToolInvocationRow.grant_id)).all())
    if (not set(counts) <= set(ids) or
            any(counts.get(str(pin.grant_id), 0) > pin.remaining_calls for pin in manifest.capabilities) or
            counts.get(chosen.id, 0) >= selected.remaining_calls or
            sum(counts.values()) >= manifest.model_call_limit - 1):
        raise ModelRunError("TOOL_BUNDLE_EXHAUSTED")
    return chosen
