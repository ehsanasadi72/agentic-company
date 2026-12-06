"""Server-side read-capability bundles; never a source of new grants.

TOOL-01 builds immutable capability bundles from explicitly approved grant
IDs. Native admission persists the exact bundle with its work policy.
The legacy single-grant path remains independently supported.
"""
from datetime import datetime, timezone
import hashlib
import json
from typing import Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_serializer, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from agentic_company.agent_knowledge_policy import effective_knowledge
from agentic_company.harness_profiles import HarnessName, HarnessProfile, profile_for, require_canonical_profile
from agentic_company.chat_tool_grant import require_active_chat_grant
from agentic_company.db import (
    AgentProfileRow, ConversationRow, ConversationTurnRow, ModelRunRow, WorkspaceRow,
)
from agentic_company.model_run_calls import CALL_PROTOCOL, MAX_MODEL_CALLS, call_rows, run_call_limit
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
    remaining_calls: StrictInt = Field(ge=0, le=20)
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
    harness_profile: HarnessProfile | None = None
    resume_checkpoint_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")

    @model_serializer(mode="wrap")
    def serialize_manifest(self, handler):
        value = handler(self)
        # Preserve the exact canonical bytes of historical unprofiled bundles.
        if self.harness_profile is None:
            value.pop("harness_profile", None)
        if self.resume_checkpoint_sha256 is None:
            value.pop("resume_checkpoint_sha256", None)
        return value

    @model_validator(mode="after")
    def validate_bundle(self):
        if (self.project_id is None) != (self.project_executor_version is None):
            raise ValueError("Project and executor revision must be pinned together")
        keys = [pin.tool_key for pin in self.capabilities]
        if keys != sorted(set(keys)):
            raise ValueError("Each read tool must have exactly one unambiguous grant")
        if len({pin.grant_id for pin in self.capabilities}) != len(keys):
            raise ValueError("Duplicate grant")
        maximum = MAX_MODEL_CALLS
        if self.harness_profile is not None:
            require_canonical_profile(self.harness_profile)
            if not keys or not set(keys) <= set(self.harness_profile.allowed_tools):
                raise ValueError("Harness does not permit the selected read tools")
            maximum = min(maximum, self.harness_profile.max_model_calls)
        maximum = min(maximum, 1 + sum(pin.remaining_calls for pin in self.capabilities))
        if self.resume_checkpoint_sha256 is None:
            if self.model_call_limit != maximum or any(pin.remaining_calls == 0 for pin in self.capabilities):
                raise ValueError("Invalid initial bundle call limit")
        elif not keys or self.model_call_limit > maximum:
            raise ValueError("Invalid continuation bundle call limit")
        return self

    def canonical_json(self) -> str:
        return json.dumps(self.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), allow_nan=False)

    @property
    def sha256(self) -> str:
        return _digest(self.canonical_json())

    def provider_tools(self) -> list[dict]:
        """Only registered function schemas; never send grant IDs or authority."""
        return [function_schema(pin.tool_key) for pin in self.capabilities
                if self.model_call_limit > 1 and pin.remaining_calls > 0]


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


def _locked_grants(session, workspace_id, agent_id, ids, *, lock=True):
    """Use a stable grant-lock order inside the caller's admission transaction."""
    if not ids:
        return []
    query = select(ToolGrantRow).where(
        ToolGrantRow.workspace_id == workspace_id, ToolGrantRow.agent_id == agent_id,
        ToolGrantRow.id.in_(ids)
    ).order_by(ToolGrantRow.id).execution_options(populate_existing=True)
    rows = list(session.scalars(query.with_for_update() if lock else query))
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
    # The bundle is an explicitly reviewed finite source envelope. Preserve
    # broader Workspace-visible Knowledge grants on the legacy single-grant
    # path, but do not silently admit them to a new capability bundle.
    if effective is None:
        raise ModelRunError("TOOL_BUNDLE_SOURCE_SCOPE_REQUIRED")
    return tuple(sorted(UUID(item) for item in effective))


def resolve_run_capabilities(session: Session, workspace_id: str, agent_id: str,
                             conversation_id: str, actor_principal_id: str,
                             approved_grant_ids: tuple[str, ...] | list[str], *,
                             lock: bool = True,
                             harness_name: HarnessName | None = None) -> RunCapabilityManifest:
    """Resolve explicit operator-approved IDs, not model-proposed authority.

    Preview with lock=False after the authenticated Workspace admission check.
    Admission must hold normal budget/turn locks and use lock=True. The caller
    owns commit/rollback. This function performs no provider calls or writes.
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
    for row in _locked_grants(session, workspace_id, agent_id, ids, lock=lock):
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
    try:
        profile = profile_for(harness_name) if harness_name is not None else None
    except ValueError:
        raise ModelRunError("HARNESS_PROFILE_INVALID") from None
    if profile is not None and (not pins or not {pin.tool_key for pin in pins} <= set(profile.allowed_tools)):
        raise ModelRunError("HARNESS_TOOL_SCOPE_UNSUPPORTED")
    maximum = min(MAX_MODEL_CALLS, profile.max_model_calls) if profile is not None else MAX_MODEL_CALLS
    return RunCapabilityManifest(
        workspace_id=UUID(workspace_id), agent_id=UUID(agent_id),
        conversation_id=UUID(conversation_id), actor_principal_id=actor_principal_id,
        project_id=UUID(project_id) if project_id else None,
        project_executor_version=member.version if member else None,
        knowledge_policy_revision=agent.knowledge_policy_revision,
        capabilities=tuple(sorted(pins, key=lambda pin: pin.tool_key)),
        model_call_limit=min(maximum, 1 + sum(pin.remaining_calls for pin in pins)),
        harness_profile=profile,
    )


def same_capability_authority(left: RunCapabilityManifest, right: RunCapabilityManifest) -> bool:
    """A continuation may consume allowance, not change its reviewed authority."""
    def identity(manifest):
        value = manifest.model_dump(mode="json")
        value.pop("model_call_limit")
        value.pop("resume_checkpoint_sha256", None)
        for pin in value["capabilities"]:
            pin.pop("remaining_calls")
        return value

    return (identity(left) == identity(right) and
            right.model_call_limit <= left.model_call_limit and
            (right.resume_checkpoint_sha256 is not None or
             right.model_call_limit == left.model_call_limit) and
            all(after.remaining_calls <= before.remaining_calls
                for before, after in zip(left.capabilities, right.capabilities, strict=True)))


def resume_manifest_matches_checkpoint(parent, child, checkpoint):
    """Check durable limits against recorded sends and completed receipts."""
    if not same_capability_authority(parent, child):
        return False
    if child.resume_checkpoint_sha256 is None:
        # Preserve the meaning of older, exact-limit continuation records.
        return parent.model_call_limit == child.model_call_limit
    if child.resume_checkpoint_sha256 != checkpoint.sha256:
        return False
    consumed = {}
    for receipt in checkpoint.receipts:
        consumed[receipt.grant_id] = consumed.get(receipt.grant_id, 0) + 1
    remaining_sends = parent.model_call_limit - sum(call.state == "recorded" for call in checkpoint.calls)
    return (child.model_call_limit == min(
                remaining_sends, 1 + sum(pin.remaining_calls for pin in child.capabilities)
            ) and
            all(after.remaining_calls <= before.remaining_calls - consumed.get(str(before.grant_id), 0)
                for before, after in zip(parent.capabilities, child.capabilities, strict=True)))


def resolve_turn_capabilities(session, turn, workspace_id, agent_id, conversation_id,
                              actor, approved_grant_ids, *, lock=True, harness_name=None):
    """Use one server-owned continuation envelope instead of fresh grant authority."""
    if (turn is None or turn.state != "blocked" or turn.blocked_reason != "RUN_PAUSED"):
        return resolve_run_capabilities(session, workspace_id, agent_id, conversation_id,
                                        actor, approved_grant_ids, lock=lock,
                                        harness_name=harness_name)
    from agentic_company.native_continuations import ResumeBoundaryError, build_resume_checkpoint
    from agentic_company.native_work_policy import checked_native_work_policy

    parent = session.get(ModelRunRow, turn.run_id, populate_existing=True) if turn.run_id else None
    if (not parent or turn.workspace_id != workspace_id or turn.conversation_id != conversation_id or
            parent.workspace_id != workspace_id or parent.agent_id != agent_id or
            parent.request_key != turn.request_key or parent.state != "paused" or parent.resume_from_run_id):
        raise ModelRunError("RESUME_REVIEW_REQUIRED")
    policy = checked_native_work_policy(parent, turn=turn, require_current=True)
    if policy is None:
        raise ModelRunError("RESUME_REVIEW_REQUIRED")
    manifest = policy.manifest
    try:
        ids = tuple(str(UUID(str(item))) for item in approved_grant_ids)
    except (TypeError, ValueError, AttributeError):
        raise ModelRunError("TOOL_BUNDLE_INVALID") from None
    if (len(ids) != len(set(ids)) or set(ids) != {str(pin.grant_id) for pin in manifest.capabilities} or
            str(manifest.conversation_id) != conversation_id or manifest.actor_principal_id != actor or
            harness_name != (manifest.harness_profile.name if manifest.harness_profile else None)):
        raise ModelRunError("RESUME_REVIEW_REQUIRED")
    grants, counts = validate_pinned_capabilities(session, parent, manifest, lock=lock)
    try:
        checkpoint = build_resume_checkpoint(
            session, parent, project_id=str(manifest.project_id) if manifest.project_id else None)
    except ResumeBoundaryError:
        raise ModelRunError("RESUME_REVIEW_REQUIRED") from None
    remaining_sends = manifest.model_call_limit - sum(call.state == "recorded" for call in checkpoint.calls)
    if remaining_sends < 1:
        raise ModelRunError("RESUME_REVIEW_REQUIRED")
    pins = []
    for pin in manifest.capabilities:
        grant = grants[pin.tool_key]
        remaining = min(pin.remaining_calls - counts.get(grant.id, 0), grant.max_calls - grant.used_calls)
        pins.append(pin.model_copy(update={"remaining_calls": remaining}))
    value = manifest.model_dump(mode="python")
    value.update(capabilities=tuple(pins),
                 model_call_limit=min(remaining_sends, 1 + sum(pin.remaining_calls for pin in pins)),
                 resume_checkpoint_sha256=checkpoint.sha256)
    result = RunCapabilityManifest.model_validate(value)
    if not resume_manifest_matches_checkpoint(manifest, result, checkpoint):
        raise ModelRunError("RESUME_REVIEW_REQUIRED")
    return result


def _historical_parent_turn(session, run, manifest):
    """Resolve only the exact relinked Turn of a paused, read-only parent.

    This is inspection/recovery authority, never a way to dispatch an old Run.
    The actual continuation still checks the exact checkpoint digest.
    """
    if run.state != "paused" or run.stop_reason != "RUN_PAUSED" or run.resume_from_run_id:
        return None
    children = list(session.scalars(select(ModelRunRow).where(
        ModelRunRow.workspace_id == run.workspace_id,
        ModelRunRow.resume_from_run_id == run.id,
    ).limit(2).execution_options(populate_existing=True)))
    if len(children) != 1:
        return None
    child = children[0]
    if (child.agent_id != run.agent_id or not child.resume_checkpoint_sha256 or
            child.context_sha256 != run.context_sha256 or
            child.config_snapshot_json != run.config_snapshot_json):
        return None
    turn = session.scalar(select(ConversationTurnRow).where(
        ConversationTurnRow.workspace_id == run.workspace_id,
        ConversationTurnRow.run_id == child.id,
        ConversationTurnRow.conversation_id == str(manifest.conversation_id),
    ).execution_options(populate_existing=True))
    if turn is None:
        return None
    from agentic_company.native_work_policy import checked_native_work_policy
    parent_policy = checked_native_work_policy(run)
    child_policy = checked_native_work_policy(child, turn=turn)
    if (parent_policy is None or child_policy is None or
            parent_policy.manifest.sha256 != manifest.sha256 or
            str(parent_policy.turn_id) != turn.id or
            not same_capability_authority(parent_policy.manifest, child_policy.manifest)):
        return None
    return turn


def validate_pinned_capabilities(session: Session, run: ModelRunRow,
                                 manifest: RunCapabilityManifest, *,
                                 lock: bool = True, require_initial: bool = False):
    """Revalidate all pins and return the currently eligible grants and counts.

    The caller owns Workspace membership authorization. Historical inspection
    uses a read-only query; admission/dispatch retain the grant locks through
    their respective transaction. An exhausted member is not a new grant.
    """
    wid, aid, cid = map(str, (manifest.workspace_id, manifest.agent_id, manifest.conversation_id))
    if (run.workspace_id != wid or run.agent_id != aid or
            run_call_limit(run) != manifest.model_call_limit):
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    turn = session.scalar(select(ConversationTurnRow).where(
        ConversationTurnRow.workspace_id == wid, ConversationTurnRow.run_id == run.id,
        ConversationTurnRow.conversation_id == cid))
    if turn is None and not lock and not require_initial:
        turn = _historical_parent_turn(session, run, manifest)
    if not turn:
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    agent = _conversation_agent(session, wid, aid, cid, manifest.actor_principal_id)
    if (any(pin.tool_key in KNOWLEDGE_READ_KEYS for pin in manifest.capabilities) and
            agent.knowledge_policy_revision != manifest.knowledge_policy_revision):
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    ids = tuple(str(pin.grant_id) for pin in manifest.capabilities)
    _locked_grants(session, wid, aid, ids, lock=lock)
    project_id = str(manifest.project_id) if manifest.project_id else None
    grants = {}
    counts = dict(session.execute(select(ToolInvocationRow.grant_id, func.count()).where(
        ToolInvocationRow.workspace_id == wid, ToolInvocationRow.run_id == run.id
    ).group_by(ToolInvocationRow.grant_id)).all())
    if (not set(counts) <= set(ids) or
            any(counts.get(str(pin.grant_id), 0) > pin.remaining_calls for pin in manifest.capabilities) or
            sum(counts.values()) > manifest.model_call_limit - 1):
        raise ModelRunError("TOOL_BUNDLE_EXHAUSTED")
    for pin in manifest.capabilities:
        grant = require_active_chat_grant(session, wid, aid, str(pin.grant_id), allow_exhausted=True)
        scope, member = validate_project_conversation(session, wid, cid, manifest.actor_principal_id, grant=grant)
        validate_project_run(session, wid, run.id, cid, manifest.actor_principal_id, grant=grant)
        if ((scope.project_id if scope else None) != project_id or
                (member.version if member else None) != manifest.project_executor_version or
                grant.tool_key != pin.tool_key or grant.tool_version != pin.tool_version or
                grant.version != pin.grant_version or _digest(grant.scope_json) != pin.scope_sha256 or
                _utc(grant.expires_at) != pin.expires_at or
                _effective_source_ids(session, wid, aid, project_id, grant) != pin.knowledge_source_ids):
            raise ModelRunError("TOOL_BUNDLE_CHANGED")
        if require_initial:
            live_remaining = grant.max_calls - grant.used_calls
            if (counts or (live_remaining < pin.remaining_calls if manifest.resume_checkpoint_sha256
                           else live_remaining != pin.remaining_calls)):
                raise ModelRunError("TOOL_BUNDLE_CHANGED")
        grants[pin.tool_key] = grant
    return grants, counts


def eligible_tool_keys(session: Session, run: ModelRunRow, manifest: RunCapabilityManifest,
                       *, require_initial=False) -> tuple[str, ...]:
    grants, counts = validate_pinned_capabilities(session, run, manifest, require_initial=require_initial)
    if sum(counts.values()) >= manifest.model_call_limit - 1:
        return ()
    return tuple(pin.tool_key for pin in manifest.capabilities
                 if grants[pin.tool_key].used_calls < grants[pin.tool_key].max_calls
                 and counts.get(str(pin.grant_id), 0) < pin.remaining_calls)


def resolve_pinned_read_grant(session: Session, run_id: str,
                              manifest: RunCapabilityManifest, expected_sha256: str,
                              proposed_function: str, *, request_key: str | None = None,
                              proposal_sha256: str | None = None) -> ToolGrantRow:
    """Resolve a model's function against the durable, server-owned manifest.

    A recorded identical request may revalidate its own receipt even after its
    allowance is exhausted. The invocation still checks the exact arguments
    and result digest. No replay can create another receipt or increase limits.
    """
    if not isinstance(manifest, RunCapabilityManifest) or manifest.sha256 != expected_sha256:
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    selected = next((pin for pin in manifest.capabilities
                     if function_name(pin.tool_key) == proposed_function), None)
    if selected is None:
        raise ModelRunError("TOOL_PROPOSAL_INVALID")
    run = session.scalar(select(ModelRunRow).where(
        ModelRunRow.workspace_id == str(manifest.workspace_id), ModelRunRow.id == run_id
    ).with_for_update().execution_options(populate_existing=True))
    if not run or run.state != "dispatching":
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    from agentic_company.native_work_policy import checked_native_work_policy
    policy = checked_native_work_policy(run, require_current=True)
    if policy is None or policy.manifest.sha256 != manifest.sha256:
        raise ModelRunError("TOOL_BUNDLE_CHANGED")
    grants, counts = validate_pinned_capabilities(session, run, policy.manifest)
    chosen = grants[selected.tool_key]
    # The bundle permits only the exact recorded provider proposal, not
    # arbitrary function arguments or a caller-invented request key.
    calls = call_rows(session, run)
    if (run.stop_requested or run.dispatch_protocol != CALL_PROTOCOL or
            not request_key or not proposal_sha256):
        raise ModelRunError("TOOL_BUNDLE_CALL_FENCE_REQUIRED")
    matching = [call for call in calls if call.state == "recorded" and call.tool_call_id
                and str(uuid5(NAMESPACE_URL, f"{run.id}:{call.tool_call_id}")) == request_key]
    if len(matching) != 1:
        raise ModelRunError("TOOL_BUNDLE_CALL_FENCE_REQUIRED")
    fence = matching[0]
    if fence.tool_key != selected.tool_key or fence.tool_proposal_sha256 != proposal_sha256:
        raise ModelRunError("TOOL_PROPOSAL_INVALID")
    prior = session.scalar(select(ToolInvocationRow).where(
        ToolInvocationRow.workspace_id == run.workspace_id,
        ToolInvocationRow.request_key == request_key))
    if prior is not None:
        if (prior.run_id != run.id or prior.grant_id != chosen.id or
                prior.tool_key != selected.tool_key or prior.state != "completed" or
                fence.tool_invocation_id != prior.id):
            raise ModelRunError("TOOL_REQUEST_CONFLICT")
        return chosen
    if (len(calls) != sum(counts.values()) + 1 or
            any(call.state != "recorded" for call in calls) or
            fence.sequence != len(calls) or fence.tool_invocation_id is not None):
        raise ModelRunError("TOOL_BUNDLE_CALL_FENCE_REQUIRED")
    if (chosen.used_calls >= chosen.max_calls or
            counts.get(chosen.id, 0) >= selected.remaining_calls or
            sum(counts.values()) >= manifest.model_call_limit - 1):
        raise ModelRunError("TOOL_BUNDLE_EXHAUSTED")
    return chosen
