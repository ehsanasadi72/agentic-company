"""Local-only, exact-plan and exact-file execution contract.

No LLM can self-approve, and API processes never mount the workspace filesystem.
This slice supports a bounded, explicitly confirmed single-file edit. It does
NOT perform independent functional QA, execute untrusted tests or release.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.assistant_repair_scope import confirmed_repair_project, repair_owner
from agentic_company.db import (
    GitWorktreeRow, MissionApprovalRow, MissionExecutionRow, MissionPatchDraftRow,
    MissionPlanModelRunRow, MissionRow, RepositoryCheckoutRow, WorkspaceRow,
)


def digest(data: str) -> str:
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


ALLOWED_EXTENSIONS = {".py", ".php", ".ts", ".tsx", ".js", ".jsx", ".json",
                      ".md", ".txt", ".css", ".html", ".yaml", ".yml"}
DISALLOWED_PARTS = {".git", ".github", ".env", ".venv", "node_modules",
                    "vendor", "secrets", "credentials"}


def validate_target(path: str) -> str:
    if not path or len(path) > 300 or path.startswith("/") or "\\" in path or "\x00" in path:
        raise ValueError("Invalid relative path")
    parts = path.split("/")
    if any(not part or part in {".", ".."} or part.lower() in DISALLOWED_PARTS
           or part.startswith(".env") or any(ord(c) < 32 for c in part) for part in parts):
        raise ValueError("Unsafe file path")
    if PurePosixPath(path).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file extension")
    return path


class ApprovedPlan(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    mission_id: str
    workspace_id: str
    plan_sha256: str
    approved_at: datetime

    @field_validator("approved_at")
    @classmethod
    def preserve_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


class ApprovePlanRequest(BaseModel):
    expected_plan_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    expected_project_id: UUID | None = None


class ExecutionCreate(BaseModel):
    worktree_id: str
    file_path: str = Field(min_length=1, max_length=300)
    expected_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    replacement: str = Field(max_length=20000)
    confirm: Literal[True]

    @field_validator("file_path")
    @classmethod
    def safe_path(cls, value: str) -> str:
        return validate_target(value)

    @field_validator("replacement")
    @classmethod
    def safe_text(cls, value: str) -> str:
        if "\x00" in value or len(value.encode("utf-8")) > 65536:
            raise ValueError("Invalid replacement contents")
        return value


class ExecutionRead(BaseModel):
    id: str
    mission_id: str
    workspace_id: str
    worktree_id: str
    file_path: str
    expected_sha256: str
    replacement_sha256: str
    state: str
    error_code: str | None
    attempts: int
    control_version: int
    evidence_sha256: str | None = None
    evidence: dict | None

    @classmethod
    def from_row(cls, row: MissionExecutionRow) -> "ExecutionRead":
        return cls(
            id=row.id, mission_id=row.mission_id, workspace_id=row.workspace_id,
            worktree_id=row.worktree_id, file_path=row.file_path,
            expected_sha256=row.expected_sha256,
            replacement_sha256=row.replacement_sha256, state=row.state,
            error_code=row.error_code, attempts=row.attempts, control_version=row.control_version,
            evidence_sha256=digest(row.evidence_json) if row.evidence_json else None,
            evidence=json.loads(row.evidence_json) if row.evidence_json else None,
        )


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["accepted", "changes_required"]
    note: str = Field(min_length=5, max_length=1000)
    execution_id: str | None = None
    expected_control_version: int | None = Field(default=None, ge=1)
    expected_evidence_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class ExecutionControl(BaseModel):
    model_config = ConfigDict(extra="forbid")
    execution_id: str
    replacement_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    expected_attempts: int = Field(ge=0)
    expected_control_version: int = Field(ge=1)

    def matches(self, row: MissionExecutionRow) -> bool:
        return (self.execution_id == row.id and self.replacement_sha256 == row.replacement_sha256
                and self.expected_attempts == row.attempts
                and self.expected_control_version == row.control_version)


def record_plan_approval(session, mission, expected_plan_sha256):
    workspace_id, mission_id = mission.workspace_id, mission.id
    if not mission.proposal_json or mission.state not in {
        "proposed", "approved", "review_ready", "reviewed"
    }:
        raise HTTPException(409, "A proposed plan is required")
    plan_sha = digest(mission.proposal_json)
    if not expected_plan_sha256 and session.scalar(select(
        MissionPlanModelRunRow.attempt).where(MissionPlanModelRunRow.workspace_id == workspace_id,
        MissionPlanModelRunRow.mission_id == mission_id).limit(1)) is not None:
        raise HTTPException(409, "Review and confirm the current plan version before approval")
    if expected_plan_sha256 and expected_plan_sha256 != plan_sha:
        raise HTTPException(409, "Plan changed; review the current version before approval")
    approval = session.get(MissionApprovalRow, mission_id)
    if approval:
        if approval.plan_sha256 != plan_sha:
            raise HTTPException(409, "Plan changed after approval")
        return approval
    if mission.state != "proposed":
        raise HTTPException(409, "Mission is no longer approvable")
    changed = session.execute(update(MissionRow).where(
        MissionRow.workspace_id == workspace_id, MissionRow.id == mission_id,
        MissionRow.state == "proposed", MissionRow.proposal_json == mission.proposal_json,
    ).values(state="approved"))
    if changed.rowcount != 1:
        raise HTTPException(409, "Plan changed; review the current version before approval")
    approval = MissionApprovalRow(mission_id=mission_id, workspace_id=workspace_id, plan_sha256=plan_sha)
    session.add(approval)
    session.flush()
    return approval


def register_delivery_routes(app: FastAPI, factory: sessionmaker):
    def scoped_mission(session, workspace_id, mission_id, *, lock=False):
        if session.get(WorkspaceRow, workspace_id) is None:
            raise HTTPException(404, "Workspace not found")
        mission = session.get(MissionRow, mission_id, with_for_update=lock)
        if mission is None or mission.workspace_id != workspace_id:
            raise HTTPException(404, "Mission not found")
        return mission

    @app.post("/api/workspaces/{workspace_id}/missions/{mission_id}/approve", response_model=ApprovedPlan)
    def approve_plan(workspace_id: str, mission_id: str, request: ApprovePlanRequest | None = None):
        with factory() as session:
            mission = scoped_mission(session, workspace_id, mission_id, lock=True)
            if repair_owner(session, workspace_id, mission_id):
                if not request or not request.expected_plan_sha256:
                    raise HTTPException(409, "Review and confirm the current repair plan and project before approval")
                confirmed_repair_project(session, workspace_id, mission_id, request.expected_project_id)
            try:
                approval = record_plan_approval(session, mission, request.expected_plan_sha256 if request else None)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent approval; refresh and retry") from None
            return ApprovedPlan.model_validate(approval)

    @app.get("/api/workspaces/{workspace_id}/missions/{mission_id}/execution", response_model=ExecutionRead | None)
    def execution_status(workspace_id: str, mission_id: str):
        with factory() as session:
            scoped_mission(session, workspace_id, mission_id)
            row = session.scalar(
                select(MissionExecutionRow).where(
                    MissionExecutionRow.mission_id == mission_id,
                    MissionExecutionRow.workspace_id == workspace_id,
                )
            )
            return ExecutionRead.from_row(row) if row else None

    @app.post("/api/workspaces/{workspace_id}/missions/{mission_id}/execution", response_model=ExecutionRead, status_code=202)
    def queue_execution(workspace_id: str, mission_id: str, request: ExecutionCreate):
        with factory() as session:
            mission = scoped_mission(session, workspace_id, mission_id)
            approval = session.get(MissionApprovalRow, mission_id)
            if approval is None or mission.proposal_json is None or approval.plan_sha256 != digest(mission.proposal_json):
                raise HTTPException(409, "Exact plan approval required")
            if mission.state not in {"approved", "review_ready"}:
                raise HTTPException(409, "Mission is not approved for execution")

            # A model proposal must be accepted by exact ID/hash, not silently
            # repackaged as arbitrary client-supplied replacement text.
            if session.scalar(select(MissionPatchDraftRow.id).where(
                MissionPatchDraftRow.mission_id == mission_id
            )):
                raise HTTPException(409, "Use exact patch-draft/accept to authorize model code")

            existing = session.scalar(
                select(MissionExecutionRow).where(MissionExecutionRow.mission_id == mission_id)
            )
            replacement_sha = digest(request.replacement)
            if existing:
                if (existing.worktree_id, existing.file_path, existing.expected_sha256,
                    existing.replacement_sha256) != (
                        request.worktree_id, request.file_path, request.expected_sha256,
                        replacement_sha,
                    ):
                    raise HTTPException(409, "Execution already exists with different content")
                return ExecutionRead.from_row(existing)

            worktree = session.get(GitWorktreeRow, request.worktree_id)
            if not worktree or worktree.workspace_id != workspace_id or worktree.state != "ready":
                raise HTTPException(409, "Ready worktree belonging to this workspace required")
            checkout = session.get(RepositoryCheckoutRow, worktree.checkout_id)
            if not checkout or checkout.workspace_id != workspace_id or checkout.state != "ready":
                raise HTTPException(409, "Linked checkout is not ready")
            row = MissionExecutionRow(
                mission_id=mission_id, workspace_id=workspace_id, worktree_id=worktree.id,
                plan_sha256=approval.plan_sha256, file_path=request.file_path,
                expected_sha256=request.expected_sha256, replacement=request.replacement,
                replacement_sha256=replacement_sha, state="queued",
            )
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Execution already queued") from None
            return ExecutionRead.from_row(row)

    @app.post("/api/workspaces/{workspace_id}/missions/{mission_id}/execution/cancel", response_model=ExecutionRead)
    def cancel_execution(workspace_id: str, mission_id: str, request: ExecutionControl):
        with factory.begin() as session:
            scoped_mission(session, workspace_id, mission_id)
            execution = session.scalar(select(MissionExecutionRow).where(
                MissionExecutionRow.mission_id == mission_id,
                MissionExecutionRow.workspace_id == workspace_id).with_for_update())
            if not execution:
                raise HTTPException(409, "Execution changed; refresh before cancelling")
            if (execution.state == "cancelled" and execution.control_version == request.expected_control_version + 1 and
                    execution.attempts == request.expected_attempts and execution.id == request.execution_id and
                    execution.replacement_sha256 == request.replacement_sha256):
                return ExecutionRead.from_row(execution)
            if not request.matches(execution):
                raise HTTPException(409, "Execution changed; refresh before cancelling")
            if execution.state == "cancelled":
                return ExecutionRead.from_row(execution)
            cancelled = session.execute(update(MissionExecutionRow).where(
                MissionExecutionRow.id == execution.id, MissionExecutionRow.state == "queued",
                MissionExecutionRow.attempts == request.expected_attempts,
                MissionExecutionRow.control_version == request.expected_control_version,
            ).values(state="cancelled", error_code="EXECUTION_CANCELLED_BEFORE_CLAIM",
                     control_version=MissionExecutionRow.control_version + 1))
            if cancelled.rowcount != 1:
                raise HTTPException(409, "The execution has left the queue")
            session.execute(update(MissionRow).where(
                MissionRow.id == mission_id, MissionRow.workspace_id == workspace_id,
                MissionRow.state == "execution_queued",
            ).values(state="approved"))
            session.refresh(execution)
            return ExecutionRead.from_row(execution)

    @app.post("/api/workspaces/{workspace_id}/missions/{mission_id}/execution/retry", response_model=ExecutionRead, status_code=202)
    def retry_execution(workspace_id: str, mission_id: str, request: ExecutionControl | None = None):
        """Explicit recovery only. Never silently replay a possibly applied file write."""
        with factory() as session:
            mission = scoped_mission(session, workspace_id, mission_id)
            execution = session.scalar(
                select(MissionExecutionRow).where(
                    MissionExecutionRow.mission_id == mission_id,
                    MissionExecutionRow.workspace_id == workspace_id,
                ).with_for_update()
            )
            if (not execution or execution.state not in {"failed", "interrupted", "cancelled"} or
                    (request is not None and not request.matches(execution)) or
                    (execution.state == "interrupted" and
                     execution.error_code != "EXECUTION_PREIMAGE_PRESENT") or
                    (execution.state == "cancelled" and (
                        execution.error_code != "EXECUTION_CANCELLED_BEFORE_CLAIM" or
                        request is None))):
                raise HTTPException(409, "Execution must be reconciled before retry")
            if execution.attempts >= 2:
                raise HTTPException(409, "Execution retry budget exhausted")
            approval = session.get(MissionApprovalRow, mission_id)
            if (not approval or not mission.proposal_json or
                    approval.plan_sha256 != digest(mission.proposal_json) or
                    execution.plan_sha256 != approval.plan_sha256):
                raise HTTPException(409, "Approved plan no longer matches")
            changed = session.execute(update(MissionExecutionRow).where(
                MissionExecutionRow.id == execution.id, MissionExecutionRow.state == execution.state,
                MissionExecutionRow.attempts == execution.attempts,
                MissionExecutionRow.error_code == execution.error_code,
                MissionExecutionRow.control_version == execution.control_version,
            ).values(state="queued", error_code=None, claim_token=None, lease_until=None,
                     control_version=MissionExecutionRow.control_version + 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "Execution changed; refresh before resuming")
            mission.state = "execution_queued"
            session.commit()
            return ExecutionRead.from_row(execution)

    @app.post("/api/workspaces/{workspace_id}/missions/{mission_id}/execution/review", response_model=ExecutionRead)
    def review_execution(workspace_id: str, mission_id: str, payload: ReviewCreate):
        with factory.begin() as session:
            mission = scoped_mission(session, workspace_id, mission_id, lock=True)
            execution = session.scalar(select(MissionExecutionRow).where(
                MissionExecutionRow.mission_id == mission_id,
                MissionExecutionRow.workspace_id == workspace_id,
            ).with_for_update().execution_options(populate_existing=True))
            if not execution or execution.state != "review_ready" or not execution.evidence_json:
                raise HTTPException(409, "Execution has no verified change evidence")
            prior = execution.evidence_json
            bindings = (payload.execution_id, payload.expected_control_version, payload.expected_evidence_sha256)
            # Retain the old Local review request, but secured review must identify
            # exactly the record and bytes observed by the human reviewer.
            if app.state.security.enabled or any(value is not None for value in bindings):
                if bindings != (execution.id, execution.control_version, digest(prior)):
                    raise HTTPException(409, "Execution evidence changed; refresh and review again")
            approval = session.get(MissionApprovalRow, mission_id)
            if (not approval or approval.workspace_id != workspace_id or
                    approval.plan_sha256 != execution.plan_sha256 or not mission.proposal_json or
                    digest(mission.proposal_json) != execution.plan_sha256):
                raise HTTPException(409, "Approved execution plan changed")
            evidence = json.loads(prior)
            if evidence.get("after_sha256") != execution.replacement_sha256:
                raise HTTPException(409, "Evidence no longer matches approved edit")
            note = payload.note.strip()
            if len(note) < 5 or "\x00" in note:
                raise HTTPException(422, "A meaningful review note is required")
            evidence["human_review"] = {"decision": payload.decision, "note": note,
                                        "at": datetime.now(timezone.utc).isoformat()}
            state = "reviewed" if payload.decision == "accepted" else "changes_required"
            changed = session.execute(update(MissionExecutionRow).where(
                MissionExecutionRow.id == execution.id, MissionExecutionRow.workspace_id == workspace_id,
                MissionExecutionRow.state == "review_ready",
                MissionExecutionRow.control_version == execution.control_version,
                MissionExecutionRow.evidence_json == prior,
            ).values(evidence_json=json.dumps(evidence, sort_keys=True), state=state,
                     control_version=MissionExecutionRow.control_version + 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "Execution evidence changed; refresh and review again")
            mission.state = state
            session.flush()
            session.refresh(execution)
            return ExecutionRead.from_row(execution)
