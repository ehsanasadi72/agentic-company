"""Prepare accountable repair work from one explicit, exact-plan decision."""
import json
from datetime import datetime, timezone
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from agentic_company.assistant_repair_scope import confirmed_repair_project, repair_owner, repair_project
from agentic_company.conversations import principal
from agentic_company.db import (AgentProfileRow,
                         MissionApprovalRow, MissionExecutionRow, MissionRow, MissionTaskRow, MissionTaskWorkReportRow,
                         RepositoryCheckoutRow, WorkspaceAssistantRow)
from agentic_company.mission_delivery import digest, record_plan_approval
from agentic_company.mission_tasks import lock_task_graph, materialize_approved_tasks, move, pending_dependencies
from agentic_company.project_scope import ProjectScopeError, require_project_executor
from agentic_company.project_scope_models import ProjectCheckoutRow
from agentic_company.security import allowed, principal_id
from agentic_company.security_models import WorkspaceMemberRow
from agentic_company.task_work_status import current_qa, owner_issue, qa_summary, task_candidates
from agentic_company.task_work_reports import reports_for_task

APPROVE_ROUTE = "/api/workspaces/{workspace_id}/missions/{mission_id}/approve"
COORDINATE_ROUTE = "/api/workspaces/{workspace_id}/missions/{mission_id}/coordinate"


class CoordinateRepair(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_project_id: UUID | None = None


def repair_tasks(session, wid, mid):
    return session.execute(select(MissionTaskRow, AgentProfileRow.name).outerjoin(
        AgentProfileRow, (AgentProfileRow.workspace_id == MissionTaskRow.workspace_id) &
        (AgentProfileRow.id == MissionTaskRow.owner_agent_id)).where(
        MissionTaskRow.workspace_id == wid, MissionTaskRow.mission_id == mid).order_by(MissionTaskRow.created_at, MissionTaskRow.id)).all()


def current_repair_rows(mission, rows):
    current_sha = digest(mission.proposal_json) if mission.proposal_json else None
    return [(task, name) for task, name in rows if current_sha and task.plan_sha256 == current_sha]


def repair_task_summaries(session, tasks):
    summaries = []
    for task, name in tasks:
        summary = task_summary(task, name)
        reports = reports_for_task(session, task)
        if reports:
            summary["reported_work"] = reports[0]["kind"] if reports[0]["artifact"] else "unavailable"
        summaries.append(summary)
    return summaries


def repair_summary(session, wid, mid, *, actor, may_prepare=None):
    mission = session.get(MissionRow, mid)
    if not mission or mission.workspace_id != wid:
        raise HTTPException(404, "Assistant repair not found")
    rows = repair_tasks(session, wid, mid)
    project = repair_project(session, wid, mid)
    current_rows = current_repair_rows(mission, rows)
    issues = repair_issues(session, mission, project, [task for task, _ in current_rows], actor)
    result = {
        "state": mission.state,
        "tasks": repair_task_summaries(session, current_rows),
        "blockers": [issue["message"] for issue in issues],
    }
    if may_prepare is not None:
        result["progress"] = repair_progress(session, mission, project, rows, issues, may_prepare)
    return result


def task_summary(task, owner_name):
    return {"title":task.title, "state":task.state, "owner_name":owner_name}


def can_approve_repair(request, wid):
    security = request.app.state.security
    return not security.enabled or allowed(security.role(wid, request.state.principal), "POST", APPROVE_ROUTE)


def saved_actor_can_approve(session, settings, wid, actor):
    if settings.mode == "local":
        return actor == "local-operator"
    if actor in {principal_id(settings.issuer, subject) for subject in settings.admin_subjects}:
        return True
    member = session.get(WorkspaceMemberRow, (wid, actor), with_for_update=True, populate_existing=True)
    return bool(member and allowed(member.role, "POST", APPROVE_ROUTE))


def enabled_agents(session, wid):
    return session.scalars(select(AgentProfileRow).where(
        AgentProfileRow.workspace_id == wid, AgentProfileRow.enabled.is_(True))
        .order_by(AgentProfileRow.name, AgentProfileRow.id)).all()


def repair_blockers(session, mission, project, tasks, actor, *, agents=None):
    return [issue["message"] for issue in repair_issues(session, mission, project, tasks, actor, agents=agents)]


def issue(code, message, *, task=None, capabilities=()):
    return {"code": code, "message": message, "task_id": task.id if task else None,
            "required_capabilities": sorted(capabilities)}


def repair_issues(session, mission, project, tasks, actor, *, agents=None):
    if mission.state not in {"proposed", "approved"}:
        return []
    blockers = []
    approval = session.get(MissionApprovalRow, mission.id)
    if (mission.state == "proposed" or not mission.proposal_json or not approval or
            approval.workspace_id != mission.workspace_id or approval.plan_sha256 != digest(mission.proposal_json)):
        blockers.append(issue("plan_review", "The current plan needs approval"))
    if mission.state == "approved" and not tasks:
        blockers.append(issue("prepare_tasks", "Tasks have not been prepared from the approved plan"))
    if not project:
        return [*blockers, issue("choose_project", "Confirm one active Project before preparing this repair.")]

    if agents is None:
        agents = enabled_agents(session, mission.workspace_id)
    capabilities = {agent.id: set(json.loads(agent.capabilities_json)) for agent in agents}
    required = {task.id: set(json.loads(task.required_capabilities_json)) for task in tasks}
    for task in tasks:
        assignment = owner_issue(task, tasks, agents, capabilities, required)
        if assignment:
            blockers.append(assignment)

    wid = mission.workspace_id
    try:
        require_project_executor(session, wid, project.id, actor)
    except ProjectScopeError:
        blockers.append(issue("executor_access", "Project execution access is missing for your account"))
    if not session.scalar(select(ProjectCheckoutRow.checkout_id).join(RepositoryCheckoutRow,
            (RepositoryCheckoutRow.workspace_id == ProjectCheckoutRow.workspace_id) &
            (RepositoryCheckoutRow.id == ProjectCheckoutRow.checkout_id)).where(
            ProjectCheckoutRow.workspace_id == wid, ProjectCheckoutRow.project_id == project.id,
            ProjectCheckoutRow.enabled.is_(True), RepositoryCheckoutRow.state == "ready",
            ProjectCheckoutRow.revision_sha == RepositoryCheckoutRow.revision_sha).limit(1)):
        blockers.append(issue("checkout_needed", "An approved repository checkout is missing"))
    return blockers

def can_prepare_repair(request, wid):
    security = request.app.state.security
    if not security.enabled:
        return True
    role = security.role(wid, request.state.principal)
    return allowed(role, "POST", COORDINATE_ROUTE)


def repair_progress(session, mission, project, rows, issues, may_prepare):
    """Read recorded work and prerequisites without authorizing a mutation."""
    plan_sha = digest(mission.proposal_json) if mission.proposal_json else None
    tasks = []
    current_ids = {task.id for task, _ in rows if plan_sha and task.plan_sha256 == plan_sha}
    issues = [entry for entry in issues if not entry["task_id"] or entry["task_id"] in current_ids]
    task_issues = {entry["task_id"]: entry for entry in issues if entry["task_id"]}
    approval_needed = any(entry["code"] == "plan_review" for entry in issues)
    for task, owner_name in rows:
        owner_issue = task_issues.get(task.id)
        code = "earlier_plan" if task.id not in current_ids else None
        if code is None and task.state == "pending":
            if owner_issue:
                code = owner_issue["code"]
            elif not task.owner_agent_id and not task.owner_principal_id:
                code = "assign_owner"
            elif pending_dependencies(session, task):
                code = "waiting_for_prerequisites"
            elif project and not approval_needed:
                code = "ready"
        tasks.append({"id": task.id, **task_summary(task, owner_name),
                      "owned": bool(task.owner_agent_id or task.owner_principal_id), "readiness": code,
                      "owner_agent_id": task.owner_agent_id})

    execution = session.scalar(select(MissionExecutionRow).where(
        MissionExecutionRow.workspace_id == mission.workspace_id, MissionExecutionRow.mission_id == mission.id,
        MissionExecutionRow.plan_sha256 == plan_sha)) if plan_sha else None
    qa = next(current_qa(session, mission.workspace_id, task_ids=current_ids), None) if execution else None
    reported_task = session.scalar(select(MissionTaskWorkReportRow.task_id).where(
        MissionTaskWorkReportRow.workspace_id == mission.workspace_id,
        MissionTaskWorkReportRow.mission_id == mission.id, MissionTaskWorkReportRow.plan_sha256 == plan_sha,
        MissionTaskWorkReportRow.task_id.in_(current_ids)).order_by(
            MissionTaskWorkReportRow.created_at.desc(), MissionTaskWorkReportRow.id).limit(1)) if current_ids else None

    by_code = {entry["code"]: entry for entry in reversed(issues)}
    next_step = next((by_code[code] for code in ("choose_project", "plan_review", "prepare_tasks")
                      if code in by_code), None)
    if not next_step:
        next_step = next(iter(task_issues.values()), None)
    if not next_step and mission.state == "approved":
        next_step = next((by_code[code] for code in ("executor_access", "checkout_needed") if code in by_code), None)
    return {"project": {"id": project.id, "name": project.name} if project else None,
            "plan_sha256": plan_sha, "checked_at": datetime.now(timezone.utc).isoformat(),
            "next_step": next_step, "tasks": tasks, "issues": issues,
            "execution_state": execution.state if execution else None, "work_reported": reported_task is not None,
            "work_report_task_id": reported_task,
            "qa": {"task_id": qa[0].task_id, **qa_summary(qa[0], qa[2])} if qa else None,
            "can_prepare": (may_prepare and project is not None and plan_sha is not None and
                            (mission.state == "proposed" or mission.state == "approved" and not approval_needed))}


def coordinate_repair(session, wid, mid, expected_sha, *, actor, may_approve, expected_project_id):
    mission = session.get(MissionRow, mid, with_for_update=True, populate_existing=True)
    origin = repair_owner(session, wid, mid)
    if not mission or mission.workspace_id != wid or not origin:
        raise HTTPException(404, "Assistant repair not found")
    if not mission.proposal_json or digest(mission.proposal_json) != expected_sha:
        raise HTTPException(409, "The repair plan changed. Review the current version before continuing.")
    if mission.state not in {"proposed", "approved"}:
        raise HTTPException(409, "This repair is outside the work preparation stage")
    lock_task_graph(session, mid)
    project = confirmed_repair_project(session, wid, mid, expected_project_id)
    if mission.state == "proposed" and not may_approve:
        raise HTTPException(403, "A workspace reviewer must approve this plan before work can be prepared.")

    approval = record_plan_approval(session, mission, expected_sha)
    tasks = materialize_approved_tasks(session, mission, approval.plan_sha256)
    agents = enabled_agents(session, wid)
    by_id = {agent.id: agent for agent in agents}
    capabilities = {agent.id: set(json.loads(agent.capabilities_json)) for agent in agents}
    required = {task.id: set(json.loads(task.required_capabilities_json)) for task in tasks}
    settings = session.get(WorkspaceAssistantRow, wid)
    coordinator = by_id.get(settings.agent_id if settings else origin.agent_id)
    for task in sorted(tasks, key=lambda item: ("quality_assurance" in required[item.id], item.task_key)):
        if task.owner_agent_id or task.state != "pending":
            continue
        owner = (next(iter(task_candidates(task, tasks, agents, capabilities, required)), None)
                 if required[task.id] else coordinator)
        if owner:
            move(session, task, task.version, "repair_owner_assigned", owner_agent_id=owner.id)
    return {"mission_id":mid, "project_name":project.name, "plan_sha256":approval.plan_sha256,
            "tasks":[task_summary(task, by_id[task.owner_agent_id].name if task.owner_agent_id in by_id else None)
                     for task in tasks],
            "blockers":repair_blockers(session, mission, project, tasks, actor, agents=agents)}


def register_mission_coordination(app, factory):
    @app.get(COORDINATE_ROUTE)
    def readiness(workspace_id: str, mission_id: str, request: Request):
        with factory() as session:
            if not repair_owner(session, workspace_id, mission_id):
                raise HTTPException(404, "Assistant repair not found")
            role_can_prepare = can_prepare_repair(request, workspace_id)
            mission = session.get(MissionRow, mission_id)
            if mission and mission.state == "proposed":
                role_can_prepare = role_can_prepare and can_approve_repair(request, workspace_id)
            return repair_summary(session, workspace_id, mission_id, actor=principal(request),
                                  may_prepare=role_can_prepare)

    @app.post(COORDINATE_ROUTE)
    def coordinate(workspace_id: str, mission_id: str, payload: CoordinateRepair, request: Request):
        try:
            with factory.begin() as session:
                return coordinate_repair(session, workspace_id, mission_id, payload.expected_plan_sha256,
                    actor=principal(request), may_approve=can_approve_repair(request, workspace_id),
                    expected_project_id=payload.expected_project_id)
        except IntegrityError:
            raise HTTPException(409, "Repair work changed. Refresh before continuing.") from None
