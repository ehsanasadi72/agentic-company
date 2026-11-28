"""Optional Workspace projects with scoped, versioned metadata only."""
import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Annotated
from unicodedata import normalize
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.assistant_repair_scope import repair_owner
from agentic_company.db import (MissionApprovalRow, MissionRow, MissionTaskRow, ProjectMissionLinkRow,
                         ProjectRow, ProjectTaskLinkRow, WorkspaceRow)


def check_approved_repair_project(session, workspace_id, mission_id):
    approval = session.get(MissionApprovalRow, mission_id)
    if not approval or approval.workspace_id != workspace_id:
        return
    if repair_owner(session, workspace_id, mission_id):
        raise HTTPException(409, "This repair was approved. Review a repair for the new project before changing its target.")


def project_name_key(value: str) -> str:
    normalized = normalize("NFKC", value).casefold().translate(str.maketrans("يك\u200c", "یک "))
    return " ".join(normalized.split())


PROJECT_LOCATION = (
    r"(?<!\w)(?:(?:توی|تو|در|روی|داخل) (?:سایت |پروژه |پروزه )?|"
    r"(?:on|in|for) (?:the )?(?:site |project )?|(?:site|project|سایت|پروژه|پروزه)\s*[:：]\s*)"
)


def named_repair_project(session, workspace_id, request_text):
    """Accept one configured Project named in an explicit location clause."""
    text = project_name_key(request_text).rstrip(" .،؛")
    if not text or text.endswith(("?", "؟")):
        return None
    matches = []
    explicit = set()
    for project in session.scalars(select(ProjectRow).where(ProjectRow.workspace_id == workspace_id,
            ProjectRow.status == "active").execution_options(yield_per=100)):
        names = {project_name_key(value) for value in [project.name, *(project.aliases or [])]}
        alternatives = "|".join(map(re.escape, sorted(names - {""}, key=len, reverse=True)))
        if not alternatives:
            continue
        pattern = r"(?:" + alternatives + r")"
        if re.search(r"(?<!\w)" + pattern + r"(?!\w)", text):
            matches.append(project.id)
            if len(matches) > 1:
                return None
            if re.search(PROJECT_LOCATION + pattern + r"$", text):
                explicit.add(project.id)
    return matches[0] if matches and matches[0] in explicit else None


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)

    @field_validator("name", "description")
    @classmethod
    def valid_text(cls, value: str) -> str:
        if "\x00" in value:
            raise ValueError("Project text cannot contain NUL")
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise ValueError("Project text must be valid UTF-8") from None
        return value


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    expected_version: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=500)
    status: str = Field(pattern=r"^(active|archived)$")
    aliases: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]] | None = Field(
        default=None, max_length=12)

    _valid_text = field_validator("name", "description")(ProjectCreate.valid_text.__func__)

    @field_validator("aliases")
    @classmethod
    def distinct_aliases(cls, value):
        if value is None:
            return value
        keys = {project_name_key(ProjectCreate.valid_text(alias)) for alias in value}
        if "" in keys or len(keys) != len(value):
            raise ValueError("Project aliases must be distinct names")
        return value


class ProjectRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    workspace_id: str
    name: str
    description: str
    aliases: list[str] | None = None
    status: str
    version: int
    created_at: datetime
    updated_at: datetime


def _digest(name: str, description: str) -> str:
    canonical = json.dumps([name, description], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _workspace(session, workspace_id: str) -> None:
    if session.get(WorkspaceRow, workspace_id) is None:
        raise HTTPException(404, "Workspace not found")


def _project(session, workspace_id: str, project_id: str) -> ProjectRow:
    row = session.get(ProjectRow, project_id)
    if row is None or row.workspace_id != workspace_id:
        raise HTTPException(404, "Project not found")
    return row


def register_project_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{workspace_id}/projects"

    @app.get(base)
    def list_projects(workspace_id: str, include_archived: bool = False,
                      limit: int = Query(default=50, ge=1, le=100),
                      after: UUID | None = None):
        with factory() as session:
            _workspace(session, workspace_id)
            statement = select(ProjectRow).where(ProjectRow.workspace_id == workspace_id)
            if not include_archived:
                statement = statement.where(ProjectRow.status == "active")
            if after:
                statement = statement.where(ProjectRow.id > str(after))
            rows = session.scalars(statement.order_by(ProjectRow.id).limit(limit + 1)).all()
            return {"items": [ProjectRead.model_validate(row).model_dump(mode="json") for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].id if len(rows) > limit else None}

    @app.post(base, response_model=ProjectRead, status_code=201)
    def create_project(workspace_id: str, payload: ProjectCreate):
        name, description = payload.name.strip(), payload.description.strip()
        if len(name) < 2:
            raise HTTPException(422, "Project name must contain at least 2 characters")
        digest = _digest(name, description)
        with factory() as session:
            _workspace(session, workspace_id)
            existing = session.scalar(select(ProjectRow).where(ProjectRow.workspace_id == workspace_id,
                                                                ProjectRow.request_key == str(payload.request_id)))
            if existing:
                if existing.request_digest != digest:
                    raise HTTPException(409, "Project request ID was already used with different content")
                return existing
            row = ProjectRow(workspace_id=workspace_id, request_key=str(payload.request_id),
                             request_digest=digest, name=name, description=description)
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                existing = session.scalar(select(ProjectRow).where(ProjectRow.workspace_id == workspace_id,
                                                                    ProjectRow.request_key == str(payload.request_id)))
                if existing and existing.request_digest == digest:
                    return existing
                raise HTTPException(409, "Project request conflicted with saved state") from None
            session.refresh(row)
            return row

    @app.get(base + "/{project_id}", response_model=ProjectRead)
    def get_project(workspace_id: str, project_id: UUID):
        with factory() as session:
            return _project(session, workspace_id, str(project_id))

    @app.put(base + "/{project_id}", response_model=ProjectRead)
    def update_project(workspace_id: str, project_id: UUID, payload: ProjectUpdate):
        name = payload.name.strip()
        if len(name) < 2:
            raise HTTPException(422, "Project name must contain at least 2 characters")
        with factory() as session:
            project = _project(session, workspace_id, str(project_id))
            result = session.execute(update(ProjectRow).where(ProjectRow.id == str(project_id),
                ProjectRow.workspace_id == workspace_id, ProjectRow.version == payload.expected_version).values(
                name=name, description=payload.description.strip(), status=payload.status,
                aliases=payload.aliases if payload.aliases is not None else project.aliases,
                version=ProjectRow.version + 1, updated_at=datetime.now(timezone.utc)))
            if result.rowcount != 1:
                session.rollback()
                raise HTTPException(409, "Project changed; refresh before editing")
            session.commit()
            return _project(session, workspace_id, str(project_id))

    @app.get(base + "/{project_id}/work")
    def project_work(workspace_id: str, project_id: UUID,
                     limit: int = Query(default=50, ge=1, le=100),
                     mission_after: UUID | None = None, task_after: UUID | None = None):
        with factory() as session:
            _project(session, workspace_id, str(project_id))
            mission_query = select(MissionRow).join(ProjectMissionLinkRow,
                (ProjectMissionLinkRow.workspace_id == MissionRow.workspace_id) &
                (ProjectMissionLinkRow.mission_id == MissionRow.id)).where(
                ProjectMissionLinkRow.workspace_id == workspace_id,
                ProjectMissionLinkRow.project_id == str(project_id))
            task_query = select(MissionTaskRow).join(ProjectTaskLinkRow,
                (ProjectTaskLinkRow.workspace_id == MissionTaskRow.workspace_id) &
                (ProjectTaskLinkRow.task_id == MissionTaskRow.id)).where(
                ProjectTaskLinkRow.workspace_id == workspace_id,
                ProjectTaskLinkRow.project_id == str(project_id))
            if mission_after:
                mission_query = mission_query.where(MissionRow.id > str(mission_after))
            if task_after:
                task_query = task_query.where(MissionTaskRow.id > str(task_after))
            missions = session.scalars(mission_query.order_by(MissionRow.id).limit(limit + 1)).all()
            tasks = session.scalars(task_query.order_by(MissionTaskRow.id).limit(limit + 1)).all()
            return {"missions": [{"id": row.id, "objective": row.objective, "state": row.state}
                                 for row in missions[:limit]],
                    "tasks": [{"id": row.id, "mission_id": row.mission_id, "title": row.title,
                               "state": row.state} for row in tasks[:limit]],
                    "next_mission_cursor": missions[limit - 1].id if len(missions) > limit else None,
                    "next_task_cursor": tasks[limit - 1].id if len(tasks) > limit else None}

    def link_work(workspace_id: str, project_id: UUID, item_id: UUID, *, mission: bool):
        link_type = ProjectMissionLinkRow if mission else ProjectTaskLinkRow
        target_type = MissionRow if mission else MissionTaskRow
        item_field = "mission_id" if mission else "task_id"
        with factory() as session:
            project = _project(session, workspace_id, str(project_id))
            target = session.scalar(select(target_type).where(target_type.id == str(item_id),
                target_type.workspace_id == workspace_id).with_for_update())
            if target is None or target.workspace_id != workspace_id:
                raise HTTPException(404, "Work item not found")
            key = (workspace_id, project.id, str(item_id))
            if session.get(link_type, key):
                return {"linked": True}
            if project.status != "active":
                raise HTTPException(409, "Archived Project cannot receive new work")
            if mission:
                check_approved_repair_project(session, workspace_id, str(item_id))
            session.add(link_type(workspace_id=workspace_id, project_id=project.id,
                                  **{item_field: str(item_id)}))
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                if session.get(link_type, key):
                    return {"linked": True}
                raise HTTPException(409, "Project work link conflicted with saved state") from None
            return {"linked": True}

    def unlink_work(workspace_id: str, project_id: UUID, item_id: UUID, *, mission: bool):
        link_type = ProjectMissionLinkRow if mission else ProjectTaskLinkRow
        target_type = MissionRow if mission else MissionTaskRow
        item_field = link_type.mission_id if mission else link_type.task_id
        with factory() as session:
            _project(session, workspace_id, str(project_id))
            session.scalar(select(target_type.id).where(target_type.id == str(item_id),
                target_type.workspace_id == workspace_id).with_for_update())
            if mission and session.get(link_type, (workspace_id, str(project_id), str(item_id))):
                check_approved_repair_project(session, workspace_id, str(item_id))
            session.execute(delete(link_type).where(link_type.workspace_id == workspace_id,
                link_type.project_id == str(project_id), item_field == str(item_id)))
            session.commit()

    @app.put(base + "/{project_id}/missions/{mission_id}")
    def link_mission(workspace_id: str, project_id: UUID, mission_id: UUID):
        return link_work(workspace_id, project_id, mission_id, mission=True)

    @app.delete(base + "/{project_id}/missions/{mission_id}", status_code=204)
    def unlink_mission(workspace_id: str, project_id: UUID, mission_id: UUID):
        unlink_work(workspace_id, project_id, mission_id, mission=True)

    @app.put(base + "/{project_id}/tasks/{task_id}")
    def link_task(workspace_id: str, project_id: UUID, task_id: UUID):
        return link_work(workspace_id, project_id, task_id, mission=False)

    @app.delete(base + "/{project_id}/tasks/{task_id}", status_code=204)
    def unlink_task(workspace_id: str, project_id: UUID, task_id: UUID):
        unlink_work(workspace_id, project_id, task_id, mission=False)
