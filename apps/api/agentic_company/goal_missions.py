"""Link Goal work without changing Mission execution or measurement review."""
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import GoalMissionLinkRow, MissionApprovalRow, MissionRow, MissionTaskRow
from agentic_company.goals import _goal
from agentic_company.missions_api import MissionCreate, MissionRead


class GoalMissionCreate(MissionCreate):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID


class ReviewedTaskRef(BaseModel):
    id: str
    title: str
    review_level: str
    evidence_sha256: str


class GoalMissionSummary(BaseModel):
    id: str
    objective: str
    state: str
    latest_reviewed_task: ReviewedTaskRef | None


class GoalMissionPage(BaseModel):
    items: list[GoalMissionSummary]
    next_cursor: UUID | None


def _scoped_missions(workspace_id: str):
    return select(MissionRow, GoalMissionLinkRow).join(GoalMissionLinkRow,
        and_(GoalMissionLinkRow.workspace_id == MissionRow.workspace_id,
             GoalMissionLinkRow.mission_id == MissionRow.id)).where(MissionRow.workspace_id == workspace_id)


def _reviewed_tasks(session: Session, workspace_id: str, missions: list[str]) -> dict[str, ReviewedTaskRef]:
    if not missions:
        return {}
    task = MissionTaskRow
    approved = MissionApprovalRow
    recent = select(task.mission_id, task.id, task.title, task.review_level, task.evidence_sha256,
        func.row_number().over(partition_by=task.mission_id,
            order_by=(task.updated_at.desc(), task.id.desc())).label("position"),
    ).join(approved, and_(approved.workspace_id == task.workspace_id, approved.mission_id == task.mission_id,
                         approved.plan_sha256 == task.plan_sha256)).where(
        task.workspace_id == workspace_id, task.mission_id.in_(missions), task.state == "reviewed",
        task.review_level.is_not(None), task.evidence_kind.is_not(None),
        task.evidence_ref_id.is_not(None), task.evidence_sha256.is_not(None),
    ).subquery()
    return {row.mission_id: ReviewedTaskRef(id=row.id, title=row.title, review_level=row.review_level,
        evidence_sha256=row.evidence_sha256) for row in session.execute(select(recent).where(recent.c.position == 1))}


def register_goal_mission_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/goals/{goal_id}/missions"

    @app.get(base, response_model=GoalMissionPage)
    def list_work(workspace_id: str, goal_id: UUID, after: UUID | None = None,
                  limit: int = Query(default=20, ge=1, le=50)):
        gid = str(goal_id)
        link = GoalMissionLinkRow
        with factory() as session:
            _goal(session, workspace_id, gid)
            statement = _scoped_missions(workspace_id).where(link.goal_id == gid)
            if after:
                anchor = session.get(link, (workspace_id, str(after)))
                if not anchor or anchor.goal_id != gid:
                    raise HTTPException(422, "Invalid Goal Mission cursor")
                statement = statement.where(or_(link.created_at < anchor.created_at,
                    and_(link.created_at == anchor.created_at, link.mission_id < anchor.mission_id)))
            rows = session.execute(statement.order_by(link.created_at.desc(), link.mission_id.desc())
                                   .limit(limit + 1)).all()
            page = [mission for mission, _ in rows[:limit]]
            reviewed = _reviewed_tasks(session, workspace_id, [mission.id for mission in page])
            return GoalMissionPage(items=[GoalMissionSummary(id=mission.id, objective=mission.objective,
                state=mission.state, latest_reviewed_task=reviewed.get(mission.id)) for mission in page],
                next_cursor=page[-1].id if len(rows) > limit else None)

    @app.post(base, response_model=MissionRead, status_code=201)
    def create_work(workspace_id: str, goal_id: UUID, payload: GoalMissionCreate, request: Request):
        actor, gid, key = principal(request), str(goal_id), str(payload.request_id)
        with factory() as session:
            goal = _goal(session, workspace_id, gid, lock=True)

            def previous():
                saved = session.execute(_scoped_missions(workspace_id)
                                        .where(GoalMissionLinkRow.request_key == key)).one_or_none()
                if saved:
                    mission, link = saved
                    if link.goal_id != gid or link.linked_by_principal_id != actor or mission.objective != payload.objective:
                        raise HTTPException(409, "Mission request ID was used with different content")
                    return MissionRead.from_row(mission, gid)
                return None

            saved = previous()
            if saved:
                return saved
            if goal.status != "active":
                raise HTTPException(409, "An archived Goal cannot receive new Missions")
            mission = MissionRow(workspace_id=workspace_id, objective=payload.objective, state="draft")
            session.add(mission)
            session.flush()
            session.add(GoalMissionLinkRow(workspace_id=workspace_id, mission_id=mission.id, goal_id=gid,
                                            request_key=key, linked_by_principal_id=actor))
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                saved = previous()
                if saved:
                    return saved
                raise HTTPException(409, "Concurrent Goal Mission creation. Refresh saved work.") from None
            return MissionRead.from_row(mission, gid)

    @app.put(base + "/{mission_id}", response_model=MissionRead)
    def link_work(workspace_id: str, goal_id: UUID, mission_id: UUID, request: Request):
        gid, mid = str(goal_id), str(mission_id)
        with factory() as session:
            goal = _goal(session, workspace_id, gid, lock=True)
            mission = session.scalar(select(MissionRow).where(MissionRow.workspace_id == workspace_id,
                                                               MissionRow.id == mid))
            if not mission:
                raise HTTPException(404, "Mission not found")
            existing = session.get(GoalMissionLinkRow, (workspace_id, mid))
            if existing:
                if existing.goal_id != gid:
                    raise HTTPException(409, "This Mission is already linked to another Goal")
                return MissionRead.from_row(mission, gid)
            if goal.status != "active":
                raise HTTPException(409, "An archived Goal cannot receive new Missions")
            session.add(GoalMissionLinkRow(workspace_id=workspace_id, mission_id=mid, goal_id=gid,
                                           linked_by_principal_id=principal(request)))
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                existing = session.get(GoalMissionLinkRow, (workspace_id, mid))
                if not existing or existing.goal_id != gid:
                    raise HTTPException(409, "Mission link changed. Refresh the Goal.") from None
            return MissionRead.from_row(mission, gid)
