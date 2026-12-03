"""Read current mission task assignments and revision-bound QA for work surfaces."""
import hashlib
import json
from collections import defaultdict

from sqlalchemy import and_, select

from agentic_company.db import (AgentProfileRow, MissionApprovalRow, MissionExecutionRow, MissionRow,
                         MissionTaskRow, TaskDeliveryRow)
from agentic_company.task_qa_flow import TaskQAJobRow, TaskQAReviewRow

QA_REVIEW_STATES = {"functional_qa_ready_for_independent_review", "functional_qa_failed"}


def task_candidates(task, tasks, agents, capabilities, required):
    needs = required[task.id]
    opposite = "coding" if "quality_assurance" in needs else "quality_assurance" if "coding" in needs else None
    excluded = {other.owner_agent_id for other in tasks if other.id != task.id and opposite in required[other.id]}
    return [agent for agent in agents if agent.id not in excluded and needs.issubset(capabilities[agent.id])]


def owner_issue(task, tasks, agents, capabilities, required):
    if task.state != "pending" or task.owner_principal_id:
        return None
    candidates = task_candidates(task, tasks, agents, capabilities, required)
    if task.owner_agent_id:
        if any(agent.id == task.owner_agent_id for agent in candidates):
            return None
        code, message = "review_owner", "existing owner requires review"
    else:
        needs = ", ".join(sorted(required[task.id])) or "coordination"
        code = "assign_owner" if candidates else "missing_capability"
        message = f"assign an accountable Agent for {needs}" if candidates else f"no enabled Agent for {needs}"
    return {"code": code, "task_id": task.id, "message": f"{task.title}: {message}",
            "required_capabilities": sorted(required[task.id])}


def assignment_issues(session, wid, rows):
    pending = [t for t in rows if t.mission_id and t.state == "pending"]
    if not pending:
        return {}
    siblings = defaultdict(list)
    target_ids = {task.id for task in pending}
    mission_ids = {task.mission_id for task in pending}
    for task in session.scalars(select(MissionTaskRow).where(
            MissionTaskRow.workspace_id == wid, MissionTaskRow.mission_id.in_(mission_ids))):
        siblings[(task.mission_id, task.plan_sha256)].append(task)
    agents = session.scalars(select(AgentProfileRow).where(
        AgentProfileRow.workspace_id == wid, AgentProfileRow.enabled.is_(True))).all()
    capabilities = {agent.id: set(json.loads(agent.capabilities_json)) for agent in agents}
    result = {}
    for group in siblings.values():
        required = {task.id: set(json.loads(task.required_capabilities_json)) for task in group}
        for task in group:
            if task.id not in target_ids:
                continue
            issue = owner_issue(task, group, agents, capabilities, required)
            if issue:
                result[task.id] = issue
    return result


def approved_plans(session, wid, rows):
    ids = {task.mission_id for task in rows if task.mission_id}
    if not ids:
        return {}
    result = {}
    for mid, proposal, approval in session.execute(
            select(MissionRow.id, MissionRow.proposal_json, MissionApprovalRow.plan_sha256)
            .outerjoin(MissionApprovalRow, and_(MissionApprovalRow.mission_id == MissionRow.id,
                                                MissionApprovalRow.workspace_id == wid))
            .where(MissionRow.workspace_id == wid, MissionRow.id.in_(ids))):
        proposal_sha = hashlib.sha256(proposal.encode()).hexdigest() if proposal else None
        result[mid] = (proposal_sha, approval)
    return result


def work_readiness(task, plans, owner_problem, waits, attempt_limit):
    if not task.mission_id:
        return None
    current, approved = plans.get(task.mission_id, (None, None))
    if current and task.plan_sha256 != current:
        return "earlier_plan"
    if task.state != "pending":
        return None
    if not current or current != approved:
        return "plan_review"
    if owner_problem:
        return owner_problem["code"]
    if waits:
        return "waiting_for_dependencies"
    if task.attempts >= attempt_limit:
        return "attempts_exhausted"
    return "ready_to_start" if task.owner_agent_id else "owner_required"


def current_qa(session, wid, *, task_ids=None, awaiting_review=False):
    """Only describe QA for the same approved plan, task, delivery and applied revision."""
    job = TaskQAJobRow
    statement = (select(job, MissionTaskRow.title, TaskQAReviewRow.verdict, MissionRow.proposal_json)
        .join(MissionTaskRow, and_(job.task_id == MissionTaskRow.id, job.mission_id == MissionTaskRow.mission_id,
                                   job.plan_sha256 == MissionTaskRow.plan_sha256))
        .join(MissionRow, MissionRow.id == job.mission_id)
        .join(MissionApprovalRow, and_(MissionApprovalRow.mission_id == job.mission_id,
                                       MissionApprovalRow.plan_sha256 == job.plan_sha256))
        .join(TaskDeliveryRow, and_(TaskDeliveryRow.task_id == job.task_id, TaskDeliveryRow.execution_id == job.execution_id,
                                    TaskDeliveryRow.mission_id == job.mission_id, TaskDeliveryRow.plan_sha256 == job.plan_sha256,
                                    TaskDeliveryRow.worktree_id == job.worktree_id))
        .join(MissionExecutionRow, and_(MissionExecutionRow.id == job.execution_id,
                                        MissionExecutionRow.mission_id == job.mission_id,
                                        MissionExecutionRow.plan_sha256 == job.plan_sha256, MissionExecutionRow.worktree_id == job.worktree_id,
                                        MissionExecutionRow.replacement_sha256 == job.source_sha256))
        .outerjoin(TaskQAReviewRow, TaskQAReviewRow.job_id == job.job_id)
        .where(job.workspace_id == wid, MissionTaskRow.workspace_id == wid, MissionRow.workspace_id == wid,
               MissionApprovalRow.workspace_id == wid, TaskDeliveryRow.workspace_id == wid,
               MissionExecutionRow.workspace_id == wid))
    if task_ids is not None:
        if not task_ids:
            return
        statement = statement.where(job.task_id.in_(task_ids))
    if awaiting_review:
        statement = statement.join(AgentProfileRow, and_(
            AgentProfileRow.workspace_id == wid, AgentProfileRow.id == job.owner_agent_id,
            AgentProfileRow.version == job.owner_profile_version, AgentProfileRow.enabled.is_(True),
        )).where(
            MissionTaskRow.state == "active", MissionTaskRow.owner_agent_id == job.owner_agent_id,
            TaskDeliveryRow.state == "functional_qa_required", TaskDeliveryRow.owner_agent_id == job.owner_agent_id,
            MissionExecutionRow.state.in_({"review_ready", "reviewed"}), job.state.in_(QA_REVIEW_STATES),
            job.receipt_run_id.is_not(None), TaskQAReviewRow.job_id.is_(None),
        )
    statement = statement.order_by(job.created_at.desc(), job.job_id).execution_options(yield_per=128)
    for row, title, verdict, proposal in session.execute(statement):
        if not proposal or hashlib.sha256(proposal.encode()).hexdigest() != row.plan_sha256:
            continue
        if row.receipt_run_id:
            # Every current surface, including the review inbox, must derive
            # its status from the same authoritative live-generation proof.
            # Import lazily because the QA bridge uses this query.
            from agentic_company.task_qa_bridge import current_task_qa_proof
            task = session.get(MissionTaskRow, row.task_id, populate_existing=True)
            proof, _ = current_task_qa_proof(session, task) if task else (None, None)
            if not proof or proof["job"].job_id != row.job_id:
                continue
            verdict = proof["review"].verdict if proof["review"] else None
        elif awaiting_review or row.state in QA_REVIEW_STATES | {"review_accepted", "rework_required"}:
            continue
        yield row, title, verdict


def qa_summary(job, verdict):
    return {"state": job.state, "verdict": verdict, "revision": job.source_sha256,
            "job_id": job.job_id, "receipt_id": job.receipt_run_id, "version": job.version}


def qa_summaries(session, wid, rows):
    return {job.task_id: qa_summary(job, verdict)
            for job, _, verdict in current_qa(session, wid, task_ids=[row.id for row in rows if row.mission_id])}
