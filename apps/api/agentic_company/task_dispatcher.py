"""Opt-in Task-to-Agent dispatch through the existing real LangGraph advisory worker.

This worker only changes durable PostgreSQL business/queue records. It never
runs shell tools, executes repository code, accepts QA, or changes ownership
without the pre-approved dispatch request's declared capability constraints.
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
from agentic_company.secrets import database_url as resolve_database_url
import time

from fastapi import HTTPException
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, aliased, sessionmaker

from agentic_company.db import (
    AgentProfileRow, CollaborationRequestRow, CollaborationRunRow,
    MissionApprovalRow, MissionRow, MissionTaskConsultationRow, MissionTaskDependencyRow, MissionTaskRow,
    OrganizationRelationRow,
    TaskDispatchRow, WorkspaceRow, make_session_factory,
)
from agentic_company.mission_execution_policy import (
    MAX_ACTIVE_DISPATCHES, PLANNED_DISPATCH_STATE, approved_advisory_plan_state,
    lock_local_dispatch_claim,
)
from agentic_company.mission_tasks import (
    MAX_ATTEMPTS, approved_mission, clean_capabilities, delegation_projects, latest_consultation, lock_task_graph,
    move, pending_dependencies, require_task_contract,
)

LOG = logging.getLogger("agentic_company.task_dispatcher")
# An unknown send or missing linked Run continues to occupy its slot.
SETTLED_DISPATCH_RUNS = ("completed", "blocked", "failed", "invalid", "cancelled")


def active_dispatches(wid, mid):
    intent = aliased(TaskDispatchRow)
    link = aliased(MissionTaskConsultationRow)
    run = aliased(CollaborationRunRow)
    return (select(func.count()).select_from(intent)
            .outerjoin(link, (link.id == intent.consultation_id) &
                       (link.workspace_id == intent.workspace_id) &
                       (link.mission_id == intent.mission_id) & (link.task_id == intent.task_id))
            .outerjoin(run, (run.collaboration_id == link.collaboration_id) &
                       (run.workspace_id == intent.workspace_id))
            .where(intent.workspace_id == wid, intent.mission_id == mid,
                   intent.state == "dispatched",
                   or_(run.state.is_(None), run.state.notin_(SETTLED_DISPATCH_RUNS))))


def capabilities_match(agent: AgentProfileRow, required: list[str]) -> bool:
    if not agent.enabled:
        return False
    try:
        declared = json.loads(agent.capabilities_json)
        if not isinstance(declared, list):
            return False
        offered = {value.casefold().strip() for value in declared if isinstance(value, str)}
    except (TypeError, ValueError):
        return False
    return set(required).issubset(offered)


def pick_specialist(session: Session, wid: str, owner: AgentProfileRow,
                    required: list[str]) -> AgentProfileRow | None:
    candidates = [agent for agent in session.scalars(select(AgentProfileRow).where(
        AgentProfileRow.workspace_id == wid,
        AgentProfileRow.enabled.is_(True),
    )) if agent.id != owner.id and capabilities_match(agent, required)]
    if not candidates:
        return None
    # Prefer a declared consult edge; never infer authorization from a profile name.
    related = set(session.scalars(select(OrganizationRelationRow.target_id).where(
        OrganizationRelationRow.workspace_id == wid,
        OrganizationRelationRow.source_id == owner.id,
        OrganizationRelationRow.kind == "consults",
    )).all())
    return min(candidates, key=lambda agent: (
        agent.id not in related, agent.name.casefold(), agent.id,
    ))


def resolve_dispatch_agents(session, wid, task, owner_required, specialist_required):
    """Use the same capability routing at admission and again at claim."""
    if task.owner_agent_id:
        owner = session.get(AgentProfileRow, task.owner_agent_id, populate_existing=True)
        if not owner or owner.workspace_id != wid or not capabilities_match(owner, owner_required):
            return None, None, "OWNER_CAPABILITY_MISMATCH"
    else:
        available = [agent for agent in session.scalars(select(AgentProfileRow).where(
            AgentProfileRow.workspace_id == wid, AgentProfileRow.enabled.is_(True),
        ).execution_options(populate_existing=True)) if capabilities_match(agent, owner_required)]
        if not available:
            return None, None, "NO_CAPABLE_OWNER"
        owner = min(available, key=lambda agent: (agent.name.casefold(), agent.id))
    specialist = pick_specialist(session, wid, owner, specialist_required)
    if not specialist:
        return None, None, "NO_CAPABLE_SPECIALIST"
    return owner, specialist, None


def claimable_dispatches(*, secured: bool):
    """SQL readiness prefilter; the real evidence check still runs under locks.

    An unfinished predecessor must not let an old waiting intent occupy the
    head of the global queue. Cancelled or missing predecessors reach the
    authoritative check and are blocked rather than dispatched.
    """
    dependency = aliased(MissionTaskDependencyRow)
    prerequisite = aliased(MissionTaskRow)
    task = aliased(MissionTaskRow)
    mission = aliased(MissionRow)
    workspace = aliased(WorkspaceRow)
    unfinished = (select(dependency.task_id)
                  .join(prerequisite, and_(
                      prerequisite.id == dependency.prerequisite_id,
                      prerequisite.workspace_id == dependency.workspace_id,
                      prerequisite.mission_id == dependency.mission_id,
                  ))
                  .where(dependency.workspace_id == TaskDispatchRow.workspace_id,
                         dependency.mission_id == TaskDispatchRow.mission_id,
                         dependency.task_id == TaskDispatchRow.task_id,
                         prerequisite.state.notin_(("reviewed", "cancelled")))
                  .correlate(TaskDispatchRow).exists())
    bad_dependency = (select(dependency.task_id)
                      .outerjoin(prerequisite, and_(
                          prerequisite.id == dependency.prerequisite_id,
                          prerequisite.workspace_id == dependency.workspace_id,
                          prerequisite.mission_id == dependency.mission_id,
                      ))
                      .where(dependency.workspace_id == TaskDispatchRow.workspace_id,
                             dependency.mission_id == TaskDispatchRow.mission_id,
                             dependency.task_id == TaskDispatchRow.task_id,
                             or_(prerequisite.id.is_(None), prerequisite.state == "cancelled"))
                      .correlate(TaskDispatchRow).exists())
    approval = aliased(MissionApprovalRow)
    current_task = (select(task.id)
                    .join(approval, and_(approval.mission_id == task.mission_id,
                                         approval.workspace_id == task.workspace_id,
                                         approval.plan_sha256 == task.plan_sha256))
                    .where(task.id == TaskDispatchRow.task_id,
                           task.workspace_id == TaskDispatchRow.workspace_id,
                           task.mission_id == TaskDispatchRow.mission_id,
                           task.state == "pending", task.version == TaskDispatchRow.expected_version,
                           task.contract_revision == TaskDispatchRow.contract_revision,
                           task.contract_sha256 == TaskDispatchRow.contract_sha256)
                    .correlate(TaskDispatchRow).exists())
    current_mission = (select(mission.id).where(
        mission.id == TaskDispatchRow.mission_id,
        mission.workspace_id == TaskDispatchRow.workspace_id,
        mission.state.in_(("approved", "review_ready", "reviewed")),
    ).correlate(TaskDispatchRow).exists())
    current_workspace = (select(workspace.id).where(
        workspace.id == TaskDispatchRow.workspace_id, workspace.archived_at.is_(None),
    ).correlate(TaskDispatchRow).exists())
    planned_ready = or_(~unfinished, bad_dependency, ~current_task, ~current_mission, ~current_workspace)
    if secured:
        # A profile change revokes Local-only planned execution.
        planned_ready = TaskDispatchRow.state == PLANNED_DISPATCH_STATE
    return or_(TaskDispatchRow.state == "queued",
               and_(TaskDispatchRow.state == PLANNED_DISPATCH_STATE, planned_ready))


def process_one(factory: sessionmaker, *, secured: bool = False) -> bool:
    """Claim and dispatch one intent atomically; no model call in this transaction."""
    with factory.begin() as session:
        if not lock_local_dispatch_claim(session):
            return False
        dispatch = session.scalar(
            select(TaskDispatchRow).where(
                claimable_dispatches(secured=secured),
                active_dispatches(TaskDispatchRow.workspace_id, TaskDispatchRow.mission_id)
                .correlate(TaskDispatchRow).scalar_subquery() < MAX_ACTIVE_DISPATCHES,
            ).order_by(TaskDispatchRow.created_at, TaskDispatchRow.task_id)
            .with_for_update(skip_locked=True).limit(1)
        )
        if dispatch is None:
            return False
        lock_task_graph(session, dispatch.mission_id)
        if session.scalar(active_dispatches(dispatch.workspace_id, dispatch.mission_id)) >= MAX_ACTIVE_DISPATCHES:
            # Keep the durable intent queued; a concurrent claim filled the wave.
            return False

        def block(reason: str) -> bool:
            dispatch.state = "blocked"
            dispatch.error_code = reason
            return True

        planned = dispatch.state == PLANNED_DISPATCH_STATE
        if planned and secured:
            return block("LOCAL_DISPATCH_AUTHORITY_REQUIRED")
        try:
            mission, approved_sha = approved_mission(
                session, dispatch.workspace_id, dispatch.mission_id
            )
        except HTTPException:
            return block("TASK_PLAN_NOT_APPROVED")

        workspace = session.get(WorkspaceRow, dispatch.workspace_id, populate_existing=True)
        if not workspace or workspace.archived_at is not None:
            return block("WORKSPACE_DISPATCH_NOT_ALLOWED")
        if mission.state not in {"approved", "review_ready", "reviewed"}:
            return block("MISSION_DISPATCH_NOT_ALLOWED")

        task = session.scalar(select(MissionTaskRow).where(
            MissionTaskRow.id == dispatch.task_id,
            MissionTaskRow.workspace_id == dispatch.workspace_id,
            MissionTaskRow.mission_id == dispatch.mission_id,
        ).with_for_update().execution_options(populate_existing=True))
        if (not task or task.workspace_id != dispatch.workspace_id or
                task.mission_id != dispatch.mission_id or
                task.plan_sha256 != approved_sha or task.state != "pending" or
                task.version != dispatch.expected_version):
            return block("TASK_CHANGED_BEFORE_DISPATCH")
        try:
            contract = require_task_contract(session, task, approved_sha)
        except HTTPException:
            return block("TASK_CONTRACT_CHANGED")
        if (dispatch.contract_revision != (contract.revision if contract else None) or
                dispatch.contract_sha256 != (contract.contract_sha256 if contract else None)):
            return block("DISPATCH_CONTRACT_CHANGED")
        # This actorless dispatcher cannot issue or refresh a Project executor
        # pin. Recheck even if a Project link appeared after intent admission.
        if delegation_projects(session, task):
            return block("PROJECT_DISPATCH_AUTHORITY_REQUIRED")
        if task.attempts >= MAX_ATTEMPTS:
            return block("TASK_ATTEMPTS_EXHAUSTED")
        if planned:
            waiting, blocker = approved_advisory_plan_state(session, mission, task)
            if blocker:
                return block(blocker)
            if waiting:
                # Evidence changed between candidate selection and claim.
                # Preserve the intent without allocating an execution slot.
                return False
        elif pending_dependencies(session, task):
            return block("TASK_DEPENDENCIES_PENDING")
        if latest_consultation(session, task.id):
            return block("TASK_ALREADY_HAS_CONSULTATION")

        try:
            owner_required = clean_capabilities(json.loads(dispatch.owner_capabilities_json))
            specialist_required = clean_capabilities(json.loads(dispatch.specialist_capabilities_json))
            required = json.loads(task.required_capabilities_json)
            if (not owner_required or not specialist_required or len(owner_required) > 5 or
                    len(specialist_required) > 5 or not isinstance(required, list) or
                    not set(required).issubset(owner_required)):
                return block("DISPATCH_CAPABILITY_SCOPE_CHANGED")
        except (HTTPException, TypeError, ValueError, AttributeError):
            return block("DISPATCH_CAPABILITY_SCOPE_INVALID")
        owner, specialist, blocker = resolve_dispatch_agents(
            session, dispatch.workspace_id, task, owner_required, specialist_required,
        )
        if blocker:
            return block(blocker)

        # The Task ID is server-generated; a stable short hash gives one dispatch key.
        request_key = "dispatch-" + hashlib.sha256(
            (dispatch.mission_id + ":" + task.id).encode()
        ).hexdigest()[:28]
        consultation = CollaborationRequestRow(
            workspace_id=dispatch.workspace_id, mission_id=dispatch.mission_id,
            parent_id=None, from_agent_id=owner.id, to_agent_id=specialist.id,
            kind="consult", request_key=request_key,
            purpose="Investigate Task: " + task.title,
            expected_result=task.expected_result, hops=1, state="pending",
        )
        session.add(consultation)
        session.flush()
        session.add(CollaborationRunRow(
            collaboration_id=consultation.id, workspace_id=dispatch.workspace_id,
            state="queued", attempts=0,
        ))
        task_link = MissionTaskConsultationRow(
            workspace_id=dispatch.workspace_id, mission_id=dispatch.mission_id,
            task_id=task.id, collaboration_id=consultation.id, state="waiting", context_packet_version=1,
        )
        session.add(task_link)
        session.flush()
        move(session, task, dispatch.expected_version, "advisory_dispatched",
             owner_agent_id=owner.id, state="active",
             attempts=MissionTaskRow.attempts + 1)
        dispatch.state = "dispatched"
        dispatch.consultation_id = task_link.id
        dispatch.error_code = None
        return True


from agentic_company.worker_observation import observed_worker


@observed_worker('dispatcher')
def main() -> None:
    logging.basicConfig(level=logging.INFO)
    url = resolve_database_url()
    if not url.startswith("postgresql"):
        raise RuntimeError("Task dispatcher requires PostgreSQL")
    engine, factory = make_session_factory(url, expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
    LOG.info("Task dispatcher ready: explicit advisory-only requests")
    try:
        mode = os.getenv("AGENTIC_COMPANY_SECURITY_MODE", "oidc")
        if mode not in {"local", "oidc"}:
            raise RuntimeError("Task dispatcher security mode is invalid")
        while True:
            if not process_one(factory, secured=mode == "oidc"):
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
