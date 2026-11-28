"""Owner-managed Goal schedules and human reports for generated check-ins."""
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from agentic_company.conversations import principal
from agentic_company.db import GoalObservationRow, ManualTaskGoalRow, MissionTaskRow
from agentic_company.goal_schedule_models import GoalCheckInRow, GoalScheduleRow, utcnow
from agentic_company.goals import GoalObservationCreate, _goal, _observation_view, new_goal_observation, observation_digest
from agentic_company.security_models import WorkspaceMemberRow

BASE = "/api/workspaces/{workspace_id}/goals/{goal_id}/schedule"


class ScheduleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=0, le=2_147_483_646, strict=True)
    every_days: int = Field(ge=1, le=90, strict=True)
    starts_at: AwareDatetime
    enabled: bool = Field(strict=True)

    @field_validator("starts_at", mode="before")
    @classmethod
    def require_datetime_string(cls, value):
        if not isinstance(value, str) or "T" not in value:
            raise ValueError("Use an ISO 8601 date and time with a UTC offset")
        return value

    @field_validator("starts_at")
    @classmethod
    def normalize_start(cls, value):
        try:
            return value.astimezone(timezone.utc).replace(microsecond=0)
        except OverflowError:
            raise ValueError("Start time is outside the UTC range") from None


def as_utc(value: datetime) -> datetime:
    # SQLite returns naive timestamps for DateTime(timezone=True).
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def next_eligible(start, every_days, after, horizon_on):
    step = timedelta(days=every_days)
    periods = 0 if start >= after else -((start - after) // step)
    try:
        candidate = start + periods * step
    except OverflowError:
        return None
    return candidate if candidate.date() <= horizon_on else None


def schedule_view(row):
    if row is None:
        return None
    return {"version": row.version, "every_days": row.every_days, "starts_at": as_utc(row.starts_at),
            "enabled": row.enabled,
            "next_due_at": as_utc(row.next_due_at) if row.next_due_at is not None else None}


def check_in_view(row):
    return {"id": row.id, "task_id": row.task_id, "scheduled_for": as_utc(row.scheduled_for),
            "schedule_version": row.schedule_version, "observation_id": row.observation_id}


def register_goal_schedule_routes(app: FastAPI, factory) -> None:
    @app.get(BASE)
    def read_schedule(workspace_id: str, goal_id: UUID):
        with factory() as session:
            _goal(session, workspace_id, str(goal_id))
            return schedule_view(session.get(GoalScheduleRow, (workspace_id, str(goal_id))))

    @app.put(BASE)
    def configure(workspace_id: str, goal_id: UUID, body: ScheduleUpdate, request: Request):
        with factory.begin() as session:
            goal = _goal(session, workspace_id, str(goal_id), lock=True)
            if principal(request) != goal.owner_principal_id:
                raise HTTPException(403, "Only the Goal owner can configure this schedule")
            if body.enabled and request.app.state.security.enabled:
                role = session.scalar(select(WorkspaceMemberRow.role).where(
                    WorkspaceMemberRow.workspace_id == workspace_id,
                    WorkspaceMemberRow.principal_id == goal.owner_principal_id))
                if role not in {"editor", "admin"}:
                    raise HTTPException(403, "Scheduling requires explicit Workspace editing access")
            if goal.status != "active" or body.starts_at.date() > goal.horizon_on:
                raise HTTPException(409, "Schedule requires an active Goal and a start within its horizon")
            key = (workspace_id, goal.id)
            row = session.scalar(select(GoalScheduleRow).where(
                GoalScheduleRow.workspace_id == workspace_id, GoalScheduleRow.goal_id == goal.id
            ).with_for_update())
            current_version = row.version if row else 0
            if row and (row.every_days, as_utc(row.starts_at), row.enabled) == (
                    body.every_days, body.starts_at, body.enabled):
                if body.expected_version in {current_version, current_version - 1}:
                    return schedule_view(row)
            if current_version != body.expected_version:
                raise HTTPException(409, "Schedule changed. Refresh before saving.")
            next_due = next_eligible(body.starts_at, body.every_days, utcnow().replace(microsecond=0),
                                     goal.horizon_on) if body.enabled else None
            if body.enabled and next_due is None:
                raise HTTPException(409, "No schedule date remains in the Goal horizon")
            if row is None:
                row = GoalScheduleRow(workspace_id=key[0], goal_id=key[1])
                session.add(row)
            row.starts_at, row.every_days, row.enabled = body.starts_at, body.every_days, body.enabled
            row.next_due_at, row.version = next_due, current_version + 1
            session.flush()
            return schedule_view(row)

    @app.get(BASE + "/check-ins")
    def list_check_ins(workspace_id: str, goal_id: UUID, after: UUID | None = None,
                       limit: int = Query(default=20, ge=1, le=50)):
        with factory() as session:
            _goal(session, workspace_id, str(goal_id))
            scope = (GoalCheckInRow.workspace_id == workspace_id, GoalCheckInRow.goal_id == str(goal_id))
            query = select(GoalCheckInRow).where(*scope)
            if after:
                boundary = session.scalar(query.where(GoalCheckInRow.id == str(after)))
                if not boundary:
                    raise HTTPException(404, "Check-in cursor not found")
                query = query.where(GoalCheckInRow.scheduled_for < boundary.scheduled_for)
            rows = list(session.scalars(query.order_by(GoalCheckInRow.scheduled_for.desc()).limit(limit + 1)))
            return {"items": [check_in_view(row) for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].id if len(rows) > limit else None}

    @app.post(BASE + "/check-ins/{check_in_id}/report", status_code=201)
    def report(workspace_id: str, goal_id: UUID, check_in_id: UUID,
               body: GoalObservationCreate, request: Request):
        caller, gid = principal(request), str(goal_id)
        digest = observation_digest(body, caller, check_in_id=str(check_in_id))
        try:
            with factory.begin() as session:
                goal = _goal(session, workspace_id, gid, lock=True)
                check_in = session.scalar(select(GoalCheckInRow).where(
                    GoalCheckInRow.id == str(check_in_id), GoalCheckInRow.workspace_id == workspace_id,
                    GoalCheckInRow.goal_id == gid).with_for_update())
                if check_in is None:
                    raise HTTPException(404, "Goal check-in not found")
                task = session.get(MissionTaskRow, check_in.task_id)
                if (task is None or task.workspace_id != workspace_id or task.mission_id is not None or
                        task.owner_principal_id != caller or goal.owner_principal_id != caller):
                    raise HTTPException(403, "The assigned Goal owner can report this check-in")
                if check_in.observation_id:
                    prior = session.get(GoalObservationRow, check_in.observation_id)
                    if (prior and prior.workspace_id == workspace_id and prior.goal_id == gid and
                            prior.request_key == str(body.request_id) and prior.request_digest == digest):
                        return _observation_view(prior, caller)
                    raise HTTPException(409, "This check-in already has a report")
                link = session.get(ManualTaskGoalRow, (workspace_id, task.id))
                if goal.status != "active" or not link or link.goal_id != gid:
                    raise HTTPException(409, "Check-in Task is no longer linked to this active Goal")
                observation = new_goal_observation(workspace_id, gid, body, caller, digest)
                session.add(observation)
                session.flush()
                check_in.observation_id = observation.id
                return _observation_view(observation, caller)
        except IntegrityError:
            raise HTTPException(409, "Report request ID already used on this Goal") from None
