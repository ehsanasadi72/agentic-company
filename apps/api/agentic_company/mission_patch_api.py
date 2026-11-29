"""Opt-in, bounded patch proposal API. No repository filesystem in the API.

A proposal is NOT an edit, functional QA, approval, or delivery. The caller
must explicitly allow sending a bounded source snapshot to the model provider.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    GitWorktreeRow, MissionApprovalRow, MissionExecutionRow, MissionPatchDraftRow,
    MissionRow, RepositoryCheckoutRow, WorkspaceRow,
)
from agentic_company.mission_delivery import validate_target


def hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class PatchRequest(BaseModel):
    worktree_id: str
    file_path: str = Field(min_length=1, max_length=300)
    instruction: str = Field(min_length=10, max_length=1200)
    consent_send_source_to_model: Literal[True]

    @field_validator("file_path")
    @classmethod
    def safe_path(cls, value: str) -> str:
        return validate_target(value)

    @field_validator("instruction")
    @classmethod
    def normalize_instruction(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 10:
            raise ValueError("A clear change instruction (10+ characters) is required")
        return cleaned


class PatchAccept(BaseModel):
    proposal_id: str
    expected_proposal_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirm: Literal[True]


class PatchRead(BaseModel):
    id: str
    mission_id: str
    workspace_id: str
    worktree_id: str
    file_path: str
    instruction: str
    state: str
    phase: str
    error_code: str | None
    attempts: int
    preimage_sha256: str | None
    proposed_sha256: str | None
    replacement: str | None
    original: str | None
    rationale: str | None
    suggested_tests: list[str]

    @classmethod
    def from_row(cls, row: MissionPatchDraftRow) -> "PatchRead":
        return cls(
            id=row.id, mission_id=row.mission_id, workspace_id=row.workspace_id,
            worktree_id=row.worktree_id, file_path=row.file_path, instruction=row.instruction,
            state=row.state,
            phase=row.phase, error_code=row.error_code,
            attempts=row.snapshot_attempts + row.model_attempts,
            preimage_sha256=row.snapshot_sha256,
            proposed_sha256=row.replacement_sha256,
            replacement=row.replacement if row.state == "proposed" else None,
            original=row.snapshot_text if row.state == "proposed" else None,
            rationale=row.rationale if row.state == "proposed" else None,
            suggested_tests=json.loads(row.suggested_tests_json)
            if row.state == "proposed" and row.suggested_tests_json else [],
        )


def register_patch_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{wid}/missions/{mid}/patch-draft"

    def scoped(session, wid: str, mid: str) -> MissionRow:
        if session.get(WorkspaceRow, wid) is None:
            raise HTTPException(404, "Workspace not found")
        mission = session.get(MissionRow, mid)
        if not mission or mission.workspace_id != wid:
            raise HTTPException(404, "Mission not found")
        return mission

    @app.get(base, response_model=PatchRead | None)
    def get_patch(wid: str, mid: str):
        with factory() as session:
            scoped(session, wid, mid)
            row = session.scalar(select(MissionPatchDraftRow).where(
                MissionPatchDraftRow.mission_id == mid,
                MissionPatchDraftRow.workspace_id == wid,
            ))
            return PatchRead.from_row(row) if row else None

    @app.post(base, response_model=PatchRead, status_code=202)
    def request_patch(wid: str, mid: str, payload: PatchRequest, request: Request):
        with factory() as session:
            mission = scoped(session, wid, mid)
            approval = session.get(MissionApprovalRow, mid)
            if not mission.proposal_json or not approval or (
                approval.plan_sha256 != hash_text(mission.proposal_json)
            ) or mission.state != "approved":
                raise HTTPException(409, "Exact approved Mission plan is required")

            if session.scalar(select(MissionExecutionRow.id).where(
                MissionExecutionRow.mission_id == mid
            )):
                raise HTTPException(409, "Mission execution already requested")

            existing = session.scalar(select(MissionPatchDraftRow).where(
                MissionPatchDraftRow.mission_id == mid
            ))
            if existing:
                if existing.workspace_id != wid or existing.worktree_id != payload.worktree_id or (
                    existing.file_path != payload.file_path or
                    existing.instruction != payload.instruction.strip()
                ):
                    raise HTTPException(409, "Mission already has a different patch request")
                return PatchRead.from_row(existing)

            worktree = session.get(GitWorktreeRow, payload.worktree_id)
            if not worktree or worktree.workspace_id != wid or worktree.state != "ready":
                raise HTTPException(409, "Ready worktree in this workspace is required")
            checkout = session.get(RepositoryCheckoutRow, worktree.checkout_id)
            if not checkout or checkout.workspace_id != wid or checkout.state != "ready":
                raise HTTPException(409, "Source checkout is not ready")

            row = MissionPatchDraftRow(
                mission_id=mid, workspace_id=wid, worktree_id=worktree.id,
                file_path=payload.file_path, instruction=payload.instruction.strip(),
                plan_sha256=approval.plan_sha256,
                requested_by_principal_id=getattr(getattr(request.state, "principal", None), "id", None),
                state="queued", phase="snapshot",
            )
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent patch proposal request") from None
            return PatchRead.from_row(row)

    @app.post(base + "/accept", status_code=202)
    def accept_exact_patch(wid: str, mid: str, payload: PatchAccept, request: Request):
        """Queue only the exact model proposal selected by the human reviewer.

        A patch identifier and its immutable content hash must both match.
        Unlike the generic human-edit endpoint, the replacement is fetched
        from the canonical, approved proposal, not supplied by the client.
        """
        with factory() as session:
            mission = scoped(session, wid, mid)
            draft = session.scalar(select(MissionPatchDraftRow).where(
                MissionPatchDraftRow.mission_id == mid,
                MissionPatchDraftRow.workspace_id == wid,
            ).with_for_update())
            if not draft or draft.id != payload.proposal_id or draft.state not in {"proposed", "accepted"}:
                raise HTTPException(409, "Exact proposed patch is required")
            if (draft.replacement is None or not draft.replacement_sha256 or
                    not draft.snapshot_sha256 or
                    draft.replacement_sha256 != hash_text(draft.replacement) or
                    draft.replacement_sha256 != payload.expected_proposal_sha256):
                raise HTTPException(409, "Proposal identity or content hash changed")
            approval = session.get(MissionApprovalRow, mid)
            if (not approval or not mission.proposal_json or
                    approval.plan_sha256 != hash_text(mission.proposal_json) or
                    draft.plan_sha256 != approval.plan_sha256):
                raise HTTPException(409, "Approved plan no longer matches proposal")
            worktree = session.get(GitWorktreeRow, draft.worktree_id)
            checkout = session.get(RepositoryCheckoutRow, worktree.checkout_id) if worktree else None
            if (not worktree or worktree.workspace_id != wid or worktree.state != "ready" or
                    not checkout or checkout.workspace_id != wid or checkout.state != "ready"):
                raise HTTPException(409, "A ready worktree in this workspace is required")

            existing = session.scalar(select(MissionExecutionRow).where(
                MissionExecutionRow.mission_id == mid,
                MissionExecutionRow.workspace_id == wid,
            ))
            if existing:
                if (draft.state == "accepted" and
                        (existing.worktree_id, existing.file_path, existing.expected_sha256,
                         existing.replacement_sha256, existing.plan_sha256) ==
                        (draft.worktree_id, draft.file_path, draft.snapshot_sha256,
                         draft.replacement_sha256, draft.plan_sha256)):
                    return {"execution_id": existing.id, "state": existing.state,
                            "proposal_id": draft.id, "proposal_sha256": draft.replacement_sha256}
                raise HTTPException(409, "Mission already has a different execution")
            if mission.state != "approved" or draft.state != "proposed":
                raise HTTPException(409, "Mission no longer accepts patch changes")

            execution = MissionExecutionRow(
                mission_id=mid, workspace_id=wid, worktree_id=draft.worktree_id,
                plan_sha256=approval.plan_sha256, file_path=draft.file_path,
                expected_sha256=draft.snapshot_sha256,
                replacement=draft.replacement,
                replacement_sha256=draft.replacement_sha256,
                state="queued",
            )
            session.add(execution)
            draft.state = "accepted"
            draft.accepted_by_principal_id = getattr(getattr(request.state, "principal", None), "id", None)
            mission.state = "execution_queued"
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent approval; reload current proposal") from None
            return {"execution_id": execution.id, "state": execution.state,
                    "proposal_id": draft.id, "proposal_sha256": draft.replacement_sha256}

    @app.post(base + "/retry", response_model=PatchRead, status_code=202)
    def retry_patch(wid: str, mid: str):
        with factory() as session:
            mission = scoped(session, wid, mid)
            row = session.scalar(select(MissionPatchDraftRow).where(
                MissionPatchDraftRow.mission_id == mid,
                MissionPatchDraftRow.workspace_id == wid,
            ))
            if not row or row.state not in {"failed", "blocked", "interrupted"}:
                raise HTTPException(409, "No failed patch request to retry")
            approval = session.get(MissionApprovalRow, mid)
            if mission.state != "approved" or not mission.proposal_json or not approval or (
                approval.plan_sha256 != row.plan_sha256 or
                approval.plan_sha256 != hash_text(mission.proposal_json)
            ):
                raise HTTPException(409, "Approved Mission plan no longer matches")
            if row.phase == "snapshot":
                if row.snapshot_attempts >= 2:
                    raise HTTPException(409, "Snapshot attempt budget exhausted")
                row.state = "queued"
            else:
                if row.model_attempts >= 2 or row.snapshot_text is None:
                    raise HTTPException(409, "Model attempt budget exhausted or snapshot missing")
                row.state = "ready_for_model"
            row.claim_token = None
            row.lease_until = None
            row.error_code = None
            session.commit()
            return PatchRead.from_row(row)
