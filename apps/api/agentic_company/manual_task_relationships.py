"""Plan standalone work with scoped Goal links and prerequisites."""

from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import and_, delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.db import GoalRow, ManualTaskDependencyRow, ManualTaskGoalRow, MissionTaskRow, WorkspaceRow
from agentic_company.mission_tasks import MAX_DEPS, lock_task_graph, move

MANUAL_COMPLETE = "human_reported_done"


class RelationshipUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    goal_id: UUID | None
    prerequisite_ids: list[UUID] = Field(max_length=MAX_DEPS)

    @field_validator("prerequisite_ids")
    @classmethod
    def distinct_prerequisites(cls, ids):
        if len(set(ids)) != len(ids):
            raise ValueError("Each prerequisite can be selected once")
        return ids


def standalone_task(session: Session, workspace_id: str, task_id: str) -> MissionTaskRow:
    row = session.get(MissionTaskRow, task_id)
    if row is None or row.workspace_id != workspace_id or row.mission_id is not None:
        raise HTTPException(404, "Task not found")
    return row


def lock_manual_relationships(session: Session, workspace_id: str) -> None:
    """Serialize graph writes with owner progress checks in a Workspace."""
    if session.get_bind().dialect.name == "sqlite":
        # Take SQLite's writer lock before reading either the graph or a Task.
        session.execute(update(WorkspaceRow).where(WorkspaceRow.id == workspace_id)
                        .values(version=WorkspaceRow.version))
    else:
        lock_task_graph(session, f"standalone:{workspace_id}")


def _edges(workspace_id: str, task_id: str):
    return (ManualTaskDependencyRow.workspace_id == workspace_id, ManualTaskDependencyRow.task_id == task_id)


def _prerequisites(session: Session, task: MissionTaskRow):
    return session.execute(select(ManualTaskDependencyRow.prerequisite_id, MissionTaskRow.title, MissionTaskRow.state)
        .select_from(ManualTaskDependencyRow)
        .outerjoin(MissionTaskRow, and_(MissionTaskRow.id == ManualTaskDependencyRow.prerequisite_id,
                                      MissionTaskRow.workspace_id == ManualTaskDependencyRow.workspace_id,
                                      MissionTaskRow.mission_id.is_(None)))
        .where(*_edges(task.workspace_id, task.id)).order_by(ManualTaskDependencyRow.prerequisite_id)).all()


def require_manual_prerequisites(session: Session, task: MissionTaskRow) -> None:
    if any(row.state != MANUAL_COMPLETE for row in _prerequisites(session, task)):
        raise HTTPException(409, "A prerequisite still needs a completion report from its owner")


def count_unfinished_prerequisites(session: Session, workspace_id: str, task_ids: list[str]) -> dict[str, int]:
    if not task_ids:
        return {}
    graph = ManualTaskDependencyRow
    rows = session.execute(select(graph.task_id, func.count())
        .select_from(graph)
        .outerjoin(MissionTaskRow, and_(MissionTaskRow.id == graph.prerequisite_id,
                                      MissionTaskRow.workspace_id == graph.workspace_id,
                                      MissionTaskRow.mission_id.is_(None)))
        .where(graph.workspace_id == workspace_id, graph.task_id.in_(task_ids),
               MissionTaskRow.state.is_distinct_from(MANUAL_COMPLETE)).group_by(graph.task_id))
    return {task_id: count for task_id, count in rows}


def _view(session: Session, task: MissionTaskRow) -> dict:
    goal = session.execute(select(GoalRow.id, GoalRow.title, GoalRow.status)
        .join(ManualTaskGoalRow, and_(GoalRow.id == ManualTaskGoalRow.goal_id,
                                    GoalRow.workspace_id == ManualTaskGoalRow.workspace_id))
        .where(ManualTaskGoalRow.workspace_id == task.workspace_id, ManualTaskGoalRow.task_id == task.id)).first()
    return {
        "task_version": task.version,
        "prerequisite_limit": MAX_DEPS,
        "goal": {"id": goal.id, "title": goal.title, "status": goal.status} if goal else None,
        "prerequisites": [{"id": row.prerequisite_id, "title": row.title, "reported_done": row.state == MANUAL_COMPLETE}
                          for row in _prerequisites(session, task)],
    }


def _check_edges(session: Session, workspace_id: str, task_id: str, ids: set[str]) -> None:
    if not ids:
        return
    current = set(session.scalars(select(MissionTaskRow.id).where(
        MissionTaskRow.workspace_id == workspace_id, MissionTaskRow.mission_id.is_(None), MissionTaskRow.id.in_(ids))))
    if current != ids:
        raise HTTPException(404, "A standalone prerequisite was not found in this workspace")
    if task_id in ids:
        raise HTTPException(409, "Task prerequisite cycle")
    graph = ManualTaskDependencyRow
    reachable = select(graph.prerequisite_id.label("task_id")).where(
        graph.workspace_id == workspace_id, graph.task_id.in_(ids)).cte(name="manual_prerequisites", recursive=True)
    reachable = reachable.union(select(graph.prerequisite_id).join(reachable, graph.task_id == reachable.c.task_id)
                                .where(graph.workspace_id == workspace_id))
    if session.scalar(select(reachable.c.task_id).where(reachable.c.task_id == task_id).limit(1)):
        raise HTTPException(409, "Task prerequisite cycle")


def register_manual_task_relationship_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{workspace_id}/manual-tasks/{task_id}/relationships"

    @app.get(base)
    def read_relationships(workspace_id: str, task_id: UUID):
        with factory() as session:
            task = standalone_task(session, workspace_id, str(task_id))
            result = _view(session, task)
            version = session.scalar(select(MissionTaskRow.version).where(
                MissionTaskRow.workspace_id == workspace_id, MissionTaskRow.id == task.id))
            if version != result["task_version"]:
                raise HTTPException(409, "Task relationships changed; refresh")
            return result

    @app.put(base)
    def update_relationships(workspace_id: str, task_id: UUID, payload: RelationshipUpdate):
        tid = str(task_id)
        goal_id = str(payload.goal_id) if payload.goal_id else None
        requested = {str(item) for item in payload.prerequisite_ids}
        try:
            with factory.begin() as session:
                lock_manual_relationships(session, workspace_id)
                task = standalone_task(session, workspace_id, tid)
                if task.version != payload.expected_version:
                    raise HTTPException(409, "Task version changed; reload before retry")
                link = session.get(ManualTaskGoalRow, (workspace_id, tid))
                goal_changed = (link.goal_id if link else None) != goal_id
                current = {row.prerequisite_id for row in _prerequisites(session, task)}
                edges_changed = current != requested
                if not goal_changed and not edges_changed:
                    return _view(session, task)
                if goal_changed and goal_id:
                    goal = session.scalar(select(GoalRow).where(
                        GoalRow.id == goal_id, GoalRow.workspace_id == workspace_id).with_for_update(read=True))
                    if goal is None:
                        raise HTTPException(404, "Goal not found")
                    if goal.status != "active":
                        raise HTTPException(409, "Select an active Goal")
                if edges_changed:
                    if task.state != "pending":
                        raise HTTPException(409, "Return the Task to pending before changing its prerequisites")
                    _check_edges(session, workspace_id, tid, requested)
                move(session, task, payload.expected_version, "manual_relationships_updated")
                if goal_changed:
                    if goal_id and link:
                        link.goal_id = goal_id
                    elif goal_id:
                        session.add(ManualTaskGoalRow(workspace_id=workspace_id, task_id=tid, goal_id=goal_id))
                    elif link:
                        session.delete(link)
                removed = current - requested
                if removed:
                    session.execute(delete(ManualTaskDependencyRow).where(
                        *_edges(workspace_id, tid), ManualTaskDependencyRow.prerequisite_id.in_(removed)))
                session.add_all(ManualTaskDependencyRow(workspace_id=workspace_id, task_id=tid, prerequisite_id=item)
                                for item in sorted(requested - current))
                session.flush()
                return _view(session, task)
        except IntegrityError:
            raise HTTPException(409, "Task relationships changed; reload before retry") from None
