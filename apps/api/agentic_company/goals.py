"""Workspace goals with exact targets and an unverified observation ledger."""
import base64
import hashlib
import json
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import GoalObservationRow, GoalRow, WorkspaceRow


def _text(value: str) -> str:
    if "\x00" in value:
        raise ValueError("Goal text cannot contain NUL")
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ValueError("Goal text must be valid UTF-8") from None
    return value


def _decimal(value):
    if isinstance(value, (bool, float)) or not isinstance(value, (str, int, Decimal)):
        raise ValueError("Use an exact decimal string or integer")
    return value


def _number(value: Decimal) -> str:
    return format(value.normalize(), "f")


def _digest(parts: list[str]) -> str:
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


class GoalCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    title: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    metric_name: str = Field(min_length=2, max_length=120)
    metric_unit: str = Field(min_length=1, max_length=40)
    baseline_value: Decimal = Field(max_digits=18, decimal_places=4)
    target_value: Decimal = Field(max_digits=18, decimal_places=4)
    direction: Literal["increase", "decrease"]
    horizon_on: date

    _valid_text = field_validator("title", "description", "metric_name", "metric_unit")(_text)
    _exact_baseline = field_validator("baseline_value", mode="before")(_decimal)
    _exact_target = field_validator("target_value", mode="before")(_decimal)

    @model_validator(mode="after")
    def target_moves_in_direction(self):
        if (self.direction == "increase" and self.target_value <= self.baseline_value) or (
                self.direction == "decrease" and self.target_value >= self.baseline_value):
            raise ValueError("Target must move from baseline in the selected direction")
        return self


class GoalStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    status: Literal["active", "archived"]


class GoalObservationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    measured_value: Decimal = Field(max_digits=18, decimal_places=4)
    evidence_note: str = Field(min_length=10, max_length=1000)

    _valid_text = field_validator("evidence_note")(_text)
    _exact_value = field_validator("measured_value", mode="before")(_decimal)


def observation_digest(payload: GoalObservationCreate, caller: str, *, check_in_id: str | None = None) -> str:
    fields = [_number(payload.measured_value), payload.evidence_note, caller]
    if check_in_id:
        fields += ["scheduled_check_in", check_in_id]
    return _digest(fields)


def new_goal_observation(workspace_id, goal_id, payload, caller, digest) -> GoalObservationRow:
    return GoalObservationRow(workspace_id=workspace_id, goal_id=goal_id,
        request_key=str(payload.request_id), request_digest=digest,
        measured_value=payload.measured_value, evidence_note=payload.evidence_note, recorded_by=caller)


class GoalRead(BaseModel):
    id: UUID
    workspace_id: UUID
    title: str
    description: str
    metric_name: str
    metric_unit: str
    baseline_value: str
    target_value: str
    direction: Literal["increase", "decrease"]
    horizon_on: date
    status: Literal["active", "archived"]
    version: int
    owner_is_current_user: bool
    created_at: datetime
    updated_at: datetime


class GoalPage(BaseModel):
    items: list[GoalRead]
    next_cursor: UUID | None


class GoalObservationRead(BaseModel):
    id: UUID
    goal_id: UUID
    measured_value: str
    evidence_note: str
    recorded_by_current_user: bool
    verification: Literal["unverified"]
    created_at: datetime


class GoalObservationPage(BaseModel):
    items: list[GoalObservationRead]
    next_cursor: str | None


def _observation_cursor(row: GoalObservationRow) -> str:
    data = json.dumps([row.created_at.isoformat(), row.id], separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _parse_observation_cursor(value: str) -> tuple[datetime, str]:
    try:
        if len(value) > 160 or not value or any(char not in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_" for char in value):
            raise ValueError()
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        parts = json.loads(raw)
        if not isinstance(parts, list) or len(parts) != 2 or not all(isinstance(part, str) for part in parts):
            raise ValueError()
        stamp = datetime.fromisoformat(parts[0])
        return stamp, str(UUID(parts[1]))
    except (UnicodeError, ValueError, TypeError, json.JSONDecodeError):
        raise HTTPException(422, "Invalid observation cursor") from None


def _goal(session, workspace_id: str, goal_id: str, *, lock=False) -> GoalRow:
    scope = (GoalRow.workspace_id == workspace_id, GoalRow.id == goal_id)
    if lock and session.get_bind().dialect.name == "sqlite":
        session.execute(update(GoalRow).where(*scope).values(version=GoalRow.version))
    query = select(GoalRow).where(*scope)
    row = session.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise HTTPException(404, "Goal not found")
    return row


def _goal_view(row: GoalRow, caller: str) -> dict:
    return {"id": row.id, "workspace_id": row.workspace_id, "title": row.title,
            "description": row.description, "metric_name": row.metric_name,
            "metric_unit": row.metric_unit, "baseline_value": _number(row.baseline_value),
            "target_value": _number(row.target_value), "direction": row.direction,
            "horizon_on": row.horizon_on.isoformat(), "status": row.status,
            "version": row.version, "owner_is_current_user": row.owner_principal_id == caller,
            "created_at": row.created_at, "updated_at": row.updated_at}


def _observation_view(row: GoalObservationRow, caller: str) -> dict:
    return {"id": row.id, "goal_id": row.goal_id, "measured_value": _number(row.measured_value),
            "evidence_note": row.evidence_note, "recorded_by_current_user": row.recorded_by == caller,
            "verification": "unverified", "created_at": row.created_at}


def register_goal_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{workspace_id}/goals"

    def workspace(session, workspace_id: str) -> None:
        if session.get(WorkspaceRow, workspace_id) is None:
            raise HTTPException(404, "Workspace not found")

    @app.get(base, response_model=GoalPage)
    def list_goals(workspace_id: str, request: Request, include_archived: bool = False,
                   limit: int = Query(default=50, ge=1, le=100), after: UUID | None = None):
        with factory() as session:
            workspace(session, workspace_id)
            query = select(GoalRow).where(GoalRow.workspace_id == workspace_id)
            if not include_archived:
                query = query.where(GoalRow.status == "active")
            if after:
                query = query.where(GoalRow.id > str(after))
            rows = session.scalars(query.order_by(GoalRow.id).limit(limit + 1)).all()
            return {"items": [_goal_view(row, principal(request)) for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].id if len(rows) > limit else None}

    @app.post(base, response_model=GoalRead, status_code=201)
    def create_goal(workspace_id: str, payload: GoalCreate, request: Request):
        caller = principal(request)
        parts = [payload.title, payload.description, payload.metric_name, payload.metric_unit,
                 _number(payload.baseline_value), _number(payload.target_value), payload.direction,
                 payload.horizon_on.isoformat(), caller]
        digest = _digest(parts)
        with factory() as session:
            workspace(session, workspace_id)
            def existing():
                row = session.scalar(select(GoalRow).where(GoalRow.workspace_id == workspace_id,
                    GoalRow.request_key == str(payload.request_id)))
                if row and row.request_digest != digest:
                    raise HTTPException(409, "Goal request ID was used with different content")
                return row
            row = existing()
            if row:
                return _goal_view(row, caller)
            row = GoalRow(workspace_id=workspace_id, request_key=str(payload.request_id),
                          request_digest=digest, owner_principal_id=caller, title=payload.title,
                          description=payload.description, metric_name=payload.metric_name,
                          metric_unit=payload.metric_unit, baseline_value=payload.baseline_value,
                          target_value=payload.target_value, direction=payload.direction,
                          horizon_on=payload.horizon_on)
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                row = existing()
                if row is None:
                    raise HTTPException(409, "Concurrent Goal creation; refresh saved state") from None
            session.refresh(row)
            return _goal_view(row, caller)

    @app.get(base + "/{goal_id}", response_model=GoalRead)
    def read_goal(workspace_id: str, goal_id: UUID, request: Request):
        with factory() as session:
            return _goal_view(_goal(session, workspace_id, str(goal_id)), principal(request))

    @app.put(base + "/{goal_id}/status", response_model=GoalRead)
    def update_status(workspace_id: str, goal_id: UUID, payload: GoalStatusUpdate, request: Request):
        caller = principal(request)
        with factory() as session:
            row = _goal(session, workspace_id, str(goal_id))
            if row.owner_principal_id != caller:
                raise HTTPException(403, "Only the Goal owner can change its status")
            result = session.execute(update(GoalRow).where(
                GoalRow.id == str(goal_id), GoalRow.workspace_id == workspace_id,
                GoalRow.version == payload.expected_version).values(
                    status=payload.status, version=GoalRow.version + 1,
                    updated_at=datetime.now(timezone.utc)))
            if result.rowcount != 1:
                session.rollback()
                raise HTTPException(409, "Goal changed; refresh before editing")
            session.commit()
            return _goal_view(_goal(session, workspace_id, str(goal_id)), caller)

    @app.get(base + "/{goal_id}/observations", response_model=GoalObservationPage)
    def list_observations(workspace_id: str, goal_id: UUID, request: Request,
                          limit: int = Query(default=50, ge=1, le=100), after: str | None = None):
        with factory() as session:
            _goal(session, workspace_id, str(goal_id))
            query = select(GoalObservationRow).where(GoalObservationRow.workspace_id == workspace_id,
                GoalObservationRow.goal_id == str(goal_id))
            if after is not None:
                stamp, observation_id = _parse_observation_cursor(after)
                query = query.where(or_(GoalObservationRow.created_at < stamp,
                    and_(GoalObservationRow.created_at == stamp, GoalObservationRow.id < observation_id)))
            rows = session.scalars(query.order_by(GoalObservationRow.created_at.desc(),
                GoalObservationRow.id.desc()).limit(limit + 1)).all()
            return {"items": [_observation_view(row, principal(request)) for row in rows[:limit]],
                    "next_cursor": _observation_cursor(rows[limit - 1]) if len(rows) > limit else None}

    @app.post(base + "/{goal_id}/observations", response_model=GoalObservationRead, status_code=201)
    def add_observation(workspace_id: str, goal_id: UUID, payload: GoalObservationCreate,
                        request: Request):
        caller = principal(request)
        digest = observation_digest(payload, caller)
        with factory() as session:
            goal = _goal(session, workspace_id, str(goal_id), lock=True)
            def existing():
                row = session.scalar(select(GoalObservationRow).where(
                    GoalObservationRow.workspace_id == workspace_id,
                    GoalObservationRow.goal_id == str(goal_id),
                    GoalObservationRow.request_key == str(payload.request_id)))
                if row and row.request_digest != digest:
                    raise HTTPException(409, "Observation request ID was used with different content")
                return row
            row = existing()
            if row:
                return _observation_view(row, caller)
            if goal.status != "active":
                raise HTTPException(409, "Archived Goal cannot receive observations")
            row = new_goal_observation(workspace_id, str(goal_id), payload, caller, digest)
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                row = existing()
                if row is None:
                    raise HTTPException(409, "Concurrent observation; refresh saved state") from None
            session.refresh(row)
            return _observation_view(row, caller)

    @app.get(base + "/{goal_id}/observations/{observation_id}", response_model=GoalObservationRead)
    def read_observation(workspace_id: str, goal_id: UUID, observation_id: UUID, request: Request):
        with factory() as session:
            row = session.scalar(select(GoalObservationRow).where(
                GoalObservationRow.workspace_id == workspace_id, GoalObservationRow.goal_id == str(goal_id),
                GoalObservationRow.id == str(observation_id)))
            if row is None:
                raise HTTPException(404, "Observation not found")
            return _observation_view(row, principal(request))
