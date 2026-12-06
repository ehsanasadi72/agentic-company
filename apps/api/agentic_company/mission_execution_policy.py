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
MAX_PLANNED_TASKS = 8
PLANNED_DISPATCH_STATE = "planned"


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


class DispatchPlanRequest(DispatchWaveRequest):
    """Explicit consent to a finite set of current approved-plan Tasks."""

    tasks: list[WaveTask] = Field(min_length=1, max_length=MAX_PLANNED_TASKS)


class DispatchCancelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: Literal[True]
    expected_version: StrictInt = Field(ge=1)
    expected_contract_revision: StrictInt = Field(ge=1)
    expected_contract_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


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
        session.execute(update(TaskDispatchRow).where(TaskDispatchRow.state.in_(("queued", PLANNED_DISPATCH_STATE)))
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


def approved_advisory_plan_state(session, mission, task):
    """Check exact materialized graph and advisory proof; never infer readiness.

    Returns (waiting, blocker). Only genuinely unfinished, correctly scoped
    prerequisites are waitable. A missing edge, stale plan, changed proof,
    unsupported evidence kind or cancelled prerequisite requires new human
    reconciliation rather than an automatic attempt.
    """
    from agentic_company.db import MissionTaskRow
    from agentic_company.mission_graph import PlanDraft
    from agentic_company.mission_tasks import delegation_projects, prerequisite_ids, require_task_contract
    from agentic_company.task_evidence_policy import dependency_blockers

    try:
        plan = PlanDraft.model_validate_json(mission.proposal_json)
        spec = next((entry for entry in plan.tasks if entry.key == task.task_key), None)
        if (spec is None or spec.title.strip() != task.title or
                spec.deliverable != task.expected_result or
                spec.required_capabilities != json.loads(task.required_capabilities_json) or
                any(item.kind != "advisory" for item in spec.dependency_evidence)):
            return False, "APPROVED_ADVISORY_TASK_REQUIRED"
        ids = prerequisite_ids(session, task.id)
        if len(ids) != len(spec.depends_on) or len(ids) != len(set(ids)):
            return False, "APPROVED_DEPENDENCY_GRAPH_CHANGED"
        prerequisites = {}
        for depid in ids:
            row = session.get(MissionTaskRow, depid, populate_existing=True)
            if (not row or row.id == task.id or row.workspace_id != task.workspace_id or
                    row.mission_id != task.mission_id or row.plan_sha256 != task.plan_sha256 or
                    row.contract_revision != task.contract_revision or
                    row.contract_sha256 != task.contract_sha256 or delegation_projects(session, row) or
                    row.task_key in prerequisites):
                return False, "APPROVED_DEPENDENCY_SCOPE_CHANGED"
            require_task_contract(session, row, task.plan_sha256)
            if row.state == "cancelled":
                return False, "PREREQUISITE_CANCELLED"
            prerequisites[row.task_key] = row
        if set(prerequisites) != set(spec.depends_on):
            return False, "APPROVED_DEPENDENCY_GRAPH_CHANGED"
        blockers = dependency_blockers(session, task, ids)
        by_id = {row.id: row for row in prerequisites.values()}
        for blocker in blockers:
            row = by_id.get(blocker.get("prerequisite_id"))
            if (blocker.get("kind") != "advisory" or blocker.get("code") != "ADVISORY_REVIEW_REQUIRED" or
                    row is None or row.state not in {"pending", "active", "review_ready", "needs_changes"}):
                return False, "PREREQUISITE_EVIDENCE_CHANGED"
        return bool(blockers), None
    except (HTTPException, ValueError, TypeError, AttributeError, KeyError):
        return False, "APPROVED_ADVISORY_PLAN_INVALID"


def queue_ready_wave(factory, wid: str, mid: str, payload: DispatchWaveRequest, request: Request):
    return _queue_dispatch_intents(factory, wid, mid, payload, request, deferred=False)


def queue_dispatch_plan(factory, wid: str, mid: str, payload: DispatchPlanRequest, request: Request):
    return _queue_dispatch_intents(factory, wid, mid, payload, request, deferred=True)


def _queue_dispatch_intents(factory, wid, mid, payload, request, *, deferred):
    """Create all confirmed intents atomically, or create none.

    Each Task has one durable dispatch row. An exact repeated wave returns
    existing rows, including settled rows, without a new attempt. A mixture
    of old and new intents is not a replay and must be submitted separately.
    Deferred plans persist only the exact, explicitly selected Tasks. No\n    automatic admission of unselected Tasks or new authority is implied.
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

            pending_states = ("queued", PLANNED_DISPATCH_STATE) if deferred else ("queued",)
            queued = session.scalar(select(func.count()).select_from(TaskDispatchRow).where(
                TaskDispatchRow.workspace_id == wid, TaskDispatchRow.mission_id == mid,
                TaskDispatchRow.state.in_(pending_states),
            ))
            active = session.scalar(active_dispatches(wid, mid))
            limit = MAX_PLANNED_TASKS if deferred else MAX_ACTIVE_DISPATCHES
            if queued + active + len(entries) > limit:
                raise HTTPException(409, "Mission dispatch capacity unavailable")

            rows = []
            for item, task, owner, specialist, _ in entries:
                if (task.state != "pending" or task.version != item.expected_version or
                        task.attempts >= MAX_ATTEMPTS or latest_consultation(session, task.id)):
                    raise HTTPException(409, "Task is not ready for bounded dispatch")
                if deferred:
                    _, blocker = approved_advisory_plan_state(session, mission, task)
                    if blocker:
                        raise HTTPException(409, blocker)
                elif pending_dependencies(session, task):
                    raise HTTPException(409, "Task is not ready for bounded dispatch")
                _, _, blocker = resolve_dispatch_agents(session, wid, task, owner, specialist)
                if blocker:
                    raise HTTPException(409, blocker)
                rows.append(TaskDispatchRow(
                    task_id=task.id, workspace_id=wid, mission_id=mid,
                    expected_version=task.version, contract_revision=contract.revision,
                    contract_sha256=contract.contract_sha256,
                    owner_capabilities_json=json.dumps(owner),
                    specialist_capabilities_json=json.dumps(specialist),
                    state=PLANNED_DISPATCH_STATE if deferred else "queued",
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


def cancel_planned_dispatch(factory, wid, mid, tid, payload: DispatchCancelRequest, request: Request):
    """Withdraw an unclaimed planned intent, never cancel an active provider Run."""
    from agentic_company.mission_documents import _require_write_authority
    from agentic_company.mission_tasks import dispatch_view, lock_task_graph, task_or_404
    from agentic_company.security import request_principal

    actor = request_principal(request)
    if request.app.state.security.enabled or actor != "local-operator":
        raise HTTPException(409, "Planned dispatch cancellation requires the Local operator profile")
    try:
        with factory.begin() as session:
            _require_write_authority(session, request, wid, actor, "edit")
            lock_task_graph(session, mid)
            task_or_404(session, wid, mid, tid)
            row = session.scalar(select(TaskDispatchRow).where(
                TaskDispatchRow.workspace_id == wid, TaskDispatchRow.mission_id == mid,
                TaskDispatchRow.task_id == tid,
            ).with_for_update(skip_locked=True).execution_options(populate_existing=True))
            if row is None or (row.expected_version, row.contract_revision, row.contract_sha256) != (
                    payload.expected_version, payload.expected_contract_revision,
                    payload.expected_contract_sha256):
                raise HTTPException(409, "Exact unclaimed planned dispatch required; refresh")
            if row.state == "cancelled" and row.error_code == "DISPATCH_CANCELLED_BEFORE_CLAIM":
                return dispatch_view(session, row)
            if row.state != PLANNED_DISPATCH_STATE or row.consultation_id is not None:
                raise HTTPException(409, "Dispatch has already been claimed or is not a planned intent")
            row.state = "cancelled"
            row.error_code = "DISPATCH_CANCELLED_BEFORE_CLAIM"
            session.flush()
            return dispatch_view(session, row)
    except OperationalError as error:
        if _sqlite_busy(error):
            raise HTTPException(409, "Dispatch cancellation is busy; repeat the same confirmation") from None
        raise
