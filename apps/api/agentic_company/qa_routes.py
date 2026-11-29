"""Create and inspect static QA jobs from canonical Mission/Execution records.

This local single-owner API has no filesystem access and never determines DONE.
"""
import json

from fastapi import FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    GitWorktreeRow, MissionApprovalRow, MissionExecutionRow, MissionPatchDraftRow,
    MissionRow, QAAuditRow, RepositoryCheckoutRow, WorkspaceRow,
)
from agentic_company.mission_delivery import digest


def as_response(row: QAAuditRow) -> dict:
    return {
        "execution_id": row.execution_id, "mission_id": row.mission_id,
        "workspace_id": row.workspace_id, "state": row.state,
        "attempts": row.attempts, "error_code": row.error_code,
        "report": json.loads(row.report_json) if row.report_json else None,
        "functional_tests": "not_run", "release_ready": False,
        "note": "Historical static inspection only; code may change after this check.",
    }


def verified_proposal(session, execution: MissionExecutionRow):
    """Model edits require exact accepted proposal evidence; manual edits cannot
    impersonate them. Returns the canonical patch or None for a manual edit.
    """
    evidence = json.loads(execution.evidence_json) if execution.evidence_json else {}
    draft = session.scalar(select(MissionPatchDraftRow).where(
        MissionPatchDraftRow.mission_id == execution.mission_id,
    ))
    if draft is None:
        if any(field in evidence for field in ("proposal_id", "proposal_sha256", "provenance")):
            raise HTTPException(409, "Model edit requires proposal-bound evidence; no accepted proposal exists")
        return None
    if (evidence.get("provenance") != "exact_patch_acceptance" or
            evidence.get("proposal_id") != draft.id or
            evidence.get("proposal_sha256") != draft.replacement_sha256 or
            draft.state != "accepted" or
            draft.workspace_id != execution.workspace_id or
            draft.worktree_id != execution.worktree_id or
            draft.file_path != execution.file_path or
            draft.plan_sha256 != execution.plan_sha256 or
            draft.snapshot_sha256 != execution.expected_sha256 or
            draft.replacement_sha256 != execution.replacement_sha256 or
            draft.replacement is None or digest(draft.replacement) != execution.replacement_sha256):
        raise HTTPException(409, "Model proposal is not bound to this execution")
    return draft


def valid_execution(session, workspace_id: str, mission_id: str):
    if session.get(WorkspaceRow, workspace_id) is None:
        raise HTTPException(404, "Workspace not found")
    mission = session.get(MissionRow, mission_id)
    if mission is None or mission.workspace_id != workspace_id:
        raise HTTPException(404, "Mission not found")
    execution = session.scalar(select(MissionExecutionRow).where(
        MissionExecutionRow.mission_id == mission_id,
        MissionExecutionRow.workspace_id == workspace_id,
    ))
    if execution is None or execution.state not in {"review_ready", "reviewed"}:
        raise HTTPException(409, "Applied execution with byte-integrity evidence required")
    approval = session.get(MissionApprovalRow, mission_id)
    if (not approval or approval.workspace_id != workspace_id or
            not mission.proposal_json or approval.plan_sha256 != digest(mission.proposal_json) or
            approval.plan_sha256 != execution.plan_sha256):
        raise HTTPException(409, "Approved plan no longer matches execution")
    worktree = session.get(GitWorktreeRow, execution.worktree_id)
    checkout = session.get(RepositoryCheckoutRow, worktree.checkout_id) if worktree else None
    if (not worktree or worktree.workspace_id != workspace_id or worktree.state != "ready" or
            not checkout or checkout.workspace_id != workspace_id or checkout.state != "ready"):
        raise HTTPException(409, "Execution worktree is no longer ready")
    try:
        evidence = json.loads(execution.evidence_json) if execution.evidence_json else {}
    except (ValueError, TypeError):
        evidence = {}
    required = {
        "verification": "byte_integrity_only",
        "functional_tests": "not_run",
        "approval_sha256": execution.plan_sha256,
        "file_path": execution.file_path,
        "before_sha256": execution.expected_sha256,
        "after_sha256": execution.replacement_sha256,
        "worktree_id": execution.worktree_id,
    }
    if any(evidence.get(key) != value for key, value in required.items()):
        raise HTTPException(409, "Execution evidence cannot be bound to this artifact")
    verified_proposal(session, execution)
    return execution


def register_qa_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/missions/{mission_id}/execution/qa"

    @app.get(base)
    def qa_status(workspace_id: str, mission_id: str):
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            mission = session.get(MissionRow, mission_id)
            if mission is None or mission.workspace_id != workspace_id:
                raise HTTPException(404, "Mission not found")
            row = session.scalar(select(QAAuditRow).where(
                QAAuditRow.mission_id == mission_id,
                QAAuditRow.workspace_id == workspace_id,
            ))
            return as_response(row) if row else None

    @app.post(base, status_code=202)
    def request_qa(workspace_id: str, mission_id: str):
        with factory() as session:
            execution = valid_execution(session, workspace_id, mission_id)
            existing = session.get(QAAuditRow, execution.id)
            if existing:
                if (existing.mission_id, existing.workspace_id, existing.worktree_id,
                    existing.plan_sha256, existing.file_path, existing.applied_sha256) != (
                    mission_id, workspace_id, execution.worktree_id,
                    execution.plan_sha256, execution.file_path, execution.replacement_sha256
                ):
                    raise HTTPException(409, "Existing QA belongs to another artifact generation")
                return as_response(existing)
            row = QAAuditRow(
                execution_id=execution.id, workspace_id=workspace_id, mission_id=mission_id,
                worktree_id=execution.worktree_id, plan_sha256=execution.plan_sha256,
                file_path=execution.file_path, applied_sha256=execution.replacement_sha256,
                state="queued",
            )
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent QA request; refresh status") from None
            return as_response(row)

    @app.post(base + "/retry", status_code=202)
    def retry_interrupted_qa(workspace_id: str, mission_id: str):
        with factory() as session:
            execution = valid_execution(session, workspace_id, mission_id)
            row = session.get(QAAuditRow, execution.id)
            if not row or row.state != "interrupted" or row.attempts >= 2:
                raise HTTPException(409, "No interrupted QA with remaining retry budget")
            row.state = "queued"
            row.claim_token = None
            row.lease_until = None
            row.error_code = None
            session.commit()
            return as_response(row)
