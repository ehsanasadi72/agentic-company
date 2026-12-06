"""Typed, fail-closed prerequisite evidence over the existing Mission DAG.

The required evidence kind is part of the exact human-approved plan, not
inferred from a capability, title, Task state, or model response. The current
restricted dispatcher has no authority to inspect document or QA evidence;
its callers must leave non-advisory edges blocked until an authorized dispatch
boundary is implemented. No additional worker database privileges are granted.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from fastapi import HTTPException
from sqlalchemy import select

from agentic_company.db import (
    CollaborationRequestRow, ConversationTurnRow, MissionApprovalRow, MissionRow,
    MissionTaskRow, ProjectMissionLinkRow, ProjectTaskLinkRow,
)

EvidenceKind = Literal["advisory", "reviewed_document", "functional_qa"]
EVIDENCE_KINDS = frozenset(("advisory", "reviewed_document", "functional_qa"))


def declared_kinds(session, task: MissionTaskRow) -> dict[str, str] | None:
    """Read only declared edge kinds, preserving legacy advisory-only plans.

    None means an invalid typed declaration/plan, never a fallback to advice.
    The historical ad-hoc Task path has no typed declarations.
    """
    if not task.mission_id:
        return {}
    mission = session.get(MissionRow, task.mission_id)
    if not mission or mission.workspace_id != task.workspace_id:
        return None
    try:
        raw = json.loads(mission.proposal_json or "{}")
        if not isinstance(raw, dict):
            return None
        entries = raw.get("tasks", [])
        if not isinstance(entries, list):
            return None
        matches = [entry for entry in entries if isinstance(entry, dict)
                   and entry.get("key") == task.task_key]
        if not matches:
            return {}
        if len(matches) != 1:
            return None
        spec = matches[0]
        declarations = spec.get("dependency_evidence", [])
        approval = session.get(MissionApprovalRow, task.mission_id)
        plan_sha = hashlib.sha256(mission.proposal_json.encode()).hexdigest()
        if (not approval or approval.workspace_id != task.workspace_id or
                approval.plan_sha256 != plan_sha or task.plan_sha256 != plan_sha):
            return None
        dependencies = spec.get("depends_on", [])
        if (not isinstance(dependencies, list) or len(dependencies) > 8 or
                any(not isinstance(key, str) or not key or key == task.task_key for key in dependencies) or
                len(set(dependencies)) != len(dependencies) or
                not isinstance(declarations, list) or len(declarations) > 8):
            return None
        result = dict.fromkeys(dependencies, "advisory")
        explicit = set()
        for entry in declarations:
            if not isinstance(entry, dict) or set(entry) != {"prerequisite_key", "kind"}:
                return None
            key, kind = entry["prerequisite_key"], entry["kind"]
            if (not isinstance(key, str) or key not in dependencies or key in explicit or
                    not isinstance(kind, str) or kind not in EVIDENCE_KINDS):
                return None
            explicit.add(key)
            result[key] = kind
        return result
    except (ValueError, TypeError, AttributeError):
        return None


def _projects(session, task: MissionTaskRow) -> set[str]:
    return set(session.scalars(select(ProjectMissionLinkRow.project_id).where(
        ProjectMissionLinkRow.workspace_id == task.workspace_id,
        ProjectMissionLinkRow.mission_id == task.mission_id,
    ))) | set(session.scalars(select(ProjectTaskLinkRow.project_id).where(
        ProjectTaskLinkRow.workspace_id == task.workspace_id,
        ProjectTaskLinkRow.task_id == task.id,
    )))


def _typed_scope(session, task, prerequisite, actor: str) -> bool:
    from agentic_company.project_scope import ProjectScopeError, require_project_executor
    from agentic_company.mission_tasks import require_task_contract

    if (task.plan_sha256 != prerequisite.plan_sha256 or
            task.contract_revision != prerequisite.contract_revision or
            task.contract_sha256 != prerequisite.contract_sha256):
        return False
    try:
        require_task_contract(session, task, task.plan_sha256)
        require_task_contract(session, prerequisite, task.plan_sha256)
        projects = _projects(session, task)
        if projects != _projects(session, prerequisite):
            return False
        for project_id in projects:
            require_project_executor(session, task.workspace_id, project_id, actor)
    except (ProjectScopeError, HTTPException):
        return False
    return True


def reviewed_document(session, task: MissionTaskRow, actor: str, *, projects: set[str]) -> dict | None:
    """Return only current reviewed output identity, not private document text."""
    from agentic_company.managed_artifacts import visible_artifact
    from agentic_company.mission_documents import _document_access, document_bytes
    from agentic_company.mission_delivery_models import MissionDocumentOutputRow, MissionDocumentReviewRow
    from agentic_company.project_scope import ProjectScopeError, require_project_executor, visible_project_scope
    from agentic_company.security_models import WorkspaceMemberRow

    output = session.scalar(select(MissionDocumentOutputRow).where(
        MissionDocumentOutputRow.workspace_id == task.workspace_id,
        MissionDocumentOutputRow.mission_id == task.mission_id,
        MissionDocumentOutputRow.task_id == task.id,
    ).order_by(MissionDocumentOutputRow.revision.desc(), MissionDocumentOutputRow.id).limit(1))
    if not output or output.task_plan_sha256 != task.plan_sha256:
        return None
    try:
        recorded = json.loads(output.source_refs_json)
        if not isinstance(recorded, dict):
            return None
        if "task_delivery" not in recorded and (
                output.turn_id != task.origin_turn_id or output.content_sha256 != task.origin_response_sha256):
            return None
    except (ValueError, TypeError):
        return None
    review = session.scalar(select(MissionDocumentReviewRow).where(
        MissionDocumentReviewRow.workspace_id == task.workspace_id,
        MissionDocumentReviewRow.output_id == output.id,
    ).order_by(MissionDocumentReviewRow.review_version.desc()).limit(1))
    if (not review or review.decision != "accepted" or review.review_version != output.review_version or
            (output.created_by != "local-operator" and review.reviewer == output.created_by) or
            review.expected_revision != output.revision or review.artifact_sha256 != output.content_sha256):
        return None
    turn = session.get(ConversationTurnRow, output.turn_id, populate_existing=True)
    if (not turn or turn.workspace_id != task.workspace_id or turn.response_text is None or
            hashlib.sha256(turn.response_text.encode("utf-8")).hexdigest() != output.content_sha256):
        return None
    try:
        source = visible_project_scope(session, task.workspace_id, output.conversation_id)
        if source is not None and source.project_id not in projects:
            return None
        if review.reviewer != "local-operator":
            member = session.get(WorkspaceMemberRow, (task.workspace_id, review.reviewer), populate_existing=True)
            if not member or member.role not in {"reviewer", "admin"}:
                return None
        for project_id in projects:
            require_project_executor(session, task.workspace_id, project_id, output.created_by)
            require_project_executor(session, task.workspace_id, project_id, review.reviewer)
        artifact = visible_artifact(session, task.workspace_id, output.artifact_id, actor)
        # A dependency may be executed by a different Agent; do not convert a
        # private conversation artifact into shared work through a DAG edge.
        if artifact.visibility != "workspace" or artifact.sha256 != output.content_sha256:
            return None
        if (len(document_bytes(session, output, actor, artifact=artifact)) != output.size_bytes or
                not _document_access(session, output, actor, artifact=artifact)["available"]):
            return None
        if not _document_access(session, output, output.created_by, artifact=artifact)["available"]:
            return None
    except (HTTPException, ProjectScopeError, ValueError, TypeError):
        return None
    return {"output_id": output.id, "revision": output.revision,
            "review_version": review.review_version, "sha256": output.content_sha256}


def dependency_blockers(session, task: MissionTaskRow, dependencies: list[str], *,
                        actor: str | None = None) -> list[dict]:
    from agentic_company.mission_tasks import advisory_proof, task_consultation_delivered

    kinds = declared_kinds(session, task)
    blockers = []
    # An empty or altered materialized edge set must not erase an explicit
    # requirement from the immutable plan. Use a graph-level blocker if its
    # prerequisite has no surviving scoped ID.
    seen_keys = set()
    for depid in dependencies:
        prerequisite = session.get(MissionTaskRow, depid)
        scoped = bool(prerequisite and prerequisite.workspace_id == task.workspace_id and
                      prerequisite.mission_id == task.mission_id)
        if scoped:
            seen_keys.add(prerequisite.task_key)
        kind = kinds.get(prerequisite.task_key, "advisory") if kinds is not None and scoped else None
        reason = None
        if (not prerequisite or prerequisite.workspace_id != task.workspace_id or
                prerequisite.mission_id != task.mission_id):
            reason = "PREREQUISITE_UNAVAILABLE"
        elif kinds is None:
            reason = "DEPENDENCY_DECLARATION_INVALID"
        elif (task.plan_sha256 != prerequisite.plan_sha256 or
              task.contract_revision != prerequisite.contract_revision or
              task.contract_sha256 != prerequisite.contract_sha256):
            reason = "PREREQUISITE_SCOPE_CHANGED"
        elif kind == "advisory":
            if (prerequisite.state != "reviewed" or prerequisite.review_level != "advisory_only" or
                    prerequisite.evidence_kind != "consultation" or not prerequisite.evidence_ref_id or
                    not prerequisite.evidence_sha256):
                reason = "ADVISORY_REVIEW_REQUIRED"
            else:
                request = session.get(CollaborationRequestRow, prerequisite.evidence_ref_id)
                if (not request or request.workspace_id != task.workspace_id or
                        request.mission_id != task.mission_id or
                        request.from_agent_id != prerequisite.owner_agent_id or
                        request.to_agent_id == prerequisite.owner_agent_id or
                        not task_consultation_delivered(session, prerequisite)):
                    reason = "ADVISORY_EVIDENCE_UNAVAILABLE"
                else:
                    try:
                        if advisory_proof(session, request) != prerequisite.evidence_sha256:
                            reason = "ADVISORY_EVIDENCE_CHANGED"
                    except HTTPException:
                        reason = "ADVISORY_EVIDENCE_UNAVAILABLE"
        elif not actor:
            reason = "TYPED_EVIDENCE_AUTHORITY_REQUIRED"
        elif not _typed_scope(session, task, prerequisite, actor):
            reason = "PREREQUISITE_SCOPE_CHANGED"
        elif prerequisite.state in {"cancelled", "needs_changes"}:
            reason = "PREREQUISITE_REWORK_REQUIRED"
        elif kind == "reviewed_document":
            if reviewed_document(session, prerequisite, actor, projects=_projects(session, task)) is None:
                reason = "CURRENT_DOCUMENT_REVIEW_REQUIRED"
        elif kind == "functional_qa":
            from agentic_company.task_qa_bridge import current_task_qa_proof
            proof, blocker = current_task_qa_proof(session, prerequisite)
            if proof is None or proof["review"] is None or proof["review"].verdict != "accepted" or proof["receipt"].functional_tests != "passed":
                reason = blocker or "INDEPENDENT_FUNCTIONAL_QA_REQUIRED"
        else:
            reason = "DEPENDENCY_DECLARATION_INVALID"
        if reason:
            blockers.append({"prerequisite_id": depid, "kind": kind, "code": reason})
    if kinds is None and not dependencies:
        blockers.append({"prerequisite_id": None, "kind": None, "code": "DEPENDENCY_DECLARATION_INVALID"})
    for key in sorted(set(kinds or {}) - seen_keys):
        blockers.append({"prerequisite_id": None, "prerequisite_key": key,
                         "kind": kinds[key], "code": "APPROVED_DEPENDENCY_EDGE_MISSING"})
    return blockers
