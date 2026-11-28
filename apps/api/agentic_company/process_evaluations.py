"""Evaluate opt-in process changes using scoped QA receipts from a follow-up plan."""
import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from agentic_company.conversations import principal
from agentic_company.db import MissionApprovalRow, MissionRow, ProjectMissionLinkRow, WorkspaceRow
from agentic_company.goal_schedules import as_utc
from agentic_company.mission_tasks import approved_mission
from agentic_company.process_improvement_models import ProcessEvaluationRow, ProcessEvaluationScheduleRow, ProcessImprovementRow
from agentic_company.process_improvements import ROUTE, proposals_for, qa_receipts, require_scope, saved_view
from agentic_company.project_advisory import advisory_projects
from agentic_company.security_models import WorkspaceMemberRow
from agentic_company.skill_improvements import require_admin_in_transaction
from agentic_company.task_qa_flow import TaskQAJobRow
from agentic_company.task_qa_registry import TaskQAReceiptRow


BASE = ROUTE + "/{improvement_id}/evaluation"
LOG = logging.getLogger(__name__)
MAX_TASKS = 100


class EvaluationSchedule(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mission_id: UUID
    plan_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    interval_days: int = Field(ge=1, le=30)
    max_checks: int = Field(ge=1, le=8)
    confirm: Literal[True]


def allowed_owner(session, workspace_id, actor, secured):
    if not secured:
        return actor == "local-operator"
    member = session.get(WorkspaceMemberRow, (workspace_id, actor))
    return bool(member and member.role == "admin")


def proposal_in_scope(session, wid, pid, iid, actor):
    require_scope(session, wid, pid, actor)
    row = session.scalar(proposals_for(wid, pid).where(ProcessImprovementRow.id == iid))
    if not row:
        raise HTTPException(404, "Process improvement not found")
    return row


def baseline_missions(proposal):
    return {item["mission_id"] for item in json.loads(proposal.evidence_json)}


def validate_plan(session, proposal, mission_id, plan_sha256):
    mission, current = approved_mission(session, proposal.workspace_id, mission_id)
    if (mission_id in baseline_missions(proposal) or current != plan_sha256 or
            advisory_projects(session, proposal.workspace_id, mission_id, None) != [proposal.project_id]):
        raise HTTPException(409, "Choose a distinct approved follow-up Mission in this Project")
    return mission


def evaluation_view(session, proposal):
    schedule = session.get(ProcessEvaluationScheduleRow, proposal.id)
    if not schedule:
        return {"schedule": None, "checks": []}
    checks = session.scalars(select(ProcessEvaluationRow).where(ProcessEvaluationRow.improvement_id == proposal.id)
                             .order_by(ProcessEvaluationRow.due_at.desc())).all()
    return {"schedule": {"mission_id": schedule.mission_id, "plan_sha256": schedule.plan_sha256,
        "interval_days": schedule.interval_days, "max_checks": schedule.max_checks,
        "remaining_checks": schedule.remaining_checks, "next_due_at": schedule.next_due_at},
        "checks": [{"due_at": result.due_at, "recorded_at": result.recorded_at, "outcome": result.outcome,
                    "passed_tasks": result.passed_tasks, "failed_tasks": result.failed_tasks} for result in checks]}


def register_process_evaluation_routes(app: FastAPI, factory):
    @app.get(BASE)
    def inspect(workspace_id: str, project_id: UUID, improvement_id: UUID, request: Request):
        with factory() as session:
            row = proposal_in_scope(session, workspace_id, str(project_id), str(improvement_id), principal(request))
            view = evaluation_view(session, row)
            candidates = []
            if view["schedule"] is None and saved_view(session, row)["state"] == "proposed":
                approved = session.execute(select(MissionRow.id, MissionRow.objective, MissionApprovalRow.plan_sha256)
                    .join(MissionApprovalRow, (MissionApprovalRow.mission_id == MissionRow.id) &
                          (MissionApprovalRow.workspace_id == MissionRow.workspace_id))
                    .join(ProjectMissionLinkRow, (ProjectMissionLinkRow.mission_id == MissionRow.id) &
                          (ProjectMissionLinkRow.workspace_id == MissionRow.workspace_id))
                    .where(MissionRow.workspace_id == workspace_id, ProjectMissionLinkRow.project_id == str(project_id),
                           MissionRow.id.not_in(baseline_missions(row)))
                    .order_by(MissionApprovalRow.approved_at.desc(), MissionRow.id.desc()).limit(30)).all()
                for mid, title, digest in approved:
                    try:
                        validate_plan(session, row, mid, digest)
                    except HTTPException:
                        continue
                    candidates.append({"mission_id": mid, "title": title[:120], "plan_sha256": digest})
            return {**view, "candidates": candidates}

    @app.put(BASE, status_code=201)
    def schedule_checks(workspace_id: str, project_id: UUID, improvement_id: UUID,
                        payload: EvaluationSchedule, request: Request):
        actor = principal(request)
        mid = str(payload.mission_id)
        try:
            with factory.begin() as session:
                require_admin_in_transaction(session, request, workspace_id, actor)
                if not allowed_owner(session, workspace_id, actor, request.app.state.security.enabled):
                    raise HTTPException(403, "An enrolled Workspace administrator must own the evaluation")
                row = proposal_in_scope(session, workspace_id, str(project_id), str(improvement_id), actor)
                previous = session.get(ProcessEvaluationScheduleRow, row.id)
                if previous:
                    exact = (previous.mission_id, previous.plan_sha256, previous.interval_days, previous.max_checks)
                    if exact != (mid, payload.plan_sha256, payload.interval_days, payload.max_checks):
                        raise HTTPException(409, "This proposal already has an evaluation schedule")
                    return evaluation_view(session, row)
                if saved_view(session, row)["state"] != "proposed":
                    raise HTTPException(409, "Review the current source evidence first")
                validate_plan(session, row, mid, payload.plan_sha256)
                now = datetime.now(timezone.utc)
                session.add(ProcessEvaluationScheduleRow(improvement_id=row.id, mission_id=mid,
                    plan_sha256=payload.plan_sha256, owner_principal_id=actor, max_checks=payload.max_checks,
                    remaining_checks=payload.max_checks, interval_days=payload.interval_days, created_at=now,
                    next_due_at=now + timedelta(days=payload.interval_days)))
                return evaluation_view(session, row)
        except IntegrityError:
            raise HTTPException(409, "Evaluation schedule changed concurrently") from None

    @app.delete(BASE, status_code=204)
    def stop_checks(workspace_id: str, project_id: UUID, improvement_id: UUID, request: Request):
        actor = principal(request)
        with factory.begin() as session:
            require_admin_in_transaction(session, request, workspace_id, actor)
            row = proposal_in_scope(session, workspace_id, str(project_id), str(improvement_id), actor)
            schedule = session.get(ProcessEvaluationScheduleRow, row.id, with_for_update=True)
            if not schedule:
                raise HTTPException(404, "Evaluation schedule not found")
            schedule.next_due_at = None


def count_qa(session, proposal, schedule, due):
    recent = qa_receipts(proposal.workspace_id, TaskQAJobRow.task_id, TaskQAReceiptRow.functional_tests,
        func.row_number().over(partition_by=TaskQAJobRow.task_id,
            order_by=(TaskQAReceiptRow.created_at.desc(), TaskQAReceiptRow.run_id.desc())).label("latest"))
    recent = recent.where(TaskQAJobRow.mission_id == schedule.mission_id,
        TaskQAJobRow.plan_sha256 == schedule.plan_sha256, TaskQAJobRow.test_revision_sha256 == proposal.test_revision_sha256,
        TaskQAReceiptRow.functional_tests.in_(("passed", "failed")),
        TaskQAReceiptRow.created_at >= schedule.created_at, TaskQAReceiptRow.created_at <= due).subquery()
    cases = session.execute(select(recent.c.task_id, recent.c.functional_tests).where(recent.c.latest == 1)
        .order_by(recent.c.task_id).limit(MAX_TASKS + 1)).all()
    if len(cases) > MAX_TASKS:
        return 0, 0, "sample_limit_reached"
    outcomes = [status for tid, status in cases if advisory_projects(
        session, proposal.workspace_id, schedule.mission_id, tid) == [proposal.project_id]]
    passed, failed = outcomes.count("passed"), outcomes.count("failed")
    outcome = "review_needed" if failed else "no_recurrence_observed" if passed >= 2 else "insufficient_evidence"
    return passed, failed, outcome


def process_due_evaluation(factory, *, secured, now=None):
    instant = datetime.now(timezone.utc) if now is None else now
    with factory.begin() as session:
        available = session.execute(select(ProcessEvaluationScheduleRow, ProcessImprovementRow)
            .join(ProcessImprovementRow, ProcessImprovementRow.id == ProcessEvaluationScheduleRow.improvement_id)
            .where(ProcessEvaluationScheduleRow.next_due_at <= instant, ProcessEvaluationScheduleRow.remaining_checks > 0)
            .order_by(ProcessEvaluationScheduleRow.next_due_at, ProcessEvaluationScheduleRow.improvement_id)
            .limit(1).with_for_update(of=ProcessEvaluationScheduleRow, skip_locked=True)).one_or_none()
        if not available:
            return False
        schedule, proposal = available
        due = as_utc(schedule.next_due_at)
        try:
            workspace = session.get(WorkspaceRow, proposal.workspace_id)
            if (not workspace or workspace.archived_at is not None or
                    not allowed_owner(session, proposal.workspace_id, schedule.owner_principal_id, secured)):
                raise HTTPException(409, "Evaluation access changed")
            require_scope(session, proposal.workspace_id, proposal.project_id, schedule.owner_principal_id)
            validate_plan(session, proposal, schedule.mission_id, schedule.plan_sha256)
            if saved_view(session, proposal)["state"] != "proposed":
                raise HTTPException(409, "Baseline evidence changed")
        except HTTPException:
            passed, failed, outcome = 0, 0, "scope_changed"
        else:
            passed, failed, outcome = count_qa(session, proposal, schedule, due)
        remaining = schedule.remaining_checks - 1
        following = due + timedelta(days=schedule.interval_days) if remaining and outcome != "scope_changed" else None
        changed = session.execute(update(ProcessEvaluationScheduleRow).where(
            ProcessEvaluationScheduleRow.improvement_id == proposal.id,
            ProcessEvaluationScheduleRow.next_due_at == schedule.next_due_at,
            ProcessEvaluationScheduleRow.remaining_checks == schedule.remaining_checks)
            .values(next_due_at=following, remaining_checks=remaining))
        if changed.rowcount != 1:
            return False
        session.add(ProcessEvaluationRow(improvement_id=proposal.id, due_at=due, recorded_at=instant,
            passed_tasks=passed, failed_tasks=failed, outcome=outcome))
        return True


async def run_process_evaluations(factory, secured, stop):
    while not stop.is_set():
        try:
            await asyncio.wait_for(stop.wait(), timeout=20)
        except TimeoutError:
            try:
                await asyncio.to_thread(process_due_evaluation, factory, secured=secured)
            except SQLAlchemyError:
                LOG.warning("Process evaluation database operation unavailable")
