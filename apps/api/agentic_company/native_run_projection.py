"""Versioned, read-only views of an already authorized private model Run.

Model state, provider call receipts and business outcomes keep their own meaning.
These projections neither admit work nor reconstruct missing historical events.
"""
from datetime import datetime, timezone
import json
import re

from sqlalchemy import select

from agentic_company.db import (
    ModelCapacityRevisionRow, ModelPriceRevisionRow, ProjectRow, SkillRevisionRow,
)
from agentic_company.model_budgets import reservation_amounts
from agentic_company.model_run_calls import call_evidence, can_stop_model_run
from agentic_company.model_unknown_close import closure_source
from agentic_company.project_scope import (
    ProjectScopeError, require_project_member, visible_project_scope,
)
from agentic_company.project_scope_models import ProjectRunRow
from agentic_company.run_events import ModelRunStateEventRow


SCHEMA_VERSION = 1
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
SAFE_REASONS = frozenset({
    "PROVIDER_OUTCOME_UNKNOWN", "USAGE_EXCEEDS_BOUND", "PROVIDER_NOT_SENT",
    "REFERENCE_INVALID", "PROJECT_SCOPE_INVALID", "RUN_CANCELLED", "RUN_PAUSED",
    "RUN_PAUSED_REQUESTED", "RUN_CANCELLED_REQUESTED",
    "ATTACHMENT_INVALID", "SKILL_CONTEXT_TOO_LARGE", "RUN_PROMPT_SKILLS_CHANGED",
    "ACTIVE_SKILL_INTEGRITY_FAILED", "NATIVE_DECISION_CONTEXT_TOO_LARGE",
    "RESUME_REVIEW_REQUIRED", "RESUME_CHECKPOINT_CHANGED", "RESUME_CONTEXT_CHANGED",
    "RESUME_AUTHORITY_CHANGED", "TOOL_CONTINUATION_STOPPED", "TOOL_SOURCE_INVALID",
    "UNKNOWN_RESERVATION_RECONCILED", "UNKNOWN_RESERVATION_CHARGED_FULL",
})


def safe_reason(value):
    """Only named runtime reasons belong in the semantic projection."""
    return value if isinstance(value, str) and value in SAFE_REASONS else None


def model_run_scope(session, workspace_id, turn, run, owner):
    if turn.workspace_id != workspace_id or run.workspace_id != workspace_id or turn.run_id != run.id:
        raise ValueError("RUN_PROJECTION_SCOPE_MISMATCH")
    scope = {"conversation_id": turn.conversation_id, "turn_id": turn.id}
    binding = session.get(ProjectRunRow, run.id)
    if not binding or binding.workspace_id != workspace_id or binding.conversation_id != turn.conversation_id:
        return scope
    try:
        project_scope = visible_project_scope(session, workspace_id, turn.conversation_id)
        if not project_scope:
            return scope
        project_id = session.scalar(select(ProjectRow.id).where(
            ProjectRow.workspace_id == workspace_id, ProjectRow.id == project_scope.project_id))
        if not project_id:
            return scope
        member = require_project_member(session, workspace_id, project_id, owner)
        if binding.executor_version == member.version:
            scope["project_id"] = project_id
    except ProjectScopeError:
        pass
    return scope


def _input_refs(session, run):
    refs = {}
    for name in ("context_sha256", "attachment_manifest_sha256", "reference_preview_sha256"):
        value = getattr(run, name)
        if isinstance(value, str) and SHA256.fullmatch(value):
            refs[name] = value
    for name, model in (("capacity_revision_id", ModelCapacityRevisionRow),
                        ("price_revision_id", ModelPriceRevisionRow)):
        value = getattr(run, name)
        if value and session.scalar(select(model.id).where(
                model.workspace_id == run.workspace_id, model.id == value)):
            refs[name] = value
    from agentic_company.native_work_policy import checked_native_work_policy
    from agentic_company.model_runs import ModelRunError
    try:
        policy = checked_native_work_policy(run)
        if policy is not None:
            refs["native_work_policy"] = {
                "schema_version": policy.schema_version, "sha256": policy.sha256,
                "quote_sha256": policy.quote_sha256, "model_call_limit": policy.model_call_limit,
                "max_tool_calls": policy.max_tool_calls, "expires_at": policy.expires_at.isoformat(),
                "max_wall_seconds": policy.max_wall_seconds, "effect": policy.effect,
                **({"harness_profile": policy.manifest.harness_profile.model_dump(mode="json")}
                   if policy.manifest.harness_profile else {}),
            }
    except ModelRunError:
        pass
    raw = run.prompt_skill_pins_json
    if not raw or len(raw) > 8192:
        return refs
    try:
        pin = json.loads(raw)
        if (not isinstance(pin, dict) or pin.get("scope") not in {"conversation", "planning", "consultation"}
                or not isinstance(pin.get("revisions"), list) or len(pin["revisions"]) > 3):
            return refs
        revisions = []
        seen = set()
        for item in pin["revisions"]:
            if (not isinstance(item, dict) or not isinstance(item.get("revision_id"), str)
                    or type(item.get("version")) is not int or item["version"] < 1
                    or type(item.get("generation")) is not int or item["generation"] < 1
                    or not isinstance(item.get("content_sha256"), str)
                    or not SHA256.fullmatch(item["content_sha256"])):
                continue
            revision_id = item["revision_id"]
            if revision_id in seen:
                continue
            found = session.scalar(select(SkillRevisionRow.id).where(
                SkillRevisionRow.workspace_id == run.workspace_id,
                SkillRevisionRow.id == revision_id, SkillRevisionRow.version == item["version"],
                SkillRevisionRow.content_sha256 == item["content_sha256"]))
            if found:
                revisions.append({key: item[key] for key in (
                    "revision_id", "version", "content_sha256", "generation")})
                seen.add(revision_id)
        if revisions:
            refs["prompt_skills"] = {"scope": pin["scope"], "revisions": revisions}
    except (TypeError, ValueError):
        pass
    return refs


def model_run_view(session, workspace_id, turn, run, owner, *, calls, reservation,
                   unknown_close, can_edit):
    """Use only scoped durable references, never prompt/configuration payloads."""
    scope = model_run_scope(session, workspace_id, turn, run, owner)
    current_event = session.scalar(select(ModelRunStateEventRow).where(
        ModelRunStateEventRow.workspace_id == workspace_id, ModelRunStateEventRow.run_id == run.id,
        ModelRunStateEventRow.run_version == run.version).order_by(ModelRunStateEventRow.id.desc()).limit(1))
    reason = safe_reason(current_event.reason) if current_event else None
    if reason is None:
        reason = safe_reason(turn.blocked_reason)
    scoped_calls = sorted((call for call in calls if call.workspace_id == workspace_id and call.run_id == run.id),
                          key=lambda call: call.sequence)
    cost_ref = None
    if reservation and reservation.workspace_id == workspace_id and reservation.run_id == run.id:
        close = unknown_close if (unknown_close and unknown_close.workspace_id == workspace_id
                                  and unknown_close.run_id == run.id) else None
        cost_ref = {"kind": "model_reservation", "run_id": run.id, "reservation_id": reservation.id,
                    "state": reservation.state, "currency": "USD", **reservation_amounts(reservation),
                    "source": closure_source(close) if close else "administrator_declared_price"}
    from agentic_company.work_outputs import research_output_for_run

    research_output = research_output_for_run(session, workspace_id, turn, run, owner)
    return {
        "schema_version": SCHEMA_VERSION, "workspace_id": workspace_id, "run_kind": "model",
        "run_id": run.id, "run_version": run.version, "scope": scope,
        "state": run.state, "reason": reason, "observed_at": datetime.now(timezone.utc),
        "supported_controls": ["pause", "cancel"] if can_edit and can_stop_model_run(run, scoped_calls) else [],
        "input_refs": _input_refs(session, run),
        "call_refs": [{"ref_id": f"model_call:{run.id}:{item['sequence']}", **item}
                      for item in call_evidence(run, scoped_calls)],
        # An authorized live research export is not a persisted document revision.
        "output_refs": [research_output] if research_output else [], "cost_ref": cost_ref,
    }


def model_state_events(workspace_id, run_id, scope, rows):
    """One projection per actual row; retain its cursor and recorded timestamp."""
    return [{
        "schema_version": SCHEMA_VERSION, "workspace_id": workspace_id,
        "event_id": f"model_state:{row.id}", "cursor": row.id, "occurred_at": row.created_at,
        "run_kind": "model", "run_id": run_id, "run_version": row.run_version,
        "scope": scope, "kind": "run_state", "state": row.state, "reason": safe_reason(row.reason),
    } for row in rows if row.workspace_id == workspace_id and row.run_id == run_id]
