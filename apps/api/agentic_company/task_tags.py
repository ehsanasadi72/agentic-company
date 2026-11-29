"""Read and edit labels without changing a Task's execution or review version."""
from collections import defaultdict
from unicodedata import category, normalize
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.db import MissionTaskRow, TaskTagRow, WorkspaceRow


class TagInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str = Field(min_length=1, max_length=80)


def task_tag(value: str) -> tuple[str, str]:
    label = " ".join(normalize("NFKC", value).split())
    key = label.casefold()
    if (not 1 <= len(label) <= 40 or len(key) > 80 or
            not any(char.isalnum() for char in label) or
            any(not (char.isalnum() or category(char).startswith("M") or char in " -_\u200c\u200d")
                for char in label)):
        raise HTTPException(422, "Use up to 40 letters, numbers, spaces, hyphens or underscores")
    return key, label


def tags_by_task(session: Session, workspace_id: str, task_ids: list[str]) -> dict[str, list[str]]:
    grouped: dict[str, list[str]] = defaultdict(list)
    if task_ids:
        tags = session.scalars(select(TaskTagRow).where(TaskTagRow.workspace_id == workspace_id,
            TaskTagRow.task_id.in_(task_ids)).order_by(TaskTagRow.tag_key))
        for tag in tags:
            grouped[tag.task_id].append(tag.label)
    return grouped


def find_task(session: Session, workspace_id: str, task_id: str, *, lock: bool = False) -> None:
    statement = select(MissionTaskRow.id).where(MissionTaskRow.workspace_id == workspace_id,
                                                MissionTaskRow.id == task_id)
    if lock:
        if session.get_bind().dialect.name == "sqlite":
            # Acquire SQLite's write lock before reading the cap or the current tag.
            session.connection().exec_driver_sql("BEGIN IMMEDIATE")
        else:
            statement = statement.with_for_update()
    if session.scalar(statement) is None:
        raise HTTPException(404, "Task not found")


def register_task_tag_routes(app: FastAPI, factory: sessionmaker) -> None:
    index = "/api/workspaces/{workspace_id}/work-tags"
    route = "/api/workspaces/{workspace_id}/work-inbox/{task_id}/tags"

    @app.get(index)
    def list_tags(workspace_id: str):
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            return {"items": list(session.scalars(select(func.min(TaskTagRow.label)).where(
                TaskTagRow.workspace_id == workspace_id).group_by(TaskTagRow.tag_key)
                .order_by(TaskTagRow.tag_key).limit(100)))}

    @app.get(route)
    def get_tags(workspace_id: str, task_id: UUID):
        tid = str(task_id)
        with factory() as session:
            find_task(session, workspace_id, tid)
            return {"tags": tags_by_task(session, workspace_id, [tid]).get(tid, [])}

    @app.put(route)
    def add_tag(workspace_id: str, task_id: UUID, payload: TagInput):
        key, label = task_tag(payload.label)
        tid = str(task_id)
        with factory.begin() as session:
            find_task(session, workspace_id, tid, lock=True)
            if session.get(TaskTagRow, (workspace_id, tid, key)) is None:
                count = session.scalar(select(func.count()).select_from(TaskTagRow).where(
                    TaskTagRow.workspace_id == workspace_id, TaskTagRow.task_id == tid))
                if count >= 12:
                    raise HTTPException(409, "A Task may have up to 12 tags")
                existing_label = session.scalar(select(func.min(TaskTagRow.label)).where(
                    TaskTagRow.workspace_id == workspace_id, TaskTagRow.tag_key == key))
                session.add(TaskTagRow(workspace_id=workspace_id, task_id=tid,
                                       tag_key=key, label=existing_label or label))
                session.flush()
            return {"tags": tags_by_task(session, workspace_id, [tid]).get(tid, [])}

    @app.delete(route)
    def remove_tag(workspace_id: str, task_id: UUID, tag: str = Query(min_length=1, max_length=80)):
        key, _ = task_tag(tag)
        tid = str(task_id)
        with factory.begin() as session:
            find_task(session, workspace_id, tid, lock=True)
            row = session.get(TaskTagRow, (workspace_id, tid, key))
            if row is not None:
                session.delete(row)
                session.flush()
            return {"tags": tags_by_task(session, workspace_id, [tid]).get(tid, [])}
