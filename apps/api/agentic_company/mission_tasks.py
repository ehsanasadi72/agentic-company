"""Mission Task control plane: independent DAG, ownership and advisory evidence.

Business Task state is NOT an Agent-run state. A reviewed advisory task means
its consultation evidence was accepted, never a code/QA/release success.
No public/multiuser use until real actor authentication and RBAC are added.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from agentic_company.db import (
    AdvisoryModelHandoffRow, AgentProfileRow, CollaborationRequestRow, CollaborationRunRow,
    MissionApprovalRow, MissionOwnerRow, MissionRow, MissionTaskConsultationRow,
    MissionTaskDependencyRow, MissionTaskEventRow, MissionTaskRow, ModelBudgetReservationRow, ModelRunRow,
    TaskDelegationReturnRow, TaskDispatchRow, TaskInteractionRow, WorkspaceRow,
    ProjectMissionLinkRow, ProjectTaskLinkRow,
)
from agentic_company.mission_graph import PlanDraft
from agentic_company.mission_execution_policy import (DISPATCH_MISSION_STATES, ReviewedDispatchWave,
                                                       local_wave_candidate, queue_reviewed_wave)
from agentic_company.model_budget_units import CODEX_CREDIT
from agentic_company.model_run_calls import call_evidence, call_rows
from agentic_company.project_advisory import pin_advisory_project
from agentic_company.security import request_principal as principal
from agentic_company.task_work_status import approved_plans, assignment_issues, qa_summaries, work_readiness
from agentic_company.task_work_reports import NewWorkReport, record_work_report, reports_for_task


MAX_TASKS = 32
MAX_DEPS = 12
MAX_ATTEMPTS = 3
MAX_DELEGATION_HOPS = 3
MAX_CONSULTATIONS_PER_TASK = 6


class NewTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_key: str = Field(pattern=r"^[a-z][a-z0-9-]{2,63}$")
    title: str = Field(min_length=3, max_length=160)
    expected_result: str = Field(min_length=10, max_length=600)
    owner_agent_id: str | None = None
    prerequisite_ids: list[str] = Field(default_factory=list, max_length=MAX_DEPS)


class FromPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]


class VersionedAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)


class AssignTask(VersionedAction):
    agent_id: str


class AutoAssign(VersionedAction):
    required_capabilities: list[str] = Field(min_length=1, max_length=5)


class DependencyCreate(VersionedAction):
    prerequisite_id: str


class ConsultationCreate(VersionedAction):
    request_key: str = Field(min_length=6, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    to_agent_id: str
    purpose: str = Field(min_length=10, max_length=800)
    expected_result: str = Field(min_length=10, max_length=800)
    delegation_return_id: str | None = Field(default=None,
        pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class ReviewTask(VersionedAction):
    decision: Literal["accepted", "changes_required"]
    note: str = Field(min_length=10, max_length=1000)


class AdoptHandoff(VersionedAction):
    collaboration_id: str


class DispatchTask(VersionedAction):
    """Human opt-in to a single specialist LangGraph consultation for this Task."""
    confirm: Literal[True]
    owner_capabilities: list[str] = Field(min_length=1, max_length=5)
    specialist_capabilities: list[str] = Field(min_length=1, max_length=5)


def clean_capabilities(values: list[str]) -> list[str]:
    result = [value.casefold().strip() for value in values]
    if (len(set(result)) != len(result) or any(
        not re.fullmatch(r"[a-z][a-z0-9_.:-]{1,59}", value) for value in result
    )):
        raise HTTPException(422, "Capabilities must be unique, bounded identifiers")
    return sorted(result)


def dispatch_view(session: Session, row: TaskDispatchRow) -> dict:
    link = session.scalar(select(MissionTaskConsultationRow).where(
        MissionTaskConsultationRow.workspace_id == row.workspace_id,
        MissionTaskConsultationRow.mission_id == row.mission_id,
        MissionTaskConsultationRow.task_id == row.task_id,
        MissionTaskConsultationRow.id == row.consultation_id,
    )) if row.consultation_id else None
    run = session.get(CollaborationRunRow, link.collaboration_id) if link else None
    return {
        "task_id": row.task_id, "state": row.state, "error_code": row.error_code,
        "consultation_id": link.collaboration_id if link else None,
        "consultation_run_state": run.state if run else None,
        "owner_capabilities": json.loads(row.owner_capabilities_json),
        "specialist_capabilities": json.loads(row.specialist_capabilities_json),
        "expected_version": row.expected_version,
        "contract_revision": row.contract_revision,
        "contract_sha256": row.contract_sha256,
    }


def queue_task_dispatch(session: Session, mission: MissionRow, plan_sha: str,
                        task: MissionTaskRow, *, expected_version: int,
                        owner_capabilities: list[str], specialist_capabilities: list[str]):
    """Stage or replay one exact advisory dispatch without committing.

    The caller holds the Mission graph lock and owns commit/rollback. This
    is shared by the existing single-Task route and reviewed wave admission.
    """
    if (task.workspace_id != mission.workspace_id or task.mission_id != mission.id or
            task.plan_sha256 != plan_sha):
        raise HTTPException(409, "Approved Task plan changed")
    if task.owner_principal_id is not None:
        raise HTTPException(409, "Agent dispatch cannot replace a human Task owner")
    owner_caps = clean_capabilities(owner_capabilities)
    specialist_caps = clean_capabilities(specialist_capabilities)
    if (not owner_caps or not specialist_caps or len(owner_caps) > 5 or len(specialist_caps) > 5):
        raise HTTPException(422, "Bounded dispatch capabilities required")
    try:
        planned = json.loads(task.required_capabilities_json)
        if not isinstance(planned, list) or not all(isinstance(item, str) for item in planned):
            raise ValueError()
    except (ValueError, TypeError):
        raise HTTPException(409, "Invalid approved Task capabilities") from None
    if not set(planned).issubset(owner_caps):
        raise HTTPException(409, "Dispatch must include approved plan capabilities")
    contract = require_task_contract(session, task, plan_sha)
    revision = contract.revision if contract else None
    digest = contract.contract_sha256 if contract else None
    existing = session.get(TaskDispatchRow, task.id, populate_existing=True)
    if existing is not None:
        if (existing.workspace_id == task.workspace_id and existing.mission_id == mission.id and
                existing.expected_version == expected_version and
                existing.contract_revision == revision and existing.contract_sha256 == digest and
                existing.owner_capabilities_json == json.dumps(owner_caps) and
                existing.specialist_capabilities_json == json.dumps(specialist_caps)):
            return existing, False
        raise HTTPException(409, "Task dispatch already exists with different scope")
    workspace = session.get(WorkspaceRow, task.workspace_id, populate_existing=True)
    if workspace is None or workspace.archived_at is not None:
        raise HTTPException(409, "Active Workspace required")
    if task.state != "pending" or task.version != expected_version:
        raise HTTPException(409, "Approved pending Task version required")
    if mission.state not in DISPATCH_MISSION_STATES:
        raise HTTPException(409, "Mission is not accepting new advisory dispatch")
    if task.attempts >= MAX_ATTEMPTS or pending_dependencies(session, task):
        raise HTTPException(409, "Task is not ready for bounded dispatch")
    if latest_consultation(session, task.id):
        raise HTTPException(409, "Task already has a consultation")
    row = TaskDispatchRow(
        task_id=task.id, workspace_id=task.workspace_id, mission_id=mission.id,
        expected_version=task.version, contract_revision=revision, contract_sha256=digest,
        owner_capabilities_json=json.dumps(owner_caps),
        specialist_capabilities_json=json.dumps(specialist_caps), state="queued",
    )
    session.add(row)
    return row, True


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def task_graph_lock_key(mission_id: str) -> int:
    """Stable namespace-scoped PostgreSQL advisory-lock key for one Mission."""
    key = hashlib.sha256(("agentic_company:task-graph:" + mission_id).encode()).digest()[:8]
    return int.from_bytes(key, byteorder="big", signed=True)


def lock_task_graph(session: Session, mission_id: str) -> None:
    """Serialize Task-count/edge mutations to prevent concurrent DAG write skew.

    Lock lasts until this database transaction commits or rolls back. SQLite
    local unit tests run without PostgreSQL advisory locks; Compose acceptance
    exercises the PostgreSQL path. Never use this as a replacement for CAS.
    """
    if session.connection().dialect.name == "postgresql":
        session.execute(
            text("SELECT pg_advisory_xact_lock(:lock_key)"),
            {"lock_key": task_graph_lock_key(mission_id)},
        )


def approved_mission(session: Session, wid: str, mid: str) -> tuple[MissionRow, str]:
    if session.get(WorkspaceRow, wid) is None:
        raise HTTPException(404, "Workspace not found")
    mission = session.get(MissionRow, mid)
    if mission is None or mission.workspace_id != wid:
        raise HTTPException(404, "Mission not found")
    approval = session.get(MissionApprovalRow, mid)
    if not approval or approval.workspace_id != wid or not mission.proposal_json:
        raise HTTPException(409, "Exact approved Mission plan required")
    sha = hashlib.sha256(mission.proposal_json.encode()).hexdigest()
    if approval.plan_sha256 != sha:
        raise HTTPException(409, "Approved Mission plan changed")
    return mission, sha

def approved_contract(session: Session, wid: str, mid: str, plan_sha: str):
    from agentic_company.mission_delivery_models import MissionContractRevisionRow
    row = session.execute(select(
        MissionContractRevisionRow.revision,
        MissionContractRevisionRow.contract_sha256,
        MissionContractRevisionRow.source_plan_sha256,
    ).where(
        MissionContractRevisionRow.workspace_id == wid,
        MissionContractRevisionRow.mission_id == mid,
        MissionContractRevisionRow.state == "approved",
    ).order_by(MissionContractRevisionRow.revision.desc()).limit(1)).first()
    if row and row.source_plan_sha256 != plan_sha:
        raise HTTPException(409, "Approved Mission contract is bound to a different plan")
    return row


def require_task_contract(session: Session, task: MissionTaskRow, plan_sha: str):
    contract = approved_contract(session, task.workspace_id, task.mission_id, plan_sha)
    if contract is None:
        if task.contract_revision is not None or task.contract_sha256 is not None:
            raise HTTPException(409, "The Task's approved contract is no longer current")
        return None
    if (task.contract_revision != contract.revision or
            task.contract_sha256 != contract.contract_sha256):
        raise HTTPException(409, "Task is not pinned to the current approved Mission contract")
    return contract


def task_or_404(session: Session, wid: str, mid: str, tid: str) -> MissionTaskRow:
    row = session.get(MissionTaskRow, tid)
    if row is None or row.workspace_id != wid or row.mission_id != mid:
        raise HTTPException(404, "Task not found")
    return row


def agent_or_409(session: Session, wid: str, aid: str) -> AgentProfileRow:
    agent = session.get(AgentProfileRow, aid)
    if not agent or agent.workspace_id != wid or not agent.enabled:
        raise HTTPException(409, "Enabled Agent in the same workspace required")
    return agent


def require_task_capabilities(agent: AgentProfileRow, task: MissionTaskRow) -> None:
    required = set(json.loads(task.required_capabilities_json))
    offered = {item.casefold().strip() for item in json.loads(agent.capabilities_json)}
    if not required.issubset(offered):
        raise HTTPException(409, "Task owner lacks approved plan capabilities")


def prerequisite_ids(session: Session, tid: str) -> list[str]:
    return session.scalars(select(MissionTaskDependencyRow.prerequisite_id)
                           .where(MissionTaskDependencyRow.task_id == tid)
                           .order_by(MissionTaskDependencyRow.prerequisite_id)).all()


def pending_dependencies(session: Session, task: MissionTaskRow,
                         dependencies: list[str] | None = None, *,
                         actor: str | None = None) -> list[str]:
    """Keep legacy IDs while deriving satisfaction from declared evidence kinds."""
    from agentic_company.task_evidence_policy import dependency_blockers

    ids = prerequisite_ids(session, task.id) if dependencies is None else dependencies
    # The current Task ID is a conservative internal sentinel for a missing
    # approved graph edge; the API exposes the actual graph blocker separately.
    return [item["prerequisite_id"] or task.id for item in dependency_blockers(session, task, ids, actor=actor)]


def delegation_projects(session: Session, task: MissionTaskRow) -> set[str]:
    mission_projects = session.scalars(select(ProjectMissionLinkRow.project_id).where(
        ProjectMissionLinkRow.workspace_id == task.workspace_id,
        ProjectMissionLinkRow.mission_id == task.mission_id))
    task_projects = session.scalars(select(ProjectTaskLinkRow.project_id).where(
        ProjectTaskLinkRow.workspace_id == task.workspace_id, ProjectTaskLinkRow.task_id == task.id))
    return set(mission_projects) | set(task_projects)


def require_inheritable_delegation(session: Session, parent: MissionTaskRow) -> None:
    # The restricted interaction worker creates a child in the same Mission,
    # but cannot create or expand Project links. Reject a Task-specific scope
    # that the child would not inherit through that Mission.
    inherited = set(session.scalars(select(ProjectMissionLinkRow.project_id).where(
        ProjectMissionLinkRow.workspace_id == parent.workspace_id,
        ProjectMissionLinkRow.mission_id == parent.mission_id)))
    if delegation_projects(session, parent) != inherited or len(inherited) > 1:
        raise HTTPException(409, "Delegation requires one inheritable Mission Project scope")


def task_consultation_delivered(session: Session, task: MissionTaskRow) -> bool:
    """Bind submitted advice to the exact Task's delivered consultation link."""
    if task.evidence_kind != "consultation" or not task.evidence_ref_id:
        return False
    return session.scalar(select(MissionTaskConsultationRow.id).where(
        MissionTaskConsultationRow.workspace_id == task.workspace_id,
        MissionTaskConsultationRow.mission_id == task.mission_id,
        MissionTaskConsultationRow.task_id == task.id,
        MissionTaskConsultationRow.collaboration_id == task.evidence_ref_id,
        MissionTaskConsultationRow.state == "delivered",
    )) is not None


def delegated_child_evidence(session: Session, link: TaskInteractionRow,
                             child: MissionTaskRow) -> str | None:
    """Re-derive exact, independently reviewed child advice from canonical rows.

    Neither recipient acceptance nor Task state alone constitutes evidence.
    This accepts advisory work only; software changes require Functional QA.
    """
    request = session.get(CollaborationRequestRow, link.collaboration_id)
    parent = session.get(MissionTaskRow, link.task_id)
    if (request is None or parent is None or
            link.state not in {"child_created", "returned"} or
            request.kind != "delegate" or request.state != "accepted" or
            request.id != link.collaboration_id or
            request.workspace_id != link.workspace_id or
            request.mission_id != link.mission_id or
            request.from_agent_id != link.expected_owner_agent_id or
            request.to_agent_id != child.owner_agent_id or
            parent.id == child.id or parent.workspace_id != link.workspace_id or
            parent.mission_id != link.mission_id or
            parent.owner_agent_id != link.expected_owner_agent_id or
            parent.plan_sha256 != child.plan_sha256 or
            child.id != link.child_task_id or child.workspace_id != link.workspace_id or
            child.mission_id != link.mission_id or
            child.state != "reviewed" or child.review_level != "advisory_only" or
            child.evidence_kind != "consultation" or
            not child.evidence_ref_id or not child.evidence_sha256 or
            not child.review_note or len(child.review_note.strip()) < 10):
        return None
    try:
        require_task_contract(session, parent, parent.plan_sha256)
        require_task_contract(session, child, child.plan_sha256)
        if delegation_projects(session, parent) != delegation_projects(session, child):
            return None
        if delegation_depth(session, child) != request.hops:
            return None
    except HTTPException:
        return None
    if not task_consultation_delivered(session, child):
        return None
    consultation = session.get(CollaborationRequestRow, child.evidence_ref_id)
    if (consultation is None or consultation.workspace_id != child.workspace_id or
            consultation.mission_id != child.mission_id or
            consultation.from_agent_id != child.owner_agent_id or
            consultation.to_agent_id == child.owner_agent_id):
        return None
    try:
        actual = advisory_proof(session, consultation)
    except HTTPException:
        return None
    # The validated lineage is bounded by MAX_DELEGATION_HOPS and excludes
    # cycles. Recheck descendants, not just the immediate child's old receipt.
    if actual != child.evidence_sha256 or outstanding_delegated_children(session, child):
        return None
    return actual


def delegation_return_digest(link: TaskInteractionRow, child: MissionTaskRow) -> str:
    """Hash the immutable return envelope, including the reviewed Task version."""
    envelope = {
        "collaboration_id": link.collaboration_id,
        "parent_task_id": link.task_id,
        "child_task_id": child.id,
        "workspace_id": link.workspace_id,
        "mission_id": link.mission_id,
        "plan_sha256": child.plan_sha256,
        "owner_agent_id": child.owner_agent_id,
        "review_version": child.version,
        "review_note_sha256": hashlib.sha256(child.review_note.encode()).hexdigest(),
        "evidence_ref_id": child.evidence_ref_id,
        "evidence_sha256": child.evidence_sha256,
        "review_level": child.review_level,
    }
    # Preserve the digest of historical unbound advisory receipts.
    if child.contract_revision is not None:
        envelope["contract_revision"] = child.contract_revision
        envelope["contract_sha256"] = child.contract_sha256
    return hashlib.sha256(json.dumps(
        envelope, sort_keys=True, separators=(",", ":"),
    ).encode("utf-8")).hexdigest()


def verified_delegation_return(session: Session, link: TaskInteractionRow) -> TaskDelegationReturnRow | None:
    """Read a worker-issued receipt AND recheck live source/trace; fail closed."""
    if link.state != "returned" or not link.child_task_id:
        return None
    receipt = session.get(TaskDelegationReturnRow, link.collaboration_id)
    child = session.get(MissionTaskRow, link.child_task_id)
    if not receipt or not child or delegated_child_evidence(session, link, child) is None:
        return None
    try:
        _, approved_sha = approved_mission(session, link.workspace_id, link.mission_id)
    except HTTPException:
        return None
    if child.plan_sha256 != approved_sha:
        return None
    if (receipt.collaboration_id != link.collaboration_id or
            receipt.workspace_id != link.workspace_id or
            receipt.mission_id != link.mission_id or
            receipt.parent_task_id != link.task_id or
            receipt.child_task_id != child.id or
            receipt.child_owner_agent_id != child.owner_agent_id or
            receipt.child_review_version != child.version or
            receipt.evidence_ref_id != child.evidence_ref_id or
            receipt.evidence_sha256 != child.evidence_sha256 or
            receipt.receipt_sha256 != delegation_return_digest(link, child)):
        return None
    return receipt


def outstanding_delegated_children(session: Session, task: MissionTaskRow, *, actor=None) -> list[str]:
    """Accepted delegations must return verified receipts before parent review."""
    links = session.scalars(select(TaskInteractionRow).join(
        CollaborationRequestRow,
        CollaborationRequestRow.id == TaskInteractionRow.collaboration_id,
    ).where(
        TaskInteractionRow.workspace_id == task.workspace_id,
        TaskInteractionRow.mission_id == task.mission_id,
        TaskInteractionRow.task_id == task.id,
        CollaborationRequestRow.kind == "delegate",
        CollaborationRequestRow.state.in_(["pending", "accepted"]),
    )).all()
    def current(link):
        if verified_delegation_return(session, link) is not None:
            return True
        # The restricted workers have no document-read authority. Only the
        # authenticated API reader/reviewer may evaluate a document return.
        if actor is None:
            return False
        from agentic_company.task_document_returns import verified_document_return
        return verified_document_return(session, link, actor) is not None

    return sorted(link.child_task_id or link.collaboration_id for link in links if not current(link))


def delegation_depth(session: Session, task: MissionTaskRow) -> int:
    """Derive bounded lineage from durable child links, never from model text."""
    depth = 0
    current = task
    seen = {task.id}
    hop_values = []
    while True:
        links = session.scalars(select(TaskInteractionRow).where(
            TaskInteractionRow.workspace_id == task.workspace_id,
            TaskInteractionRow.mission_id == task.mission_id,
            TaskInteractionRow.child_task_id == current.id,
        ).limit(2)).all()
        if not links:
            if hop_values != list(range(depth, 0, -1)):
                raise HTTPException(409, "Delegation lineage is not valid")
            return depth
        if len(links) != 1 or links[0].state not in {"child_created", "returned"}:
            raise HTTPException(409, "Delegation lineage is not valid")
        link = links[0]
        request = session.get(CollaborationRequestRow, link.collaboration_id)
        parent = session.get(MissionTaskRow, link.task_id)
        if (not request or request.kind != "delegate" or request.state != "accepted" or
                request.workspace_id != task.workspace_id or request.mission_id != task.mission_id or
                not parent or parent.workspace_id != task.workspace_id or
                parent.mission_id != task.mission_id or parent.plan_sha256 != task.plan_sha256 or
                parent.id in seen):
            raise HTTPException(409, "Delegation lineage is not valid")
        depth += 1
        hop_values.append(request.hops)
        if depth > MAX_DELEGATION_HOPS:
            raise HTTPException(409, "Delegation lineage exceeds hop limit")
        seen.add(parent.id)
        current = parent


def latest_consultation(session: Session, tid: str) -> MissionTaskConsultationRow | None:
    return session.scalar(select(MissionTaskConsultationRow)
                          .where(MissionTaskConsultationRow.task_id == tid)
                          .order_by(MissionTaskConsultationRow.created_at.desc(),
                                    MissionTaskConsultationRow.id.desc()).limit(1))


def consultation_count(session: Session, task: MissionTaskRow) -> int:
    return session.scalar(select(func.count(MissionTaskConsultationRow.id)).where(
        MissionTaskConsultationRow.workspace_id == task.workspace_id,
        MissionTaskConsultationRow.mission_id == task.mission_id,
        MissionTaskConsultationRow.task_id == task.id)) or 0


def consultation_run_summary(session, link):
    result = session.execute(select(ModelRunRow, ModelBudgetReservationRow)
        .join(AdvisoryModelHandoffRow, (AdvisoryModelHandoffRow.model_run_id == ModelRunRow.id) &
              (AdvisoryModelHandoffRow.workspace_id == ModelRunRow.workspace_id))
        .outerjoin(ModelBudgetReservationRow, (ModelBudgetReservationRow.run_id == ModelRunRow.id) &
                   (ModelBudgetReservationRow.workspace_id == ModelRunRow.workspace_id))
        .where(AdvisoryModelHandoffRow.workspace_id == link.workspace_id,
               AdvisoryModelHandoffRow.collaboration_id == link.collaboration_id)
        .order_by(ModelRunRow.created_at.desc(), ModelRunRow.id.desc()).limit(1)).first()
    if result is None:
        return None
    run, reservation = result
    if reservation and reservation.reserved_microcredits is not None:
        amounts = {"currency": CODEX_CREDIT, "reserved_microcredits": reservation.reserved_microcredits,
                   "settled_microcredits": reservation.actual_microcredits}
    else:
        amounts = {"reserved_microusd": reservation.reserved_microusd if reservation else None,
                   "settled_microusd": reservation.actual_microusd if reservation else None}
    return {
        "id": run.id, "state": run.state, "version": run.version,
        "model_calls": call_evidence(run, call_rows(session, run)),
        "reservation_state": reservation.state if reservation else None,
        **amounts,
    }


def work_task_views(session, wid, rows, *, actor=None):
    issues = assignment_issues(session, wid, rows)
    plans = approved_plans(session, wid, rows)
    qa = qa_summaries(session, wid, rows)
    result = []
    for task in rows:
        view = task_out(session, task, actor=actor)
        issue = issues.get(task.id)
        view.update(owner_issue=issue, functional_qa=qa.get(task.id), work_readiness=work_readiness(
            task, plans, issue, view["dependency_blockers"], MAX_ATTEMPTS))
        result.append(view)
    return result


def task_out(session: Session, task: MissionTaskRow, *, actor: str | None = None) -> dict:
    from agentic_company.task_evidence_policy import dependency_blockers

    prerequisites = prerequisite_ids(session, task.id)
    blockers = dependency_blockers(session, task, prerequisites, actor=actor)
    waiting = [item["prerequisite_id"] for item in blockers if item["prerequisite_id"]]
    link = latest_consultation(session, task.id)
    if task.state == "pending":
        readiness = "waiting_for_dependencies" if blockers else (
            "owner_required" if not task.owner_agent_id else "ready_to_start")
    elif task.state == "needs_changes":
        readiness = "rework_required" if task.attempts < MAX_ATTEMPTS else "attempts_exhausted"
    else:
        readiness = task.state
    return {
        "id": task.id, "mission_id": task.mission_id, "workspace_id": task.workspace_id,
        "plan_sha256": task.plan_sha256,
        "contract_revision": task.contract_revision,
        "contract_sha256": task.contract_sha256,
        "task_key": task.task_key,
        "title": task.title, "expected_result": task.expected_result,
        "required_capabilities": json.loads(task.required_capabilities_json),
        "owner_agent_id": task.owner_agent_id, "state": task.state,
        "readiness": readiness, "attempts": task.attempts,
        "attempt_limit": MAX_ATTEMPTS, "version": task.version,
        "local_wave_candidate": local_wave_candidate(session, task, actor=actor,
            dependency_blocked=bool(blockers), has_consultation=link is not None),
        "prerequisite_ids": prerequisites,
        "waiting_for_ids": waiting,
        "dependency_blockers": blockers,
        "work_reports": reports_for_task(session, task),
        "waiting_for_delegated_child_ids": outstanding_delegated_children(session, task, actor=actor),
        "delegation_depth": delegation_depth(session, task),
        "delegation_hop_limit": MAX_DELEGATION_HOPS,
        "evidence_kind": task.evidence_kind,
        "evidence_ref_id": task.evidence_ref_id,
        "evidence_sha256": task.evidence_sha256,
        "review_note": task.review_note, "review_level": task.review_level,
        "consultation_id": link.collaboration_id if link else None,
        "consultation_state": link.state if link else None,
        "consultation_error": link.error_code if link else None,
        "consultation_run": consultation_run_summary(session, link) if link else None,
        "consultation_count": consultation_count(session, task),
        "consultation_limit": MAX_CONSULTATIONS_PER_TASK,
        "created_at": task.created_at.isoformat() if task.created_at else None,
    }


def event(session: Session, task: MissionTaskRow, kind: str, old_state: str | None):
    session.add(MissionTaskEventRow(
        workspace_id=task.workspace_id, mission_id=task.mission_id,
        task_id=task.id, from_state=old_state, to_state=task.state,
        version=task.version, event_kind=kind, evidence_sha256=task.evidence_sha256,
        review_feedback=task.review_note if kind in {"advisory_review", "consultation_rework"} else None,
    ))


def move(session: Session, task: MissionTaskRow, expected: int, kind: str, **values):
    if task.version != expected:
        raise HTTPException(409, "Task version changed; reload before retry")
    previous = task.state
    changes = dict(values)
    changes["version"] = MissionTaskRow.version + 1
    changes["updated_at"] = utcnow()
    updated = session.execute(update(MissionTaskRow).where(
        MissionTaskRow.id == task.id, MissionTaskRow.version == expected,
        MissionTaskRow.state == previous,
    ).values(**changes))
    if updated.rowcount != 1:
        raise HTTPException(409, "Concurrent Task update; reload")
    session.refresh(task)
    event(session, task, kind, previous)
    return task


def advisory_proof(session: Session, request: CollaborationRequestRow) -> str:
    run = session.get(CollaborationRunRow, request.id)
    if request.kind != "consult" or request.state != "answered" or not request.response or (
        not run or run.state != "completed" or not run.trace_json
    ):
        raise HTTPException(409, "Completed consultation with model trace required")
    try:
        trace = json.loads(run.trace_json)
        if (trace.get("kind") != "model_advisory_no_tools" or
                trace.get("target_profile_id") != request.to_agent_id or
                not isinstance(trace.get("profile_version"), int)):
            raise ValueError("Invalid trace")
        text = json.dumps({
            "collaboration_id": request.id, "response": request.response,
            "trace": trace,
        }, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError):
        raise HTTPException(409, "Consultation trace is not valid") from None
    return hashlib.sha256(text.encode()).hexdigest()


def consultation_review_events(task: MissionTaskRow):
    return select(MissionTaskEventRow).where(
        MissionTaskEventRow.workspace_id == task.workspace_id,
        MissionTaskEventRow.mission_id == task.mission_id,
        MissionTaskEventRow.task_id == task.id,
        MissionTaskEventRow.to_state == "needs_changes",
        MissionTaskEventRow.event_kind.in_(("advisory_review", "consultation_rework")),
        MissionTaskEventRow.review_feedback.is_not(None))


def checked_rework_context(session, request, link, *, inspection=False):
    task = session.get(MissionTaskRow, link.task_id)
    if (not task or task.workspace_id != request.workspace_id or task.mission_id != request.mission_id or
            link.mission_id != task.mission_id or task.owner_agent_id != request.from_agent_id or
            (not inspection and task.state != "active")):
        raise ValueError("TASK_REWORK_SCOPE_CHANGED")
    matches = list(session.scalars(consultation_review_events(task).where(
        MissionTaskEventRow.version == link.review_version,
        MissionTaskEventRow.version < task.version).limit(2)))
    if len(matches) != 1 or not matches[0].review_feedback or "\x00" in matches[0].review_feedback:
        raise ValueError("TASK_REWORK_SCOPE_CHANGED")
    feedback = matches[0]
    context = {"version": feedback.version, "feedback": feedback.review_feedback,
               "prior_evidence_sha256": feedback.evidence_sha256}
    if feedback.evidence_sha256:
        prior = session.scalars(select(CollaborationRequestRow)
            .join(MissionTaskConsultationRow, MissionTaskConsultationRow.collaboration_id == CollaborationRequestRow.id)
            .where(MissionTaskConsultationRow.workspace_id == task.workspace_id,
                   MissionTaskConsultationRow.mission_id == task.mission_id,
                   MissionTaskConsultationRow.task_id == task.id,
                   CollaborationRequestRow.workspace_id == task.workspace_id,
                   CollaborationRequestRow.mission_id == task.mission_id,
                   MissionTaskConsultationRow.state == "delivered").limit(MAX_CONSULTATIONS_PER_TASK))
        for previous in prior:
            try:
                if advisory_proof(session, previous) == feedback.evidence_sha256:
                    context["prior_answer"] = previous.response
                    return context
            except HTTPException:
                continue
        raise ValueError("TASK_REWORK_EVIDENCE_CHANGED")
    return context


def would_cycle(session: Session, tid: str, prerequisite_id: str) -> bool:
    """Would tid -> prerequisite create a cycle? Edges point to requirements."""
    todo = [prerequisite_id]
    visited: set[str] = set()
    while todo:
        current = todo.pop()
        if current == tid:
            return True
        if current in visited:
            continue
        visited.add(current)
        if len(visited) > MAX_TASKS:
            return True  # Fail closed on unexpectedly large/corrupt graphs.
        todo.extend(prerequisite_ids(session, current))
    return False


def materialize_approved_tasks(session, mission, plan_sha):
    wid, mid = mission.workspace_id, mission.id
    try:
        raw = json.loads(mission.proposal_json)
    except (TypeError, ValueError, AttributeError):
        raise HTTPException(409, "Invalid approved plan") from None
    if not isinstance(raw, dict):
        raise HTTPException(409, "Invalid approved plan")
    steps = raw.get("steps")
    if "tasks" in raw and raw["tasks"] != []:
        try:
            plan = PlanDraft.model_validate(raw)
        except ValidationError:
            raise HTTPException(409, "Approved plan has an invalid Task graph") from None
        specs = [{"key": item.key, "title": item.title,
                  "deliverable": item.deliverable,
                  "capabilities": item.required_capabilities,
                  "depends_on": item.depends_on} for item in plan.tasks]
    else:
        if (not isinstance(steps, list) or not 1 <= len(steps) <= 12 or
                any(not isinstance(step, str) or len(step) > 400 or len(step.strip()) < 3 for step in steps)):
            raise HTTPException(409, "Approved plan cannot be converted to bounded tasks")
        specs = [{"key": f"step-{index + 1:02}", "title": step,
                  "deliverable": "Reviewed and evidenced output for the approved plan step.",
                  "capabilities": [],
                  "depends_on": [f"step-{index:02}"] if index else []}
                 for index, step in enumerate(steps)]
    contract = approved_contract(session, wid, mid, plan_sha)
    tasks = session.scalars(select(MissionTaskRow).where(
        MissionTaskRow.mission_id == mid, MissionTaskRow.workspace_id == wid
    )).all()
    if tasks:
        by_key = {row.task_key: row for row in tasks}
        if set(by_key) != {spec["key"] for spec in specs} or any(
            by_key[spec["key"]].title not in (spec["title"], spec["title"].strip()) or
            by_key[spec["key"]].expected_result != spec["deliverable"] or
            json.loads(by_key[spec["key"]].required_capabilities_json) != spec["capabilities"] or
            by_key[spec["key"]].plan_sha256 != plan_sha
            for spec in specs):
            raise HTTPException(409, "Mission already has a different Task graph")
        for spec in specs:
            if set(prerequisite_ids(session, by_key[spec["key"]].id)) != {
                    by_key[key].id for key in spec["depends_on"]}:
                raise HTTPException(409, "Previously materialized Task graph changed")
            task = by_key[spec["key"]]
            if contract:
                if (task.contract_revision != contract.revision or
                        task.contract_sha256 != contract.contract_sha256):
                    dispatch = session.get(TaskDispatchRow, task.id)
                    if task.state != "pending" or task.attempts > 0 or dispatch:
                        raise HTTPException(409, "Started or dispatched Task cannot change its approved contract")
                    move(session, task, task.version, "contract_bound",
                         contract_revision=contract.revision,
                         contract_sha256=contract.contract_sha256)
            elif task.contract_revision is not None or task.contract_sha256 is not None:
                raise HTTPException(409, "Task graph requires its approved Mission contract")
        return [by_key[spec["key"]] for spec in specs]
    by_key = {}
    for spec in specs:
        item = MissionTaskRow(
            workspace_id=wid, mission_id=mid, plan_sha256=plan_sha,
            contract_revision=contract.revision if contract else None,
            contract_sha256=contract.contract_sha256 if contract else None,
            task_key=spec["key"], title=spec["title"],
            expected_result=spec["deliverable"],
            required_capabilities_json=json.dumps(spec["capabilities"]),
        )
        session.add(item)
        session.flush()
        event(session, item, "created_from_plan", None)
        by_key[spec["key"]] = item
    for spec in specs:
        for dependency in spec["depends_on"]:
            session.add(MissionTaskDependencyRow(
                workspace_id=wid, mission_id=mid,
                task_id=by_key[spec["key"]].id, prerequisite_id=by_key[dependency].id,
            ))
    session.flush()
    return [by_key[spec["key"]] for spec in specs]


def register_task_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{wid}/missions/{mid}/tasks"

    @app.get(base)
    def list_tasks(wid: str, mid: str, request: Request):
        with factory() as session:
            if session.get(WorkspaceRow, wid) is None:
                raise HTTPException(404, "Workspace not found")
            mission = session.get(MissionRow, mid)
            if not mission or mission.workspace_id != wid:
                raise HTTPException(404, "Mission not found")
            rows = session.scalars(select(MissionTaskRow).where(
                MissionTaskRow.workspace_id == wid,
                MissionTaskRow.mission_id == mid,
            ).order_by(MissionTaskRow.created_at, MissionTaskRow.task_key)).all()
            return work_task_views(session, wid, rows, actor=principal(request))

    @app.get(base + "/{tid}/dispatch")
    def read_dispatch(wid: str, mid: str, tid: str):
        with factory() as session:
            task_or_404(session, wid, mid, tid)
            row = session.get(TaskDispatchRow, tid)
            return dispatch_view(session, row) if row else None

    @app.post(base + "/{tid}/work-reports", status_code=201)
    def submit_work_report(wid: str, mid: str, tid: str, request: Request, payload: NewWorkReport):
        with factory.begin() as session:
            lock_task_graph(session, mid)
            _, plan_sha = approved_mission(session, wid, mid)
            task = session.scalar(select(MissionTaskRow).where(
                MissionTaskRow.id == tid, MissionTaskRow.workspace_id == wid,
                MissionTaskRow.mission_id == mid).with_for_update())
            if task is None:
                raise HTTPException(404, "Task not found")
            require_task_contract(session, task, plan_sha)
            return record_work_report(session, task, plan_sha, principal(request), payload)

    @app.post(base + "/dispatch-wave", status_code=202)
    def queue_dispatch_wave(wid: str, mid: str, payload: ReviewedDispatchWave, request: Request):
        """Atomically stage a reviewed Local advisory wave, never send a model call."""
        try:
            with factory.begin() as session:
                return queue_reviewed_wave(session, wid, mid, payload,
                    actor=principal(request), secured=request.app.state.security.enabled)
        except IntegrityError:
            raise HTTPException(409, "Concurrent Task dispatch; refresh the reviewed wave") from None

    @app.post(base + "/{tid}/dispatch", status_code=202)
    def queue_dispatch(wid: str, mid: str, tid: str, payload: DispatchTask):
        """Queue an explicit DB-only dispatcher; no code/QA/release authority."""
        try:
            with factory.begin() as session:
                lock_task_graph(session, mid)
                mission, plan_sha = approved_mission(session, wid, mid)
                task = task_or_404(session, wid, mid, tid)
                row, _ = queue_task_dispatch(session, mission, plan_sha, task,
                    expected_version=payload.expected_version,
                    owner_capabilities=payload.owner_capabilities,
                    specialist_capabilities=payload.specialist_capabilities)
                session.flush()
                return dispatch_view(session, row)
        except IntegrityError:
            raise HTTPException(409, "Concurrent Task dispatch exists") from None

    @app.post(base + "/from-plan", status_code=201)
    def create_from_plan(wid: str, mid: str, payload: FromPlan):
        """Explicit, idempotent materialization. Planner does not start tasks."""
        with factory() as session:
            mission, plan_sha = approved_mission(session, wid, mid)
            lock_task_graph(session, mid)
            try:
                tasks = materialize_approved_tasks(session, mission, plan_sha)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent Task materialization") from None
            return [task_out(session, task) for task in tasks]

    @app.post(base, status_code=201)
    def create_task(wid: str, mid: str, payload: NewTask):
        with factory() as session:
            _, plan_sha = approved_mission(session, wid, mid)
            lock_task_graph(session, mid)
            title = payload.title.strip()
            expected_result = payload.expected_result.strip()
            if len(title) < 3 or len(expected_result) < 10:
                raise HTTPException(422, "Task title or deliverable is too short")
            if len(set(payload.prerequisite_ids)) != len(payload.prerequisite_ids):
                raise HTTPException(422, "Duplicate Task dependencies")
            if payload.owner_agent_id:
                agent_or_409(session, wid, payload.owner_agent_id)
            prior = session.scalar(select(MissionTaskRow).where(
                MissionTaskRow.mission_id == mid, MissionTaskRow.task_key == payload.task_key
            ))
            if prior:
                same = (prior.plan_sha256 == plan_sha and prior.title == title and
                        prior.expected_result == expected_result and
                        prior.owner_agent_id == payload.owner_agent_id and
                        set(prerequisite_ids(session, prior.id)) == set(payload.prerequisite_ids))
                if not same:
                    raise HTTPException(409, "Task key already exists with different content")
                return task_out(session, prior)
            if approved_contract(session, wid, mid, plan_sha):
                raise HTTPException(409, "Mission Tasks must be added through a new approved plan and contract revision")
            # Restrict graph size to keep dependency traversal bounded.
            if len(session.scalars(select(MissionTaskRow.id).where(
                MissionTaskRow.mission_id == mid
            ).limit(MAX_TASKS)).all()) >= MAX_TASKS:
                raise HTTPException(409, "Mission Task limit reached")
            for depid in payload.prerequisite_ids:
                prerequisite = task_or_404(session, wid, mid, depid)
                if prerequisite.state == "cancelled":
                    raise HTTPException(409, "Cancelled Task cannot be a prerequisite")
            row = MissionTaskRow(
                workspace_id=wid, mission_id=mid, plan_sha256=plan_sha,
                task_key=payload.task_key, title=title,
                expected_result=expected_result, owner_agent_id=payload.owner_agent_id,
            )
            session.add(row)
            session.flush()
            event(session, row, "created", None)
            for depid in payload.prerequisite_ids:
                session.add(MissionTaskDependencyRow(
                    workspace_id=wid, mission_id=mid, task_id=row.id, prerequisite_id=depid))
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent Task creation") from None
            return task_out(session, row)

    @app.get(base + "/{tid}")
    def get_task(wid: str, mid: str, tid: str, request: Request):
        with factory() as session:
            task = task_or_404(session, wid, mid, tid)
            return work_task_views(session, wid, [task], actor=principal(request))[0]

    @app.get(base + "/{tid}/consultations/{collaboration_id}/runs/{run_id}/context")
    def inspect_consultation_context(wid: str, mid: str, tid: str, collaboration_id: UUID,
                                     run_id: UUID, request: Request, response: Response):
        from agentic_company.consultation_context import consultation_context_view

        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            return consultation_context_view(session, wid, mid, tid, str(collaboration_id), str(run_id),
                                             principal(request), secured=request.app.state.security.enabled)

    @app.get(base + "/{tid}/events")
    def task_events(wid: str, mid: str, tid: str):
        with factory() as session:
            task_or_404(session, wid, mid, tid)
            rows = session.scalars(select(MissionTaskEventRow).where(
                MissionTaskEventRow.task_id == tid,
                MissionTaskEventRow.workspace_id == wid
            ).order_by(MissionTaskEventRow.created_at, MissionTaskEventRow.id)).all()
            return [{"event_kind": x.event_kind, "from_state": x.from_state,
                     "to_state": x.to_state, "version": x.version,
                     "evidence_sha256": x.evidence_sha256,
                     "review_feedback": x.review_feedback,
                     "created_at": x.created_at.isoformat()} for x in rows]

    @app.post(base + "/{tid}/assign")
    def assign_task(wid: str, mid: str, tid: str, payload: AssignTask):
        with factory() as session:
            _, plan_sha = approved_mission(session, wid, mid)
            task = task_or_404(session, wid, mid, tid)
            if task.plan_sha256 != plan_sha or task.state != "pending":
                raise HTTPException(409, "Only pending approved-plan Tasks can be assigned")
            require_task_contract(session, task, plan_sha)
            require_task_capabilities(agent_or_409(session, wid, payload.agent_id), task)
            if task.owner_agent_id == payload.agent_id:
                return task_out(session, task)
            if task.owner_agent_id is not None:
                raise HTTPException(409, "Task owner cannot change without accepted handoff")
            move(session, task, payload.expected_version, "assigned", owner_agent_id=payload.agent_id)
            session.commit()
            return task_out(session, task)

    @app.post(base + "/{tid}/auto-assign")
    def auto_assign(wid: str, mid: str, tid: str, payload: AutoAssign):
        """Deterministic capability matching within the scoped Workspace.

        This is local business routing only; an Agent profile does not grant
        a principal any tool credentials or ability to act as a human reviewer.
        """
        with factory() as session:
            _, plan_sha = approved_mission(session, wid, mid)
            task = task_or_404(session, wid, mid, tid)
            if task.plan_sha256 != plan_sha or task.state != "pending" or task.owner_agent_id:
                raise HTTPException(409, "Only an unassigned pending Task can be auto-routed")
            require_task_contract(session, task, plan_sha)
            if task.version != payload.expected_version:
                raise HTTPException(409, "Task version changed")
            desired = [item.casefold().strip() for item in payload.required_capabilities
                       if isinstance(item, str)]
            if (len(desired) != len(payload.required_capabilities) or
                    len(set(desired)) != len(desired) or any(
                        not re.fullmatch(r"[a-z][a-z0-9_.:-]{1,59}", cap)
                        for cap in desired
                    )):
                raise HTTPException(422, "Invalid or duplicated capability names")
            if not set(json.loads(task.required_capabilities_json)).issubset(desired):
                raise HTTPException(409, "Routing must include approved plan capabilities")
            active_load = {}
            for item in session.scalars(select(MissionTaskRow).where(
                MissionTaskRow.workspace_id == wid,
                MissionTaskRow.state.in_(["active", "review_ready"]),
                MissionTaskRow.owner_agent_id.is_not(None),
            )):
                active_load[item.owner_agent_id] = active_load.get(item.owner_agent_id, 0) + 1
            eligible = []
            for agent in session.scalars(select(AgentProfileRow).where(
                AgentProfileRow.workspace_id == wid, AgentProfileRow.enabled.is_(True),
            )):
                try:
                    capabilities = json.loads(agent.capabilities_json)
                    if not isinstance(capabilities, list):
                        continue
                    offered = {x.casefold().strip() for x in capabilities if isinstance(x, str)}
                except (ValueError, TypeError):
                    continue
                if set(desired).issubset(offered):
                    eligible.append(agent)
            if not eligible:
                raise HTTPException(409, "No enabled Agent matches the requested capabilities")
            chosen = min(eligible, key=lambda agent: (
                active_load.get(agent.id, 0), agent.name.casefold(), agent.id,
            ))
            move(session, task, payload.expected_version, "capability_assigned",
                 owner_agent_id=chosen.id)
            session.commit()
            return task_out(session, task)

    @app.post(base + "/{tid}/dependencies")
    def add_dependency(wid: str, mid: str, tid: str, payload: DependencyCreate):
        with factory() as session:
            _, plan_sha = approved_mission(session, wid, mid)
            lock_task_graph(session, mid)
            task = task_or_404(session, wid, mid, tid)
            prerequisite = task_or_404(session, wid, mid, payload.prerequisite_id)
            require_task_contract(session, task, plan_sha)
            require_task_contract(session, prerequisite, plan_sha)
            if task.plan_sha256 != plan_sha or prerequisite.plan_sha256 != plan_sha:
                raise HTTPException(409, "Stale Task plan")
            if task.state != "pending" or prerequisite.state == "cancelled":
                raise HTTPException(409, "Dependencies may change only before Task begins")
            if task.version != payload.expected_version:
                raise HTTPException(409, "Task version changed; reload")
            if payload.prerequisite_id in prerequisite_ids(session, tid):
                return task_out(session, task)
            if task.contract_revision is not None:
                raise HTTPException(409, "Change contract-bound dependencies through a reviewed plan revision")
            if len(prerequisite_ids(session, tid)) >= MAX_DEPS:
                raise HTTPException(409, "Task prerequisite limit reached")
            if would_cycle(session, tid, prerequisite.id):
                raise HTTPException(409, "Task dependency cycle")
            session.add(MissionTaskDependencyRow(
                workspace_id=wid, mission_id=mid, task_id=tid,
                prerequisite_id=prerequisite.id))
            move(session, task, payload.expected_version, "dependency_added")
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent dependency update") from None
            return task_out(session, task)

    @app.post(base + "/{tid}/start")
    def start_task(wid: str, mid: str, tid: str, payload: VersionedAction, request: Request):
        with factory() as session:
            lock_task_graph(session, mid)
            _, plan_sha = approved_mission(session, wid, mid)
            task = task_or_404(session, wid, mid, tid)
            if task.plan_sha256 != plan_sha:
                raise HTTPException(409, "Task plan changed")
            require_task_contract(session, task, plan_sha)
            if task.state not in {"pending", "needs_changes"}:
                raise HTTPException(409, "Only pending/rework Tasks can start")
            if not task.owner_agent_id:
                raise HTTPException(409, "Assign an accountable Agent first")
            require_task_capabilities(agent_or_409(session, wid, task.owner_agent_id), task)
            if pending_dependencies(session, task, actor=principal(request)):
                raise HTTPException(409, "Task prerequisites have not been reviewed")
            if task.attempts >= MAX_ATTEMPTS:
                raise HTTPException(409, "Task attempt budget exhausted")
            move(session, task, payload.expected_version, "started",
                 state="active", attempts=MissionTaskRow.attempts + 1,
                 evidence_kind=None, evidence_ref_id=None,
                 evidence_sha256=None, review_note=None, review_level=None)
            session.commit()
            return task_out(session, task, actor=principal(request))

    @app.post(base + "/{tid}/consult", status_code=202)
    def request_consultation(wid: str, mid: str, tid: str, payload: ConsultationCreate, http_request: Request):
        """Explicitly queue one specialist advisory run; never transfer owner."""
        with factory() as session:
            _, plan_sha = approved_mission(session, wid, mid)
            lock_task_graph(session, mid)
            task = task_or_404(session, wid, mid, tid)
            request = session.scalar(select(CollaborationRequestRow).where(
                CollaborationRequestRow.workspace_id == wid,
                CollaborationRequestRow.request_key == payload.request_key))
            if request is not None:
                previous = session.scalar(select(MissionTaskConsultationRow).where(
                    MissionTaskConsultationRow.workspace_id == wid,
                    MissionTaskConsultationRow.mission_id == mid,
                    MissionTaskConsultationRow.task_id == tid,
                    MissionTaskConsultationRow.collaboration_id == request.id))
                if (not previous or request.mission_id != mid or request.kind != "consult" or
                        request.from_agent_id != task.owner_agent_id or request.to_agent_id != payload.to_agent_id or
                        request.purpose != payload.purpose.strip() or
                        request.expected_result != payload.expected_result.strip() or
                        previous.delegation_return_id != payload.delegation_return_id):
                    raise HTTPException(409, "Collaboration key has already been used")
                return {"collaboration_id": request.id, "state": previous.state}
            if task.plan_sha256 != plan_sha or task.state != "active":
                raise HTTPException(409, "Start the approved Task before consultation")
            require_task_contract(session, task, plan_sha)
            if task.version != payload.expected_version:
                raise HTTPException(409, "Task version changed")
            if not task.owner_agent_id:
                raise HTTPException(409, "Task has no accountable owner")
            agent_or_409(session, wid, task.owner_agent_id)
            agent_or_409(session, wid, payload.to_agent_id)
            if payload.to_agent_id == task.owner_agent_id:
                raise HTTPException(422, "Consultation cannot target the same Agent")
            if len(payload.purpose.strip()) < 10 or len(payload.expected_result.strip()) < 10:
                raise HTTPException(422, "Consultation purpose/result cannot be blank")
            return_link = None
            if payload.delegation_return_id:
                return_link = session.get(TaskInteractionRow, payload.delegation_return_id)
                if (not return_link or return_link.workspace_id != wid or
                        return_link.mission_id != mid or return_link.task_id != tid or
                        verified_delegation_return(session, return_link) is None or
                        outstanding_delegated_children(session, task)):
                    raise HTTPException(409, "Verified child return required before continuation")
            latest = latest_consultation(session, tid)
            if latest and latest.state == "waiting":
                raise HTTPException(409, "Task already has an active consultation")
            if latest and latest.error_code == "CONSULTATION_OUTCOME_UNKNOWN":
                raise HTTPException(409, "Unknown consultation outcome requires operator reconciliation")
            if consultation_count(session, task) >= MAX_CONSULTATIONS_PER_TASK:
                raise HTTPException(409, "Task consultation limit reached")
            if latest and task.attempts <= 1 and return_link is None:
                raise HTTPException(409, "Additional consultation requires explicit Task rework")
            feedback = session.scalar(consultation_review_events(task)
                .where(MissionTaskEventRow.version < task.version)
                .order_by(MissionTaskEventRow.version.desc()).limit(1))
            if (latest and feedback and latest.review_version == feedback.version and return_link is None):
                raise HTTPException(409, "This review has already been used for continuation")
            if return_link and session.scalar(select(MissionTaskConsultationRow.id).where(
                    MissionTaskConsultationRow.workspace_id == wid,
                    MissionTaskConsultationRow.mission_id == mid,
                    MissionTaskConsultationRow.delegation_return_id == return_link.collaboration_id)):
                raise HTTPException(409, "Child return already continued")
            relation = CollaborationRequestRow(
                workspace_id=wid, mission_id=mid, parent_id=None,
                from_agent_id=task.owner_agent_id, to_agent_id=payload.to_agent_id,
                kind="consult", request_key=payload.request_key,
                purpose=payload.purpose.strip(),
                expected_result=payload.expected_result.strip(),
                state="pending",
            )
            session.add(relation)
            session.flush()
            pin_advisory_project(session, relation, tid, principal(http_request),
                                 secured=http_request.app.state.security.enabled)
            session.add(CollaborationRunRow(
                collaboration_id=relation.id, workspace_id=wid,
                state="queued", attempts=0))
            session.add(MissionTaskConsultationRow(
                workspace_id=wid, mission_id=mid, task_id=tid,
                collaboration_id=relation.id,
                delegation_return_id=payload.delegation_return_id,
                review_version=feedback.version if feedback else None, state="waiting", context_packet_version=1))
            event(session, task, "consultation_queued", task.state)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent Task consultation") from None
            return {"collaboration_id": relation.id, "state": "waiting"}

    @app.post(base + "/{tid}/review")
    def review_task(wid: str, mid: str, tid: str, payload: ReviewTask, http_request: Request):
        """Human decision about advisory evidence, not QA/production."""
        from agentic_company.mission_documents import _require_write_authority

        with factory() as session:
            _require_write_authority(session, http_request, wid, principal(http_request), "review")
            _, plan_sha = approved_mission(session, wid, mid)
            lock_task_graph(session, mid)
            task = task_or_404(session, wid, mid, tid)
            if task.plan_sha256 != plan_sha or task.state != "review_ready":
                raise HTTPException(409, "Only submitted advisory evidence can be reviewed")
            require_task_contract(session, task, plan_sha)
            if task.version != payload.expected_version:
                raise HTTPException(409, "Task version changed")
            if task.evidence_kind != "consultation" or not task.evidence_ref_id:
                raise HTTPException(409, "Task has no supported advisory evidence")
            request = session.get(CollaborationRequestRow, task.evidence_ref_id)
            if (not task_consultation_delivered(session, task) or not request or
                    request.workspace_id != wid or request.mission_id != mid or
                    request.from_agent_id != task.owner_agent_id or
                    request.to_agent_id == task.owner_agent_id or
                    advisory_proof(session, request) != task.evidence_sha256):
                raise HTTPException(409, "Consultation evidence changed after submission")
            if payload.decision == "accepted" and outstanding_delegated_children(session, task, actor=principal(http_request)):
                raise HTTPException(409, "Delegated child Tasks need independent review first")
            if len(payload.note.strip()) < 10 or "\x00" in payload.note:
                raise HTTPException(422, "A meaningful review note is required")
            reviewed = payload.decision == "accepted"
            move(session, task, payload.expected_version, "advisory_review",
                 state="reviewed" if reviewed else "needs_changes",
                 review_note=payload.note.strip(),
                 review_level="advisory_only" if reviewed else None)
            session.commit()
            return task_out(session, task, actor=principal(http_request))

    @app.post(base + "/{tid}/request-rework")
    def request_rework(wid: str, mid: str, tid: str, payload: ReviewTask):
        """An exhausted/invalid consultation cannot be silently retried."""
        with factory() as session:
            _, plan_sha = approved_mission(session, wid, mid)
            task = task_or_404(session, wid, mid, tid)
            latest = latest_consultation(session, tid)
            if (task.plan_sha256 != plan_sha or task.state != "active" or
                    not latest or latest.state not in {"blocked", "invalid"} or
                    latest.error_code == "CONSULTATION_OUTCOME_UNKNOWN"):
                raise HTTPException(409, "A blocked consultation is required before rework")
            require_task_contract(session, task, plan_sha)
            if task.attempts >= MAX_ATTEMPTS:
                raise HTTPException(409, "Task attempt budget exhausted")
            if len(payload.note.strip()) < 10 or "\x00" in payload.note or payload.decision != "changes_required":
                raise HTTPException(422, "Explicit reason for rework required")
            move(session, task, payload.expected_version, "consultation_rework",
                 state="needs_changes", review_note=payload.note.strip())
            session.commit()
            return task_out(session, task)

    @app.post(base + "/{tid}/adopt-handoff")
    def adopt_handoff(wid: str, mid: str, tid: str, payload: AdoptHandoff):
        """Respect the already accepted Mission handoff; never self-transfer."""
        with factory() as session:
            _, plan_sha = approved_mission(session, wid, mid)
            task = task_or_404(session, wid, mid, tid)
            transfer = session.get(CollaborationRequestRow, payload.collaboration_id)
            if (task.plan_sha256 != plan_sha or task.state in {"reviewed", "cancelled"} or
                not task.owner_agent_id or not transfer or
                transfer.workspace_id != wid or transfer.mission_id != mid or
                transfer.kind != "handoff" or transfer.state != "accepted" or
                transfer.from_agent_id != task.owner_agent_id):
                raise HTTPException(409, "Exact accepted handoff from Task owner required")
            require_task_contract(session, task, plan_sha)
            agent_or_409(session, wid, transfer.to_agent_id)
            current_mission_owner = session.get(MissionOwnerRow, mid)
            if not current_mission_owner or current_mission_owner.agent_id != transfer.to_agent_id:
                raise HTTPException(409, "Mission handoff no longer matches current accountable owner")
            move(session, task, payload.expected_version, "owner_handoff",
                 owner_agent_id=transfer.to_agent_id)
            session.commit()
            return task_out(session, task)
