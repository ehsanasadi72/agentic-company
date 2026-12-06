"""Reviewed bounded advisory waves over the existing durable Task queue.

The policy authorizes only explicitly reviewed Task versions under the current
approved Mission plan and contract. It is not a model budget, a Project
execution grant, a native write capability, or an approval to use tools.
"""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

# Shared ceiling at admission and dispatch. A wave never increases the
# scheduler's active-run limit; an unknown outcome still holds its slot.
MAX_ACTIVE_DISPATCHES = 2
DISPATCH_MISSION_STATES = frozenset({"approved", "review_ready", "reviewed"})


class ReviewedWaveTask(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task_id: UUID
    expected_version: StrictInt = Field(ge=1)
    owner_capabilities: list[str] = Field(min_length=1, max_length=5)
    specialist_capabilities: list[str] = Field(min_length=1, max_length=5)


class ReviewedDispatchWave(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirm: Literal[True]
    expected_plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_contract_revision: StrictInt | None = Field(default=None, ge=1)
    expected_contract_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")
    tasks: list[ReviewedWaveTask] = Field(min_length=1, max_length=MAX_ACTIVE_DISPATCHES)

    @model_validator(mode="after")
    def check_scope(self):
        if (self.expected_contract_revision is None) != (self.expected_contract_sha256 is None):
            raise ValueError("Contract revision and digest must be supplied together")
        if len({item.task_id for item in self.tasks}) != len(self.tasks):
            raise ValueError("Each Task may occur only once in a reviewed wave")
        return self


def queue_reviewed_wave(session, wid: str, mid: str, payload: ReviewedDispatchWave,
                        *, actor: str, secured: bool) -> dict:
    """Atomically stage one bounded, human-reviewed advisory wave.

    No worker-side Project or actor authority is added. Until the restricted
    dispatcher has durable issuer pins and send-time reauthorization, this
    additional batch entry point is explicitly Local and non-Project only.
    All rows are in the caller's single transaction and use the existing
    per-Task unique dispatch identity; no separate runnable queue is created.
    """
    from agentic_company.db import WorkspaceRow
    from agentic_company.mission_tasks import (
        approved_contract, approved_mission, delegation_projects, dispatch_view,
        lock_task_graph, queue_task_dispatch, task_or_404,
    )

    if secured or actor != "local-operator":
        raise HTTPException(403, "Reviewed waves require Local operator scope until durable issuer admission is available")
    lock_task_graph(session, mid)
    workspace = session.get(WorkspaceRow, wid, populate_existing=True)
    if workspace is None or workspace.archived_at is not None:
        raise HTTPException(404, "Active Workspace required")
    mission, plan_sha = approved_mission(session, wid, mid)
    if plan_sha != payload.expected_plan_sha256:
        raise HTTPException(409, "Approved plan changed; review the wave again")
    contract = approved_contract(session, wid, mid, plan_sha)
    if ((contract.revision if contract else None) != payload.expected_contract_revision or
            (contract.contract_sha256 if contract else None) != payload.expected_contract_sha256):
        raise HTTPException(409, "Approved Mission contract changed; review the wave again")

    rows = []
    # Stable lock order. Preserve the requested order in the response.
    staged = {}
    for item in sorted(payload.tasks, key=lambda value: str(value.task_id)):
        task = task_or_404(session, wid, mid, str(item.task_id))
        if delegation_projects(session, task):
            raise HTTPException(409, "Project-scoped Tasks require the existing individually authorized consultation path")
        if task.owner_principal_id is not None:
            raise HTTPException(409, "A reviewed Agent wave cannot replace a human Task owner")
        row, created = queue_task_dispatch(session, mission, plan_sha, task,
            expected_version=item.expected_version,
            owner_capabilities=item.owner_capabilities,
            specialist_capabilities=item.specialist_capabilities)
        staged[task.id] = (row, created)
    session.flush()
    for item in payload.tasks:
        row, created = staged[str(item.task_id)]
        rows.append({**dispatch_view(session, row), "created": created})
    return {
        "workspace_id": wid, "mission_id": mid, "plan_sha256": plan_sha,
        "contract_revision": contract.revision if contract else None,
        "contract_sha256": contract.contract_sha256 if contract else None,
        "execution_profile": "local_advisory_only",
        "max_active_dispatches": MAX_ACTIVE_DISPATCHES,
        "dispatches": rows,
    }

def local_wave_candidate(session, task, *, actor: str | None, dependency_blocked: bool,
                         has_consultation: bool) -> bool:
    """Bounded UI hint only; the transaction rechecks every admission fact."""
    from agentic_company.db import TaskDispatchRow, WorkspaceRow
    from agentic_company.mission_tasks import (
        MAX_ATTEMPTS, approved_mission, delegation_projects, require_task_contract,
    )

    if (actor != "local-operator" or not task.mission_id or task.state != "pending" or
            task.owner_principal_id is not None or task.attempts >= MAX_ATTEMPTS or
            dependency_blocked or has_consultation):
        return False
    try:
        workspace = session.get(WorkspaceRow, task.workspace_id)
        if workspace is None or workspace.archived_at is not None:
            return False
        mission, plan_sha = approved_mission(session, task.workspace_id, task.mission_id)
        if mission.state not in DISPATCH_MISSION_STATES or task.plan_sha256 != plan_sha:
            return False
        require_task_contract(session, task, plan_sha)
        return (not delegation_projects(session, task) and
                session.get(TaskDispatchRow, task.id) is None)
    except HTTPException:
        return False
