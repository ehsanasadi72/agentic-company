"""Scoped references to existing work outputs, never a new artifact store.

DEL-01 projects legacy records with their real byte or receipt identities.
A collection read does not generate an export, approve work or create a
document revision. Existing detail/download routes remain authoritative.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request, Response
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import (
    AssistantActionReceiptRow, ConversationRow,
    ConversationTurnRow, GitWorktreeRow, MissionApprovalRow, MissionExecutionRow,
    MissionPatchDraftRow, MissionRow, MissionTaskRow, MissionTaskWorkReportRow,
    ModelBudgetReservationRow, ModelRunRow, ProjectRow, QAAuditRow,
    RepositoryCheckoutRow, TaskDeliveryRow, WorkspaceRow,
)
from agentic_company.managed_artifacts import verified_content, visible_artifact
from agentic_company.mission_documents import MissionDocumentOutputRow
from agentic_company.project_scope import (
    ProjectScopeError, require_project_member, visible_project_scope,
)
from agentic_company.project_scope_models import (
    ProjectConversationRow, ProjectExecutorRow, ProjectRunRow,
)
from agentic_company.qa_routes import verified_proposal
from agentic_company.research_briefs import research_brief_context
from agentic_company.security_models import WorkspaceMemberRow
from agentic_company.task_qa_flow import TaskQAJobRow, TaskQAReviewRow
from agentic_company.task_qa_registry import TaskQAReceiptRow

SCHEMA_VERSION = 1
MAX_PAGE = 100
MAX_RECEIPT_BYTES = 65536
MAX_CODE_BYTES = 1024 * 1024
KINDS = (
    "task_report", "code_proposal", "applied_edit", "static_qa",
    "functional_qa", "research_brief", "document",
)
RANK = {kind: index for index, kind in enumerate(KINDS)}
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
MODELS = {
    "task_report": MissionTaskWorkReportRow,
    "code_proposal": MissionPatchDraftRow,
    "applied_edit": MissionExecutionRow,
    "static_qa": QAAuditRow,
    "functional_qa": TaskQAJobRow,
    "research_brief": ConversationTurnRow,
    "document": MissionDocumentOutputRow,
}


def _hash(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _is_hash(value) -> bool:
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _canonical(value, *, ascii_only=False) -> bytes:
    return json.dumps(value, sort_keys=True, ensure_ascii=ascii_only,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _json_receipt(raw: str) -> dict:
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_RECEIPT_BYTES:
        raise ValueError("Invalid receipt size")
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise ValueError("Duplicate receipt field")
            value[key] = item
        return value

    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError("Invalid receipt")
    return value


def _code_content(value, digest) -> int:
    if not isinstance(value, str) or not _is_hash(digest):
        raise ValueError("Missing code content")
    raw = value.encode("utf-8")
    if len(raw) > MAX_CODE_BYTES or _hash(raw) != digest:
        raise ValueError("Code content integrity failed")
    return len(raw)


@dataclass(frozen=True)
class OutputScope:
    workspace_id: str
    actor: str
    mission_id: str | None
    task_id: str | None
    conversation_id: str | None

    @property
    def fingerprint(self) -> str:
        # A cursor is not a permission token. All access is checked again.
        return _hash(_canonical([SCHEMA_VERSION, self.workspace_id, self.actor,
                                 self.mission_id, self.task_id, self.conversation_id]))


def _scoped(session, model, key, wid):
    row = session.get(model, key, populate_existing=True)
    return row if row is not None and row.workspace_id == wid else None


def _conversation(session, scope):
    row = _scoped(session, ConversationRow, scope.conversation_id, scope.workspace_id)
    if not row or row.owner_principal_id != scope.actor:
        raise HTTPException(404, "Conversation not found")
    try:
        project = visible_project_scope(session, scope.workspace_id, row.id)
        if project:
            require_project_member(session, scope.workspace_id, project.project_id, scope.actor)
    except ProjectScopeError:
        raise HTTPException(404, "Conversation not found") from None
    return row


def _conversation_missions(scope):
    return select(AssistantActionReceiptRow.target_id).join(
        ConversationTurnRow,
        and_(ConversationTurnRow.workspace_id == AssistantActionReceiptRow.workspace_id,
             ConversationTurnRow.id == AssistantActionReceiptRow.turn_id),
    ).where(
        AssistantActionReceiptRow.workspace_id == scope.workspace_id,
        ConversationTurnRow.conversation_id == scope.conversation_id,
    )


def _origin_matches(session, task, scope):
    if not task.origin_turn_id:
        return False
    turn = _scoped(session, ConversationTurnRow, task.origin_turn_id, scope.workspace_id)
    try:
        return bool(turn and turn.conversation_id == scope.conversation_id and
                    isinstance(turn.response_text, str) and
                    _hash(turn.response_text.encode("utf-8")) == task.origin_response_sha256)
    except UnicodeError:
        return False


def _validate_scope(session, scope):
    if not session.get(WorkspaceRow, scope.workspace_id):
        raise HTTPException(404, "Workspace not found")
    mission = _scoped(session, MissionRow, scope.mission_id, scope.workspace_id) if scope.mission_id else None
    if scope.mission_id and not mission:
        raise HTTPException(404, "Mission not found")
    task = _scoped(session, MissionTaskRow, scope.task_id, scope.workspace_id) if scope.task_id else None
    if scope.task_id and not task:
        raise HTTPException(404, "Task not found")
    if task and mission and task.mission_id != mission.id:
        raise HTTPException(404, "Task not found")
    if task and task.mission_id and not _scoped(session, MissionRow, task.mission_id, scope.workspace_id):
        raise HTTPException(404, "Task not found")
    if scope.conversation_id:
        _conversation(session, scope)
        linked_mission = scope.mission_id or (task.mission_id if task else None)
        if linked_mission:
            linked = session.scalar(_conversation_missions(scope).where(
                AssistantActionReceiptRow.target_id == linked_mission).limit(1))
            if not linked:
                raise HTTPException(404, "Conversation work link not found")
        elif task and not _origin_matches(session, task, scope):
            raise HTTPException(404, "Conversation work link not found")
    return task


@dataclass(frozen=True)
class Candidate:
    kind: str
    source_id: str
    created_at: datetime

    @property
    def key(self):
        return _utc(self.created_at), RANK[self.kind], self.source_id


def _cursor(scope, candidate):
    value = [SCHEMA_VERSION, scope.fingerprint, _utc(candidate.created_at).isoformat(),
             candidate.kind, candidate.source_id]
    return base64.urlsafe_b64encode(_canonical(value)).decode("ascii").rstrip("=")


def _decode_cursor(scope, after):
    if after is None:
        return None
    try:
        if not isinstance(after, str) or not 1 <= len(after) <= 512:
            raise ValueError()
        if not re.fullmatch(r"[A-Za-z0-9_-]+", after):
            raise ValueError()
        decoded = json.loads(base64.b64decode(after + "=" * (-len(after) % 4),
                                              altchars=b"-_", validate=True))
        if (not isinstance(decoded, list) or len(decoded) != 5 or
                type(decoded[0]) is not int or decoded[0] != SCHEMA_VERSION or
                decoded[1] != scope.fingerprint or decoded[3] not in RANK or
                str(UUID(decoded[4])) != decoded[4]):
            raise ValueError()
        timestamp = datetime.fromisoformat(decoded[2])
        if timestamp.tzinfo is None:
            raise ValueError()
        return Candidate(decoded[3], decoded[4], _utc(timestamp))
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
        raise HTTPException(422, "Invalid output cursor for this scope") from None


def _stream(session, statement, kind, id_col, time_col, after, limit):
    if after:
        # The global key is (timestamp, source-kind rank, source ID), descending.
        earlier = time_col < after.created_at
        if RANK[kind] < RANK[after.kind]:
            earlier = or_(earlier, time_col == after.created_at)
        elif kind == after.kind:
            earlier = or_(earlier, and_(time_col == after.created_at, id_col < after.source_id))
        statement = statement.where(earlier)
    return [Candidate(kind, source_id, _utc(created_at)) for source_id, created_at in
            session.execute(statement.order_by(time_col.desc(), id_col.desc()).limit(limit + 1))]


def _mission_conditions(scope, model):
    conditions = [
        model.workspace_id == scope.workspace_id,
        select(MissionRow.id).where(
            MissionRow.workspace_id == scope.workspace_id, MissionRow.id == model.mission_id
        ).correlate(model).exists(),
    ]
    if scope.mission_id:
        conditions.append(model.mission_id == scope.mission_id)
    if scope.conversation_id:
        conditions.append(model.mission_id.in_(_conversation_missions(scope)))
    return conditions


def _task_link(model, id_col, scope, *, patch=False):
    d = TaskDeliveryRow
    t = MissionTaskRow
    return select(d.task_id).join(t, and_(
        t.workspace_id == d.workspace_id, t.mission_id == d.mission_id,
        t.id == d.task_id, t.plan_sha256 == d.plan_sha256,
    )).where(
        d.workspace_id == scope.workspace_id, d.mission_id == model.mission_id,
        d.plan_sha256 == model.plan_sha256, d.worktree_id == model.worktree_id,
        d.file_path == model.file_path,
        (d.patch_id if patch else d.execution_id) == id_col,
        d.task_id == scope.task_id,
    ).correlate(model).exists()


def _private_project_predicate(scope):
    """Exclude project conversations lacking current membership before paging.

    The canonical Project service also rechecks the full binding at projection
    time. This prefilter prevents a general list from counting denied rows.
    """
    t = ConversationTurnRow
    p = ProjectConversationRow
    e = ProjectExecutorRow
    b = ProjectRunRow
    no_project = ~select(p.conversation_id).where(
        p.workspace_id == scope.workspace_id, p.conversation_id == t.conversation_id,
    ).correlate(t).exists()
    no_binding = ~select(b.run_id).where(b.run_id == t.run_id).correlate(t).exists()
    project = select(p.conversation_id).join(ProjectRow, and_(
        ProjectRow.workspace_id == p.workspace_id, ProjectRow.id == p.project_id,
        ProjectRow.status == "active",
    )).join(e, and_(e.workspace_id == p.workspace_id, e.project_id == p.project_id,
                   e.principal_id == scope.actor, e.enabled.is_(True))).join(
        b, and_(b.workspace_id == p.workspace_id, b.conversation_id == p.conversation_id,
                b.run_id == t.run_id, b.executor_version == e.version),
    ).where(p.workspace_id == scope.workspace_id, p.conversation_id == t.conversation_id)
    if scope.actor != "local-operator":
        project = project.where(select(WorkspaceMemberRow.principal_id).where(
            WorkspaceMemberRow.workspace_id == scope.workspace_id,
            WorkspaceMemberRow.principal_id == scope.actor,
            WorkspaceMemberRow.role.in_(("editor", "reviewer", "admin")),
        ).exists())
    return or_(and_(no_project, no_binding), project.correlate(t).exists())


def _candidates(session, scope, task, after, limit):
    r, p, e, q, j, t = (MissionTaskWorkReportRow, MissionPatchDraftRow,
                         MissionExecutionRow, QAAuditRow, TaskQAJobRow, ConversationTurnRow)
    report = select(r.id, r.created_at).where(*_mission_conditions(scope, r),
        select(MissionTaskRow.id).where(
            MissionTaskRow.workspace_id == r.workspace_id, MissionTaskRow.mission_id == r.mission_id,
            MissionTaskRow.id == r.task_id, MissionTaskRow.plan_sha256 == r.plan_sha256,
        ).correlate(r).exists())
    patch = select(p.id, p.created_at).where(*_mission_conditions(scope, p),
        p.state.in_(("proposed", "accepted")), p.replacement.is_not(None),
        p.replacement_sha256.is_not(None))
    edit = select(e.id, e.created_at).where(*_mission_conditions(scope, e),
        e.state.in_(("review_ready", "reviewed", "changes_required")), e.evidence_json.is_not(None))
    static = select(q.execution_id, q.created_at).where(*_mission_conditions(scope, q),
        q.report_json.is_not(None))
    functional = select(j.job_id, j.created_at).where(*_mission_conditions(scope, j),
        j.receipt_run_id.is_not(None),
        select(MissionTaskRow.id).where(
            MissionTaskRow.workspace_id == j.workspace_id, MissionTaskRow.mission_id == j.mission_id,
            MissionTaskRow.id == j.task_id, MissionTaskRow.plan_sha256 == j.plan_sha256,
        ).correlate(j).exists())
    from agentic_company.mission_documents import MissionDocumentOutputRow
    d = MissionDocumentOutputRow
    from agentic_company.mission_documents import visible_document_candidates
    documents = visible_document_candidates(select(d.id, d.created_at).where(*_mission_conditions(scope, d)),
                                            scope.workspace_id, scope.actor)
    if scope.task_id:
        documents = documents.where(d.task_id == scope.task_id)
    if scope.conversation_id:
        documents = documents.where(d.conversation_id == scope.conversation_id)

    if scope.task_id:
        report = report.where(r.task_id == scope.task_id)
        patch = patch.where(_task_link(p, p.id, scope, patch=True))
        edit = edit.where(_task_link(e, e.id, scope))
        static = static.where(_task_link(q, q.execution_id, scope))
        functional = functional.where(j.task_id == scope.task_id)

    research = select(t.id, t.created_at).join(ConversationRow, and_(
        ConversationRow.workspace_id == t.workspace_id, ConversationRow.id == t.conversation_id,
    )).join(ModelRunRow, and_(ModelRunRow.workspace_id == t.workspace_id, ModelRunRow.id == t.run_id)).join(
        ModelBudgetReservationRow, and_(ModelBudgetReservationRow.workspace_id == t.workspace_id,
                                       ModelBudgetReservationRow.run_id == t.run_id),
    ).where(
        t.workspace_id == scope.workspace_id, ConversationRow.owner_principal_id == scope.actor,
        ConversationRow.agent_id == ModelRunRow.agent_id,
        t.state == "completed", ModelRunRow.state == "completed",
        ModelBudgetReservationRow.state == "settled", t.response_text.is_not(None),
        t.grounding_state.in_(("cited", "conflicting_sources")),
        t.response_evidence_json.is_not(None), ModelRunRow.reference_claims_json.is_not(None),
        _private_project_predicate(scope),
    )
    if scope.conversation_id:
        research = research.where(t.conversation_id == scope.conversation_id)
    if scope.mission_id:
        research = research.where(select(AssistantActionReceiptRow.turn_id).where(
            AssistantActionReceiptRow.workspace_id == scope.workspace_id,
            AssistantActionReceiptRow.turn_id == t.id,
            AssistantActionReceiptRow.target_id == scope.mission_id,
        ).correlate(t).exists())
    if task:
        # A Mission relationship does not make every private answer a Task output.
        research = research.where(t.id == task.origin_turn_id) if task.origin_turn_id else research.where(False)

    result = []
    for statement, kind, id_col, time_col in (
        (report, "task_report", r.id, r.created_at),
        (patch, "code_proposal", p.id, p.created_at),
        (edit, "applied_edit", e.id, e.created_at),
        (static, "static_qa", q.execution_id, q.created_at),
        (functional, "functional_qa", j.job_id, j.created_at),
        (research, "research_brief", t.id, t.created_at),
        (documents, "document", d.id, d.created_at),
    ):
        result.extend(_stream(session, statement, kind, id_col, time_col, after, limit))
    return sorted(result, key=lambda item: item.key, reverse=True)[:limit + 1]


def _route(key, **params):
    return {"route_key": key, "params": params}


def _human_ref(wid, actor):
    if not actor:
        return None
    return {"kind": "human", "principal_ref": _hash(f"{wid}:{actor}".encode())[:12]}


def _base(scope, candidate, *, mission_id=None, task_id=None, conversation_id=None):
    return {
        "schema_version": SCHEMA_VERSION, "workspace_id": scope.workspace_id,
        "output_ref": f"{candidate.kind}:{candidate.source_id}",
        "source_kind": candidate.kind, "source_id": candidate.source_id,
        "links": {"mission_id": mission_id, "task_id": task_id, "conversation_id": conversation_id},
        "title": candidate.kind.replace("_", " ").capitalize(),
        "delivery_id": None, "revision": None, "created_at": candidate.created_at,
        "content_sha256": None, "hash_basis": None, "media_type": None, "size_bytes": None,
        "availability": "unavailable", "producer": None, "source_inputs": [],
        "preview": None, "download": None, "detail": None, "review": None,
        "verification": "not_verified", "release_ready": False,
    }


def _task(session, wid, mid, tid, plan):
    row = _scoped(session, MissionTaskRow, tid, wid) if tid else None
    return row if row and row.mission_id == mid and row.plan_sha256 == plan else None


def _delivery(session, wid, row, *, patch=False):
    d = TaskDeliveryRow
    record = session.scalar(select(d).where(
        d.workspace_id == wid, d.mission_id == row.mission_id,
        d.plan_sha256 == row.plan_sha256, d.worktree_id == row.worktree_id,
        d.file_path == row.file_path,
        (d.patch_id if patch else d.execution_id) == (row.id if hasattr(row, "id") else row.execution_id),
    ))
    if record and _task(session, wid, row.mission_id, record.task_id, row.plan_sha256):
        return record
    return None


def _source_worktree(session, wid, worktree_id):
    tree = _scoped(session, GitWorktreeRow, worktree_id, wid)
    checkout = _scoped(session, RepositoryCheckoutRow, tree.checkout_id, wid) if tree else None
    if not tree or not checkout or tree.state != "ready" or checkout.state != "ready":
        raise ValueError("Source unavailable")
    return tree


def _plan_current(session, wid, mid, plan):
    mission = _scoped(session, MissionRow, mid, wid)
    approval = _scoped(session, MissionApprovalRow, mid, wid)
    return bool(mission and approval and mission.proposal_json and _is_hash(plan) and
                approval.plan_sha256 == plan == _hash(mission.proposal_json.encode("utf-8")))


def _execution_evidence(session, wid, row):
    """Check recorded application evidence, not current filesystem contents."""
    if row.state not in ("review_ready", "reviewed", "changes_required"):
        raise ValueError("Application not recorded")
    _source_worktree(session, wid, row.worktree_id)
    if not _plan_current(session, wid, row.mission_id, row.plan_sha256):
        raise ValueError("Plan unavailable")
    size = _code_content(row.replacement, row.replacement_sha256)
    evidence = _json_receipt(row.evidence_json)
    expected = {"verification": "byte_integrity_only", "functional_tests": "not_run",
                "approval_sha256": row.plan_sha256, "file_path": row.file_path,
                "before_sha256": row.expected_sha256, "after_sha256": row.replacement_sha256,
                "worktree_id": row.worktree_id}
    if not _is_hash(row.expected_sha256) or any(evidence.get(k) != v for k, v in expected.items()):
        raise ValueError("Application evidence mismatch")
    proposal = verified_proposal(session, row)
    return size, evidence, proposal


def _receipt_inputs(row, **values):
    return [{"kind": key, "sha256": value} for key, value in
            {"plan": row.plan_sha256, **values}.items() if _is_hash(value)]


def _report_view(session, scope, candidate, row):
    task = _task(session, scope.workspace_id, row.mission_id, row.task_id, row.plan_sha256)
    if not task:
        return None
    out = _base(scope, candidate, mission_id=row.mission_id, task_id=task.id,
                conversation_id=scope.conversation_id)
    out["detail"] = _route("mission_task", mission_id=row.mission_id, task_id=task.id)
    try:
        artifact = visible_artifact(session, scope.workspace_id, row.artifact_id, scope.actor)
        if (artifact.visibility != "workspace" or artifact.owner_principal_id != row.submitted_by or
                artifact.sha256 != row.artifact_sha256):
            raise ValueError("Report artifact mismatch")
        content = verified_content(artifact)
    except (HTTPException, ValueError, TypeError):
        return out
    out.update(availability="available", title="Task work report", content_sha256=artifact.sha256,
               hash_basis="artifact_bytes", media_type=artifact.media_type, size_bytes=len(content),
               producer=_human_ref(scope.workspace_id, row.submitted_by),
               source_inputs=_receipt_inputs(row), verification="stored_bytes_verified",
               report_kind=row.kind, recorded_task_version=row.task_version,
               source_revision=row.source_revision,
               current_task_version=task.version,
               download=_route("managed_artifact_content", artifact_id=artifact.id))
    return out


def _patch_view(session, scope, candidate, row):
    delivery = _delivery(session, scope.workspace_id, row, patch=True)
    if scope.task_id and (not delivery or delivery.task_id != scope.task_id):
        return None
    out = _base(scope, candidate, mission_id=row.mission_id, task_id=delivery.task_id if delivery else None,
                conversation_id=scope.conversation_id)
    out["detail"] = _route("mission_patch_draft", mission_id=row.mission_id)
    try:
        _source_worktree(session, scope.workspace_id, row.worktree_id)
        if not _plan_current(session, scope.workspace_id, row.mission_id, row.plan_sha256):
            raise ValueError("Plan unavailable")
        size = _code_content(row.replacement, row.replacement_sha256)
        _code_content(row.snapshot_text, row.snapshot_sha256)
    except (ValueError, TypeError):
        return out
    out.update(availability="available", content_sha256=row.replacement_sha256,
               hash_basis="artifact_bytes", media_type="text/plain", size_bytes=size,
               producer={"kind": "native_patch_proposal", "proposal_id": row.id},
               source_inputs=_receipt_inputs(row, source_snapshot=row.snapshot_sha256),
               verification="stored_proposal_bytes_verified", state=row.state)
    if row.state == "proposed":
        out["preview"] = out["detail"]
    elif row.state == "accepted":
        out["review"] = {"kind": "patch_application", "decision": "accepted",
                         "content_sha256": row.replacement_sha256}
    return out


def _edit_view(session, scope, candidate, row):
    delivery = _delivery(session, scope.workspace_id, row)
    if scope.task_id and (not delivery or delivery.task_id != scope.task_id):
        return None
    out = _base(scope, candidate, mission_id=row.mission_id, task_id=delivery.task_id if delivery else None,
                conversation_id=scope.conversation_id)
    out["detail"] = _route("mission_execution", mission_id=row.mission_id)
    try:
        size, evidence, proposal = _execution_evidence(session, scope.workspace_id, row)
    except (HTTPException, ValueError, TypeError, AttributeError):
        return out
    out.update(availability="available", content_sha256=row.replacement_sha256,
               hash_basis="artifact_bytes", size_bytes=size, media_type="text/plain",
               producer={"kind": "execution", "execution_id": row.id},
               source_inputs=_receipt_inputs(row, preimage=row.expected_sha256),
               verification="recorded_byte_integrity_only", state=row.state, functional_tests="not_run")
    if proposal:
        out["source_inputs"].append({"kind": "proposal", "object_id": proposal.id,
                                     "sha256": proposal.replacement_sha256})
    decision = evidence.get("human_review")
    expected = {"reviewed": "accepted", "changes_required": "changes_required"}.get(row.state)
    if isinstance(decision, dict) and expected and decision.get("decision") == expected:
        out["review"] = {"kind": "applied_edit", "decision": expected,
                         "content_sha256": row.replacement_sha256}
    return out


def _static_view(session, scope, candidate, row):
    delivery = _delivery(session, scope.workspace_id, row)
    if scope.task_id and (not delivery or delivery.task_id != scope.task_id):
        return None
    out = _base(scope, candidate, mission_id=row.mission_id, task_id=delivery.task_id if delivery else None,
                conversation_id=scope.conversation_id)
    out["detail"] = _route("mission_static_qa", mission_id=row.mission_id)
    try:
        execution = _scoped(session, MissionExecutionRow, row.execution_id, scope.workspace_id)
        if not execution or (execution.mission_id, execution.worktree_id, execution.plan_sha256,
                              execution.file_path, execution.replacement_sha256) != (
                                  row.mission_id, row.worktree_id, row.plan_sha256, row.file_path, row.applied_sha256):
            raise ValueError("QA execution mismatch")
        _, _, proposal = _execution_evidence(session, scope.workspace_id, execution)
        receipt = _json_receipt(row.report_json)
        digest = receipt.pop("evidence_sha256")
        binding = receipt["artifact"]
        expected = {"workspace_id": scope.workspace_id, "mission_id": row.mission_id,
                    "execution_id": row.execution_id, "worktree_id": row.worktree_id,
                    "file_path": row.file_path, "plan_sha256": row.plan_sha256,
                    "applied_sha256": row.applied_sha256, "source_kind": "model" if proposal else "manual",
                    "proposal_id": proposal.id if proposal else None,
                    "proposal_sha256": proposal.replacement_sha256 if proposal else None}
        if (not _is_hash(digest) or _hash(_canonical(receipt, ascii_only=True)) != digest or
                not isinstance(binding, dict) or any(binding.get(k) != v for k, v in expected.items()) or
                receipt.get("functional_tests") != "not_run" or receipt.get("release_ready") is not False or
                row.state not in ("blocked", "failed") or receipt.get("status") != row.state):
            raise ValueError("Static QA receipt invalid")
    except (HTTPException, ValueError, TypeError, AttributeError, KeyError):
        return out
    out.update(availability="available", content_sha256=digest, hash_basis="evidence_receipt",
               media_type="application/json", producer={"kind": "static_qa_worker", "execution_id": row.execution_id},
               source_inputs=_receipt_inputs(row, applied_source=row.applied_sha256),
               verification="recorded_static_qa", state=row.state, functional_tests="not_run")
    return out


def _functional_view(session, scope, candidate, row):
    task = _task(session, scope.workspace_id, row.mission_id, row.task_id, row.plan_sha256)
    if not task:
        return None
    out = _base(scope, candidate, mission_id=row.mission_id, task_id=row.task_id,
                conversation_id=scope.conversation_id)
    out["detail"] = _route("task_functional_qa", mission_id=row.mission_id,
                           task_id=row.task_id, execution_id=row.execution_id)
    try:
        receipt = _scoped(session, TaskQAReceiptRow, row.receipt_run_id, scope.workspace_id)
        execution = _scoped(session, MissionExecutionRow, row.execution_id, scope.workspace_id)
        if (not receipt or not execution or (receipt.mission_id, receipt.task_id, receipt.execution_id) !=
                (row.mission_id, row.task_id, row.execution_id) or
                (execution.mission_id, execution.worktree_id, execution.plan_sha256, execution.replacement_sha256) !=
                (row.mission_id, row.worktree_id, row.plan_sha256, row.source_sha256)):
            raise ValueError("Functional QA scope mismatch")
        delivery = _delivery(session, scope.workspace_id, execution)
        if (not delivery or delivery.task_id != row.task_id or
                delivery.owner_agent_id != row.owner_agent_id or
                delivery.owner_profile_version != row.owner_profile_version or
                delivery.qa_evidence_sha256 != row.static_qa_evidence_sha256):
            raise ValueError("Functional QA delivery mismatch")
        audit = _scoped(session, QAAuditRow, row.execution_id, scope.workspace_id)
        if not audit:
            raise ValueError("Static QA evidence unavailable")
        static = _static_view(session, scope, Candidate("static_qa", audit.execution_id, audit.created_at), audit)
        if (not static or static["availability"] != "available" or
                static["content_sha256"] != row.static_qa_evidence_sha256):
            raise ValueError("Static QA evidence changed")
        body = _json_receipt(receipt.receipt_json)
        fields = ("workspace_id", "mission_id", "task_id", "execution_id", "worktree_id", "plan_sha256",
                  "source_sha256", "static_qa_evidence_sha256", "owner_agent_id", "owner_profile_version",
                  "test_revision_sha256", "recipe_sha256", "snapshot_sha256", "sandbox_image_id")
        if (not _is_hash(receipt.receipt_sha256) or _hash(_canonical(body)) != receipt.receipt_sha256 or
                any(body.get(field) != getattr(row, field) for field in fields) or
                body.get("run_id") != receipt.run_id or
                not isinstance(body.get("attestation"), dict) or
                body["attestation"].get("key_id") != receipt.signer_key_id or
                row.functional_tests != receipt.functional_tests or
                receipt.functional_tests not in ("passed", "failed", "not_run") or
                receipt.result_state not in ("functional_qa_ready_for_independent_review",
                                             "functional_qa_failed", "functional_qa_blocked") or
                row.state not in (receipt.result_state, "review_accepted", "rework_required")):
            raise ValueError("Functional QA receipt mismatch")
    except (HTTPException, ValueError, TypeError, AttributeError, KeyError):
        return out
    out.update(availability="available", content_sha256=receipt.receipt_sha256,
               hash_basis="evidence_receipt", media_type="application/json",
               producer={"kind": "trusted_qa_receipt", "job_id": row.job_id},
               source_inputs=_receipt_inputs(row, source=row.source_sha256, tests=row.test_revision_sha256,
                   recipe=row.recipe_sha256, snapshot=row.snapshot_sha256,
                   static_qa=row.static_qa_evidence_sha256),
               verification="recorded_trusted_runner_receipt", state=row.state,
               functional_tests=receipt.functional_tests)
    review = session.get(TaskQAReviewRow, row.job_id, populate_existing=True)
    if review and review.receipt_run_id == receipt.run_id:
        expected = {"review_accepted": "accepted", "rework_required": "changes_required"}.get(row.state)
        if review.verdict == expected and (expected != "accepted" or receipt.functional_tests == "passed"):
            out["review"] = {"kind": "functional_qa", "decision": review.verdict,
                             "content_sha256": receipt.receipt_sha256}
    return out


def _research_view(session, scope, candidate, row, task):
    conv = _scoped(session, ConversationRow, row.conversation_id, scope.workspace_id)
    run = _scoped(session, ModelRunRow, row.run_id, scope.workspace_id)
    if not conv or conv.owner_principal_id != scope.actor or not run:
        return None
    try:
        project = visible_project_scope(session, scope.workspace_id, conv.id)
        if project:
            require_project_member(session, scope.workspace_id, project.project_id, scope.actor)
        if task and (task.origin_turn_id != row.id or not row.response_text or
                     _hash(row.response_text.encode("utf-8")) != task.origin_response_sha256):
            return None
    except (ProjectScopeError, UnicodeError):
        return None
    out = _base(scope, candidate, mission_id=scope.mission_id, task_id=task.id if task else None,
                conversation_id=conv.id)
    try:
        _, sources = research_brief_context(session, scope.workspace_id, conv.id, scope.actor, row, run)
    except (HTTPException, ValueError, TypeError, AttributeError):
        return out
    route = _route("conversation_research_brief", conversation_id=conv.id, turn_id=row.id)
    out.update(availability="available", media_type="text/markdown", hash_basis=None,
               producer={"kind": "model_run", "run_id": run.id},
               source_inputs=[{"kind": "knowledge_quote", "object_id": source["source_id"],
                               "revision": source["revision"], "sha256": source["content_sha256"],
                               "start": source["start"], "end": source["end"]} for source in sources],
               verification="current_cited_answer", state=row.grounding_state,
               preview=route, detail=route)
    # The existing explicit export computes the generated Markdown hash.
    return out


def _document_view(session, scope, candidate, row):
    from agentic_company.mission_documents import (
        MissionDocumentReviewRow, _require_project_access, document_bytes,
    )
    if ((scope.task_id and row.task_id != scope.task_id) or
            (scope.conversation_id and row.conversation_id != scope.conversation_id)):
        return None
    try:
        artifact = visible_artifact(session, scope.workspace_id, row.artifact_id, scope.actor)
        _require_project_access(session, row, scope.actor)
    except HTTPException:
        return None
    if artifact.owner_principal_id != row.created_by or (
            row.created_by != scope.actor and artifact.visibility != "workspace"):
        return None
    owner = row.created_by == scope.actor
    out = _base(scope, candidate, mission_id=row.mission_id, task_id=row.task_id,
                conversation_id=row.conversation_id if owner else None)
    out["detail"] = _route("mission_document_output", mission_id=row.mission_id,
                           output_id=row.id)
    try:
        raw = document_bytes(session, row, scope.actor, artifact=artifact)
        if (artifact.sha256 != row.content_sha256 or _hash(raw) != row.content_sha256 or
                len(raw) != row.size_bytes or artifact.media_type != row.media_type):
            raise ValueError("Document bytes changed")
        source_snapshot = json.loads(row.source_refs_json)
        if not isinstance(source_snapshot, dict) or source_snapshot.get("schema_version") != 1:
            raise ValueError("Document source manifest invalid")
    except (HTTPException, ValueError, TypeError, KeyError, AttributeError):
        return out
    latest = session.scalar(select(MissionDocumentReviewRow).where(
        MissionDocumentReviewRow.workspace_id == scope.workspace_id,
        MissionDocumentReviewRow.output_id == row.id,
    ).order_by(MissionDocumentReviewRow.review_version.desc()).limit(1))
    out.update(
        availability="available", content_sha256=row.content_sha256,
        hash_basis="artifact_bytes", media_type=row.media_type, size_bytes=row.size_bytes,
        title=row.title,
        producer={"kind": "native_document", "output_id": row.id, "revision": row.revision,
                  **({"run_id": row.run_id, "turn_id": row.turn_id} if owner else {})},
        source_inputs=source_snapshot if owner else [],
        source_manifest_sha256=_hash(row.source_refs_json.encode("utf-8")),
        verification="source_run_and_artifact_reauthorized",
        state="awaiting_review" if latest is None else latest.decision,
        revision=row.revision, review_version=row.review_version,
        content_url=f"/api/workspaces/{scope.workspace_id}/artifacts/{row.artifact_id}/content",
    )
    if latest:
        out["review"] = {
            "kind": "document_revision", "decision": latest.decision,
            "review_version": latest.review_version, "artifact_sha256": latest.artifact_sha256,
            "feedback": latest.feedback, "reviewer": latest.reviewer,
        }
    return out


def research_output_for_run(session: Session, workspace_id: str, turn, run, actor: str) -> dict | None:
    """Attach the same research output reference to the existing native Run view."""
    if (turn.workspace_id != workspace_id or run.workspace_id != workspace_id or
            turn.run_id != run.id or turn.state != "completed" or run.state != "completed" or
            turn.grounding_state not in ("cited", "conflicting_sources") or not turn.response_text or
            not run.reference_claims_json or not turn.response_evidence_json):
        return None
    scope = OutputScope(workspace_id, actor, None, None, turn.conversation_id)
    output = _research_view(session, scope, Candidate("research_brief", turn.id, turn.created_at), turn, None)
    return output if output and output["availability"] == "available" else None


def collect_work_outputs(session: Session, scope: OutputScope, *, limit=25, after=None) -> dict:
    if type(limit) is not int or not 1 <= limit <= MAX_PAGE:
        raise HTTPException(422, "Invalid output limit")
    task = _validate_scope(session, scope)
    cursor = _decode_cursor(scope, after)
    candidates = _candidates(session, scope, task, cursor, limit)
    items = []
    adapters = {"task_report": _report_view, "code_proposal": _patch_view,
                "applied_edit": _edit_view, "static_qa": _static_view,
                "functional_qa": _functional_view, "document": _document_view}
    for candidate in candidates[:limit]:
        row = _scoped(session, MODELS[candidate.kind], candidate.source_id, scope.workspace_id)
        if row is None:
            continue
        if candidate.kind == "research_brief":
            out = _research_view(session, scope, candidate, row, task)
        elif candidate.kind == "document":
            out = _document_view(session, scope, candidate, row)
        else:
            if not _scoped(session, MissionRow, row.mission_id, scope.workspace_id):
                continue
            out = adapters[candidate.kind](session, scope, candidate, row)
        if out is not None:
            items.append(out)
    # Cursor advances over the bounded scan, including a row invalidated since
    # selection; a short page does not claim that all outputs have been read.
    return {"schema_version": SCHEMA_VERSION, "items": items,
            "next_cursor": _cursor(scope, candidates[limit - 1]) if len(candidates) > limit else None}


def register_work_output_routes(app: FastAPI, factory: sessionmaker):
    @app.get("/api/workspaces/{workspace_id}/deliveries")
    def list_outputs(workspace_id: str, request: Request, response: Response,
                     mission_id: UUID | None = None, task_id: UUID | None = None,
                     conversation_id: UUID | None = None,
                     limit: int = Query(default=25, ge=1, le=MAX_PAGE),
                     after: str | None = Query(default=None, max_length=512)):
        scope = OutputScope(workspace_id, principal(request),
                            str(mission_id) if mission_id else None,
                            str(task_id) if task_id else None,
                            str(conversation_id) if conversation_id else None)
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            return collect_work_outputs(session, scope, limit=limit, after=after)
