"""Find repeated functional QA failures and propose changes to future plans."""
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import CollaborationRequestRow, MissionTaskConsultationRow, ProjectMissionLinkRow, ProjectRow, ProjectTaskLinkRow
from agentic_company.mission_tasks import advisory_proof
from agentic_company.process_improvement_models import ProcessImprovementRow
from agentic_company.project_advisory import advisory_projects
from agentic_company.project_scope import ProjectScopeError, require_project_executor
from agentic_company.skill_improvements import hash_data, require_admin_in_transaction
from agentic_company.task_qa_flow import TaskQAJobRow
from agentic_company.task_qa_registry import TaskQAReceiptRow


ROUTE = "/api/workspaces/{workspace_id}/projects/{project_id}/process-improvements"
RULE_VERSION = "earlier-functional-qa-v1"
RECOMMENDATION = (
    "Add a step to run the approved functional checks on a representative change before the final QA handoff. "
    "Record the result and link the receipt in the plan. Keep the independent final review and its acceptance criteria."
)


class SaveProposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def require_scope(session, workspace_id, project_id, actor):
    try:
        require_project_executor(session, workspace_id, project_id, actor)
    except ProjectScopeError:
        raise HTTPException(404, "Project is unavailable") from None


def qa_receipts(workspace_id, *fields):
    return select(*fields).join_from(TaskQAJobRow, TaskQAReceiptRow,
        (TaskQAReceiptRow.run_id == TaskQAJobRow.receipt_run_id) &
        (TaskQAReceiptRow.workspace_id == TaskQAJobRow.workspace_id) &
        (TaskQAReceiptRow.mission_id == TaskQAJobRow.mission_id) &
        (TaskQAReceiptRow.task_id == TaskQAJobRow.task_id) &
        (TaskQAReceiptRow.execution_id == TaskQAJobRow.execution_id)).where(
            TaskQAJobRow.workspace_id == workspace_id)


def failed_runs(workspace_id):
    return qa_receipts(workspace_id, TaskQAJobRow, TaskQAReceiptRow).where(
        TaskQAReceiptRow.result_state == "functional_qa_failed", TaskQAReceiptRow.functional_tests == "failed")


def case_evidence(session, project_id, job, receipt, report_id=None):
    if advisory_projects(session, job.workspace_id, job.mission_id, job.task_id) != [project_id]:
        return None
    reports = select(CollaborationRequestRow).join(MissionTaskConsultationRow,
        (MissionTaskConsultationRow.collaboration_id == CollaborationRequestRow.id) &
        (MissionTaskConsultationRow.workspace_id == CollaborationRequestRow.workspace_id) &
        (MissionTaskConsultationRow.mission_id == CollaborationRequestRow.mission_id)).where(
            MissionTaskConsultationRow.workspace_id == job.workspace_id,
            MissionTaskConsultationRow.mission_id == job.mission_id,
            MissionTaskConsultationRow.task_id == job.task_id,
            MissionTaskConsultationRow.state == "delivered", CollaborationRequestRow.state == "answered")
    if report_id:
        reports = reports.where(CollaborationRequestRow.id == report_id)
    report = session.scalar(reports.order_by(MissionTaskConsultationRow.created_at.desc(),
        MissionTaskConsultationRow.id.desc()).limit(1))
    if not report:
        return None
    try:
        report_sha = advisory_proof(session, report)
    except HTTPException:
        return None
    return {"job_id": job.job_id, "task_id": job.task_id, "mission_id": job.mission_id,
            "plan_sha256": job.plan_sha256, "test_revision_sha256": job.test_revision_sha256,
            "receipt_run_id": receipt.run_id, "receipt_sha256": receipt.receipt_sha256,
            "report_id": report.id, "report_sha256": report_sha}


def preview_proposals(session, workspace_id, project_id):
    recent = datetime.now(timezone.utc) - timedelta(days=30)
    mission_link = select(ProjectMissionLinkRow.mission_id).where(
        ProjectMissionLinkRow.workspace_id == workspace_id, ProjectMissionLinkRow.project_id == project_id)
    task_link = select(ProjectTaskLinkRow.task_id).where(
        ProjectTaskLinkRow.workspace_id == workspace_id, ProjectTaskLinkRow.project_id == project_id)
    rows = session.execute(failed_runs(workspace_id).where(TaskQAReceiptRow.created_at >= recent,
        or_(TaskQAJobRow.mission_id.in_(mission_link), TaskQAJobRow.task_id.in_(task_link)))
        .order_by(TaskQAReceiptRow.created_at.desc(), TaskQAJobRow.job_id.desc()).limit(40)).all()
    groups = defaultdict(dict)
    for job, receipt in rows:
        group = groups[job.test_revision_sha256]
        if job.task_id in group or len(group) >= 2:
            continue
        case = case_evidence(session, project_id, job, receipt)
        if case:
            group[job.task_id] = case
    return [
        {"test_revision_sha256": sha, "proposed_change": RECOMMENDATION, "evidence": cases,
         "evidence_sha256": hash_data([RULE_VERSION, workspace_id, project_id, sha, cases])}
        for sha, group in groups.items() if len(group) == 2
        for cases in [sorted(group.values(), key=lambda case: case["task_id"])]
    ]


def proposals_for(workspace_id, project_id):
    return select(ProcessImprovementRow).where(ProcessImprovementRow.workspace_id == workspace_id,
                                                ProcessImprovementRow.project_id == project_id)


def saved_view(session, row):
    result = {"id": row.id, "version": row.version, "created_at": row.created_at,
              "test_revision_sha256": row.test_revision_sha256, "evidence_sha256": row.evidence_sha256}
    cases = json.loads(row.evidence_json)
    for case in cases:
        pair = session.execute(failed_runs(row.workspace_id).where(TaskQAJobRow.job_id == case["job_id"],
            TaskQAReceiptRow.run_id == case["receipt_run_id"])).one_or_none()
        if not pair or case_evidence(session, row.project_id, *pair, case["report_id"]) != case:
            return {**result, "state": "stale"}
    return {**result, "state": "proposed", "evidence": cases, "proposed_change": row.proposed_change}


def register_process_improvement_routes(app: FastAPI, factory: sessionmaker):
    @app.get(ROUTE)
    def list_process_improvements(workspace_id: str, project_id: UUID, request: Request):
        pid = str(project_id)
        with factory() as session:
            require_scope(session, workspace_id, pid, principal(request))
            history = session.scalars(proposals_for(workspace_id, pid)
                .order_by(ProcessImprovementRow.created_at.desc(), ProcessImprovementRow.id.desc()).limit(20)).all()
            return {"suggestions": preview_proposals(session, workspace_id, pid),
                    "proposals": [saved_view(session, row) for row in history]}

    @app.post(ROUTE, status_code=201)
    def save_process_improvement(workspace_id: str, project_id: UUID, payload: SaveProposal, request: Request):
        pid = str(project_id)
        actor = principal(request)
        try:
            with factory.begin() as session:
                require_admin_in_transaction(session, request, workspace_id, actor)
                session.scalar(select(ProjectRow).where(ProjectRow.workspace_id == workspace_id, ProjectRow.id == pid)
                               .with_for_update())
                require_scope(session, workspace_id, pid, actor)
                scope = proposals_for(workspace_id, pid)
                previous = session.scalar(scope.where(ProcessImprovementRow.evidence_sha256 == payload.evidence_sha256))
                if previous:
                    return saved_view(session, previous)
                proposal = next((item for item in preview_proposals(session, workspace_id, pid)
                    if item["evidence_sha256"] == payload.evidence_sha256), None)
                if not proposal:
                    raise HTTPException(409, "Evidence changed. Refresh the process review.")
                sha = proposal["test_revision_sha256"]
                version = session.scalar(select(func.max(ProcessImprovementRow.version)).where(
                    ProcessImprovementRow.workspace_id == workspace_id, ProcessImprovementRow.project_id == pid,
                    ProcessImprovementRow.test_revision_sha256 == sha))
                row = ProcessImprovementRow(workspace_id=workspace_id, project_id=pid, test_revision_sha256=sha,
                    evidence_sha256=payload.evidence_sha256, version=(version or 0) + 1, created_by=actor,
                    proposed_change=proposal["proposed_change"], evidence_json=json.dumps(proposal["evidence"]))
                session.add(row)
                session.flush()
                return saved_view(session, row)
        except IntegrityError:
            raise HTTPException(409, "Process review changed concurrently. Refresh the existing proposal.") from None
