"""Task-scoped development entry point over the existing isolated patch pipeline.

Opt-in sends only one bounded approved-worktree file to the configured model.
A generated patch still requires human exact ID/hash approval before any edit.
"""
from __future__ import annotations

import json
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    GitWorktreeRow, MissionExecutionRow, MissionPatchDraftRow, MissionRow,
    QAAuditRow, RepositoryCheckoutRow, TaskDeliveryRow,
)
from agentic_company.task_qa_flow import job_summary
from agentic_company.task_qa_bridge import _job_evidence, current_task_qa_proof
from agentic_company.task_work_status import current_qa
from agentic_company.mission_patch_api import PatchRequest
from agentic_company.mission_tasks import (
    agent_or_409, approved_mission, lock_task_graph, task_or_404,
)


class DevelopTask(PatchRequest):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    confirm: Literal[True]


def delivery_view(session, record: TaskDeliveryRow, *, actor=None):
    patch = session.get(MissionPatchDraftRow, record.patch_id)
    execution = session.get(MissionExecutionRow, record.execution_id) if record.execution_id else None
    qa = session.get(QAAuditRow, record.execution_id) if record.execution_id else None
    current = next(current_qa(session, record.workspace_id, task_ids=[record.task_id]), None) if execution else None
    functional = current[0] if current else None
    task = task_or_404(session, record.workspace_id, record.mission_id, record.task_id)
    proof, blocker = current_task_qa_proof(session, task) if record.state == "functional_qa_required" else (None, None)
    if proof:
        qa_projection = _job_evidence(session, proof["job"], actor)
        qa_projection["evidence_current"] = True
    elif functional and not functional.receipt_run_id:
        qa_projection = job_summary(functional)
        qa_projection["functional_tests"] = "not_run"
        qa_projection["evidence_current"] = False
    else:
        # Historical/stale or unavailable proof cannot be presented as current PASS.
        qa_projection = None
    return {
        "task_id": record.task_id, "mission_id": record.mission_id,
        "patch_id": record.patch_id, "patch_state": patch.state if patch else "missing",
        "execution_id": record.execution_id,
        "execution_state": execution.state if execution else None,
        "static_qa_state": qa.state if qa else None,
        "state": record.state, "error_code": record.error_code,
        "qa_evidence_sha256": record.qa_evidence_sha256,
        "functional_tests": proof["receipt"].functional_tests if proof else "not_run",
        "functional_qa": qa_projection,
        "functional_qa_blocker": blocker,
        "reviewed_functional_evidence": bool(proof and proof["review"] and proof["review"].verdict == "accepted"),
        "artifact": {"worktree_id": record.worktree_id, "file_path": record.file_path,
                     "plan_sha256": record.plan_sha256,
                     "source_sha256": execution.replacement_sha256 if execution else None},
        "release_ready": False,
        "note": "Static checks and byte hashes are not functional QA or Task completion.",
    }


def register_task_delivery_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{wid}/missions/{mid}/tasks/{tid}/develop"

    @app.get(base)
    def read_task_development(wid: str, mid: str, tid: str, request: Request):
        with factory() as session:
            task_or_404(session, wid, mid, tid)
            row = session.get(TaskDeliveryRow, tid)
            return delivery_view(session, row, actor=getattr(request.state, "principal", None)) if row else None

    @app.post(base, status_code=202)
    def request_task_development(wid: str, mid: str, tid: str, payload: DevelopTask, request: Request):
        return request_native_task_development(factory, wid, mid, tid, payload, request)


def request_native_task_development(factory, wid, mid, tid, payload: DevelopTask, request: Request, *, scope_guard=None):
    """Native Task delivery admission shared by the explicitly scoped ACP bridge."""
    with factory() as session:
        mission, plan_sha = approved_mission(session, wid, mid)
        lock_task_graph(session, mid)
        task = task_or_404(session, wid, mid, tid)
        if scope_guard is not None:
            scope_guard(session, mission, task, plan_sha)
        if (task.plan_sha256 != plan_sha or task.version != payload.expected_version or
                task.state != "active" or not task.owner_agent_id or
                mission.state != "approved"):
            raise HTTPException(409, "An active accountable Task with exact approved Plan is required")
        owner = agent_or_409(session, wid, task.owner_agent_id)
        existing = session.get(TaskDeliveryRow, tid)
        if existing:
            patch = session.get(MissionPatchDraftRow, existing.patch_id)
            if (patch and existing.plan_sha256 == plan_sha and
                    existing.worktree_id == payload.worktree_id and
                    existing.file_path == payload.file_path and
                    patch.instruction == payload.instruction.strip()):
                return delivery_view(session, existing, actor=getattr(request.state, "principal", None))
            raise HTTPException(409, "Task already has a different Development request")
        if session.scalar(select(MissionPatchDraftRow.id).where(
            MissionPatchDraftRow.mission_id == mid,
        )) or session.scalar(select(MissionExecutionRow.id).where(
            MissionExecutionRow.mission_id == mid,
        )):
            raise HTTPException(409, "Mission already has code work; one file per Mission in this slice")
        worktree = session.get(GitWorktreeRow, payload.worktree_id)
        checkout = session.get(RepositoryCheckoutRow, worktree.checkout_id) if worktree else None
        if (not worktree or worktree.workspace_id != wid or worktree.state != "ready" or
                not checkout or checkout.workspace_id != wid or checkout.state != "ready"):
            raise HTTPException(409, "Ready Task worktree and checkout required")
        patch = MissionPatchDraftRow(
            mission_id=mid, workspace_id=wid, plan_sha256=plan_sha,
            worktree_id=worktree.id, file_path=payload.file_path,
            instruction=payload.instruction.strip(), state="queued", phase="snapshot",
            requested_by_principal_id=getattr(getattr(request.state, "principal", None), "id", None),
        )
        session.add(patch)
        session.flush()
        delivery = TaskDeliveryRow(
            task_id=tid, workspace_id=wid, mission_id=mid,
            plan_sha256=plan_sha, worktree_id=worktree.id,
            file_path=payload.file_path, patch_id=patch.id,
            owner_agent_id=owner.id, owner_profile_version=owner.version,
            state="proposal_queued",
        )
        session.add(delivery)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            raise HTTPException(409, "Concurrent code proposal or Task delivery") from None
        return delivery_view(session, delivery, actor=getattr(request.state, "principal", None))
