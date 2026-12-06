"""Explicit, bounded ready-wave admission for the existing advisory dispatcher.

This is a Local operator path, not native model execution or an OIDC authority
transfer. The API does not enqueue typed or Project-scoped dependencies for an
actorless worker. It neither reserves provider spend nor accepts Task evidence.
"""
from __future__ import annotations

import json
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError, OperationalError

from agentic_company.db import TaskDispatchRow

MAX_ACTIVE_DISPATCHES = 2


class WaveTask(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: UUID
    expected_version: StrictInt = Field(ge=1)
    owner_capabilities: list[str] = Field(min_length=1, max_length=5)
    specialist_capabilities: list[str] = Field(min_length=1, max_length=5)


class DispatchWaveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: Literal[True]
    expected_plan_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_contract_revision: StrictInt = Field(ge=1)
    expected_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    tasks: list[WaveTask] = Field(min_length=1, max_length=MAX_ACTIVE_DISPATCHES)

    @model_validator(mode="after")
    def unique_tasks(self):
        if len({item.task_id for item in self.tasks}) != len(self.tasks):
            raise ValueError("A Task may occur only once in a dispatch wave")
        return self


def _sqlite_busy(error: OperationalError) -> bool:
    return (getattr(error.orig, "sqlite_errorcode", 0) & 255) in {5, 6}


def lock_local_dispatch_claim(session) -> bool:
    """SQLite ignores FOR UPDATE; serialize its claim before selecting a row.

    PostgreSQL continues using its existing row and Mission graph locks.
    An unavailable SQLite writer is retryable; never claim against a stale
    read snapshot. The caller owns the transaction.
    """
    if session.get_bind().dialect.name != "sqlite":
        return True
    try:
        session.execute(update(TaskDispatchRow).where(TaskDispatchRow.state == "queued")
                        .values(state=TaskDispatchRow.state)
                        .execution_options(synchronize_session=False))
        return True
    except OperationalError as error:
        if not _sqlite_busy(error):
            raise
        session.rollback()
        return False


def _checked_caps(task, item):
    from agentic_company.mission_tasks import clean_capabilities

    owner = clean_capabilities(item.owner_capabilities)
    specialist = clean_capabilities(item.specialist_capabilities)
    try:
        planned = json.loads(task.required_capabilities_json)
        if (not isinstance(planned, list) or
                any(not isinstance(value, str) for value in planned) or
                not set(planned).issubset(owner)):
            raise ValueError()
    except (ValueError, TypeError):
        raise HTTPException(409, "Dispatch must include approved plan capabilities") from None
    return owner, specialist


def _matches_existing(row, task, item, owner, specialist, contract):
    try:
        return (
            row.workspace_id == task.workspace_id and row.mission_id == task.mission_id and
            row.expected_version == item.expected_version and
            row.contract_revision == contract.revision and
            row.contract_sha256 == contract.contract_sha256 and
            json.loads(row.owner_capabilities_json) == owner and
            json.loads(row.specialist_capabilities_json) == specialist
        )
    except (ValueError, TypeError):
        return False


def queue_ready_wave(factory, wid: str, mid: str, payload: DispatchWaveRequest, request: Request):
    """Create all confirmed intents atomically, or create none.

    Each Task has one durable dispatch row. An exact repeated wave returns
    existing rows, including settled rows, without a new attempt. A mixture
    of old and new intents is not a replay and must be submitted separately.
    No automatic admission of successor Tasks is implied by this endpoint.
    """
    from agentic_company.mission_documents import _require_write_authority
    from agentic_company.mission_tasks import (
        MAX_ATTEMPTS, approved_contract, approved_mission, delegation_projects,
        dispatch_view, latest_consultation, lock_task_graph, pending_dependencies,
        require_task_contract, task_or_404,
    )
    from agentic_company.security import request_principal
    from agentic_company.task_dispatcher import active_dispatches, resolve_dispatch_agents

    actor = request_principal(request)
    # The current dispatch row does not retain an OIDC actor/lease. Do not
    # expand this pathway to authenticated execution before that claim fence.
    if request.app.state.security.enabled or actor != "local-operator":
        raise HTTPException(409, "Ready waves require the Local operator profile")
    try:
        with factory.begin() as session:
            _require_write_authority(session, request, wid, actor, "edit")
            lock_task_graph(session, mid)
            mission, plan_sha = approved_mission(session, wid, mid)
            if plan_sha != payload.expected_plan_sha256:
                raise HTTPException(409, "Approved Mission plan changed")
            contract = approved_contract(session, wid, mid, plan_sha)
            if (contract is None or contract.revision != payload.expected_contract_revision or
                    contract.contract_sha256 != payload.expected_contract_sha256):
                raise HTTPException(409, "Exact approved Mission contract required")

            # Stable Task ordering gives repeatable locks and response order.
            entries = []
            for item in sorted(payload.tasks, key=lambda value: str(value.task_id)):
                task = task_or_404(session, wid, mid, str(item.task_id))
                if (task.plan_sha256 != plan_sha or delegation_projects(session, task)):
                    raise HTTPException(409, "Task plan or Project dispatch authority changed")
                require_task_contract(session, task, plan_sha)
                owner, specialist = _checked_caps(task, item)
                prior = session.get(TaskDispatchRow, task.id, populate_existing=True)
                if prior is not None and not _matches_existing(prior, task, item, owner, specialist, contract):
                    raise HTTPException(409, "Task dispatch already exists with different scope")
                entries.append((item, task, owner, specialist, prior))

            if all(prior is not None for _, _, _, _, prior in entries):
                return {"mode": "advisory", "replayed": True,
                        "dispatches": [dispatch_view(session, entry[4]) for entry in entries]}
            if any(prior is not None for _, _, _, _, prior in entries):
                raise HTTPException(409, "Mixed existing and new dispatches require separate confirmation")
            if mission.state not in {"approved", "review_ready", "reviewed"}:
                raise HTTPException(409, "Mission is not accepting new advisory dispatch")

            queued = session.scalar(select(func.count()).select_from(TaskDispatchRow).where(
                TaskDispatchRow.workspace_id == wid, TaskDispatchRow.mission_id == mid,
                TaskDispatchRow.state == "queued",
            ))
            active = session.scalar(active_dispatches(wid, mid))
            if queued + active + len(entries) > MAX_ACTIVE_DISPATCHES:
                raise HTTPException(409, "Mission dispatch wave capacity unavailable")

            rows = []
            for item, task, owner, specialist, _ in entries:
                if (task.state != "pending" or task.version != item.expected_version or
                        task.attempts >= MAX_ATTEMPTS or pending_dependencies(session, task) or
                        latest_consultation(session, task.id)):
                    raise HTTPException(409, "Task is not ready for bounded dispatch")
                _, _, blocker = resolve_dispatch_agents(session, wid, task, owner, specialist)
                if blocker:
                    raise HTTPException(409, blocker)
                rows.append(TaskDispatchRow(
                    task_id=task.id, workspace_id=wid, mission_id=mid,
                    expected_version=task.version, contract_revision=contract.revision,
                    contract_sha256=contract.contract_sha256,
                    owner_capabilities_json=json.dumps(owner),
                    specialist_capabilities_json=json.dumps(specialist), state="queued",
                ))
            session.add_all(rows)
            session.flush()
            return {"mode": "advisory", "replayed": False,
                    "dispatches": [dispatch_view(session, row) for row in rows]}
    except IntegrityError:
        raise HTTPException(409, "Concurrent Task dispatch; refresh") from None
    except OperationalError as error:
        if _sqlite_busy(error):
            raise HTTPException(409, "Dispatch admission is busy; repeat the same confirmation") from None
        raise
