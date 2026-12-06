"""Shared human comments, never Agent input, execution authority or approval."""
from datetime import datetime, timezone
import hashlib
import json
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import and_, or_, select, func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import MissionTaskRow, ProjectMissionLinkRow, ProjectTaskLinkRow, WorkspaceRow
from agentic_company.managed_artifacts import verified_content, visible_artifact
from agentic_company.mission_documents import authorize_document_artifact
from agentic_company.project_scope import ProjectScopeError, require_project_member, require_project_executor
from agentic_company.security import allowed
from agentic_company.workspace_invitations import lock_membership_workspace
from agentic_company.work_discussion_models import WorkDiscussionRevisionRow as Revision

BASE = "/api/workspaces/{workspace_id}/tasks/{task_id}/discussion"
MAX_COMMENTS = 500
MAX_VERSIONS = 50


class NewComment(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    body: str = Field(min_length=1, max_length=4000)
    artifact_id: UUID | None = None

    @field_validator("body")
    @classmethod
    def clean_body(cls, value):
        return valid_text(value)


class ChangeComment(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    expected_version: int = Field(ge=1, le=MAX_VERSIONS, strict=True)
    body: str = Field(default="", max_length=4000)
    artifact_id: UUID | None = None
    tombstone: bool = Field(default=False, strict=True)

    @field_validator("body")
    @classmethod
    def clean_body(cls, value):
        return valid_text(value)

    @model_validator(mode="after")
    def check_content(self):
        if self.tombstone and (self.body or self.artifact_id):
            raise ValueError("A removed comment cannot include content")
        if not self.tombstone and not self.body:
            raise ValueError("Comment text is required")
        return self


def _digest(payload: BaseModel, comment_id: str | None = None) -> str:
    fields = [comment_id, payload.model_dump(mode="json", exclude={"request_id"})]
    return hashlib.sha256(json.dumps(fields, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def _access(session: Session, request: Request, wid: str, tid: str, *, write=False):
    actor = principal(request)
    security = request.app.state.security
    who = getattr(request.state, "principal", None)
    if security.enabled:
        if write:
            # Keep membership stable while allowing concurrent commit-time
            # Workspace reads from writers that already hold the Task lock.
            lock_membership_workspace(session, wid, read=True)
            from agentic_company.security_models import WorkspaceMemberRow
            member = session.get(WorkspaceMemberRow, (wid, actor), populate_existing=True)
            role = "admin" if security.is_platform_admin(who) else member.role if member else None
        else:
            role = security.role(wid, who)
        if not allowed(role, request.method, request.scope["route"].path):
            raise HTTPException(403, "Workspace permission denied")
        # Browser identity or Local operator only: bearer credentials cannot
        # create a record asserted to be a human discussion.
        if write and not who.session_hash:
            raise HTTPException(403, "Browser sign-in required for human discussion")
    workspace = session.get(WorkspaceRow, wid, populate_existing=True)
    query = select(MissionTaskRow).where(MissionTaskRow.workspace_id == wid, MissionTaskRow.id == tid)
    if write and session.get_bind().dialect.name == "sqlite":
        session.execute(update(MissionTaskRow).where(MissionTaskRow.workspace_id == wid,
            MissionTaskRow.id == tid).values(version=MissionTaskRow.version))
    task = session.scalar(query.with_for_update() if write else query)
    if not workspace or not task:
        raise HTTPException(404, "Task not found")
    if write and workspace.archived_at is not None:
        raise HTTPException(409, "Archived Workspace")
    projects = set(session.scalars(select(ProjectTaskLinkRow.project_id).where(
        ProjectTaskLinkRow.workspace_id == wid, ProjectTaskLinkRow.task_id == tid)))
    if task.mission_id:
        projects.update(session.scalars(select(ProjectMissionLinkRow.project_id).where(
            ProjectMissionLinkRow.workspace_id == wid, ProjectMissionLinkRow.mission_id == task.mission_id)))
    try:
        for project_id in projects:
            (require_project_executor if write else require_project_member)(session, wid, project_id, actor)
    except ProjectScopeError:
        raise HTTPException(404, "Task not found") from None
    return actor, (who.display_name[:120] if who and who.display_name else "Local operator")


def _reference(session, wid, actor, artifact_id, *, expected_hash=None, lock=False):
    artifact = visible_artifact(session, wid, artifact_id, actor, lock=lock)
    if artifact.visibility != "workspace" or (expected_hash is not None and artifact.sha256 != expected_hash):
        raise HTTPException(404, "Shared artifact unavailable")
    authorize_document_artifact(session, artifact, actor)
    verified_content(artifact)
    return artifact


def _view(session, row, actor):
    artifact = None
    if row.artifact_id and not row.tombstone:
        try:
            item = _reference(session, row.workspace_id, actor, row.artifact_id,
                              expected_hash=row.artifact_sha256)
            artifact = {"id": item.id, "filename": item.filename, "sha256": item.sha256}
        except HTTPException:
            pass
    return {"id": row.comment_id, "version": row.version, "author_name": row.author_name,
            "author_is_current_user": row.author_principal_id == actor,
            "body": None if row.tombstone else row.body, "tombstone": row.tombstone,
            "created_at": row.created_at, "updated_at": row.updated_at,
            "artifact": artifact, "reference_unavailable": bool(row.artifact_id and not artifact)}


def _scope(wid, tid):
    return (Revision.workspace_id == wid, Revision.task_id == tid)


def _latest(session, wid, tid, cid):
    return session.scalar(select(Revision).where(*_scope(wid, tid), Revision.comment_id == cid)
                          .order_by(Revision.version.desc()).limit(1))


def _previous(session, wid, tid, actor, request_id, digest):
    row = session.scalar(select(Revision).where(*_scope(wid, tid),
        Revision.author_principal_id == actor, Revision.request_id == request_id))
    if row is not None and row.request_sha256 != digest:
        raise HTTPException(409, "Request ID already used for a different comment operation")
    return _latest(session, wid, tid, row.comment_id) if row else None


def _commit(session, row):
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Concurrent discussion change; refresh and retry with the same request ID") from None


def register_work_discussion_routes(app: FastAPI, factory: sessionmaker):
    @app.get(BASE)
    def list_comments(workspace_id: str, task_id: UUID, request: Request, response: Response,
                      after: UUID | None = None, limit: int = Query(default=20, ge=1, le=50)):
        response.headers["Cache-Control"] = "no-store"
        tid = str(task_id)
        with factory() as session:
            actor, _ = _access(session, request, workspace_id, tid)
            roots = select(Revision).where(*_scope(workspace_id, tid), Revision.version == 1)
            if after is not None:
                cursor = session.scalar(roots.where(Revision.comment_id == str(after)))
                if not cursor:
                    raise HTTPException(404, "Discussion cursor not found")
                roots = roots.where(or_(Revision.created_at < cursor.created_at,
                    and_(Revision.created_at == cursor.created_at, Revision.comment_id < cursor.comment_id)))
            page = list(session.scalars(roots.order_by(Revision.created_at.desc(), Revision.comment_id.desc())
                                        .limit(limit + 1)))
            ids = [row.comment_id for row in page[:limit]]
            latest = (select(Revision.comment_id, func.max(Revision.version).label("version"))
                      .where(*_scope(workspace_id, tid), Revision.comment_id.in_(ids))
                      .group_by(Revision.comment_id).subquery())
            rows = {row.comment_id: row for row in session.scalars(select(Revision).join(latest,
                and_(Revision.comment_id == latest.c.comment_id, Revision.version == latest.c.version))
                .where(*_scope(workspace_id, tid)))}
            return {"items": [_view(session, rows[cid], actor) for cid in ids],
                    "next_cursor": ids[-1] if len(page) > limit else None}

    @app.post(BASE, status_code=201)
    def create_comment(workspace_id: str, task_id: UUID, payload: NewComment, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        tid = str(task_id)
        digest = _digest(payload)
        with factory() as session:
            actor, name = _access(session, request, workspace_id, tid, write=True)
            existing = _previous(session, workspace_id, tid, actor, str(payload.request_id), digest)
            if existing:
                return _view(session, existing, actor)
            if session.scalar(select(func.count()).select_from(Revision).where(
                    *_scope(workspace_id, tid), Revision.version == 1)) >= MAX_COMMENTS:
                raise HTTPException(409, "Task discussion limit reached")
            artifact = _reference(session, workspace_id, actor, str(payload.artifact_id), lock=True) if payload.artifact_id else None
            now = datetime.now(timezone.utc)
            row = Revision(comment_id=str(uuid4()), version=1, workspace_id=workspace_id, task_id=tid,
                author_principal_id=actor, author_name=name, request_id=str(payload.request_id),
                request_sha256=digest, body=payload.body, tombstone=False, created_at=now, updated_at=now,
                artifact_id=artifact.id if artifact else None, artifact_sha256=artifact.sha256 if artifact else None)
            _commit(session, row)
            return _view(session, row, actor)

    @app.put(BASE + "/{comment_id}")
    def change_comment(workspace_id: str, task_id: UUID, comment_id: UUID, payload: ChangeComment,
                       request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        tid, cid = str(task_id), str(comment_id)
        digest = _digest(payload, cid)
        with factory() as session:
            actor, _ = _access(session, request, workspace_id, tid, write=True)
            existing = _previous(session, workspace_id, tid, actor, str(payload.request_id), digest)
            if existing:
                return _view(session, existing, actor)
            current = _latest(session, workspace_id, tid, cid)
            if not current or current.author_principal_id != actor:
                raise HTTPException(404, "Comment not found")
            if current.tombstone or current.version != payload.expected_version:
                raise HTTPException(409, "Comment changed or removed; refresh discussion")
            if current.version >= MAX_VERSIONS and not payload.tombstone:
                raise HTTPException(409, "Comment edit limit reached")
            artifact = _reference(session, workspace_id, actor, str(payload.artifact_id), lock=True) if payload.artifact_id else None
            row = Revision(comment_id=cid, version=current.version + 1, workspace_id=workspace_id, task_id=tid,
                author_principal_id=actor, author_name=current.author_name, request_id=str(payload.request_id),
                request_sha256=digest, body=payload.body, tombstone=payload.tombstone,
                created_at=current.created_at, updated_at=datetime.now(timezone.utc),
                artifact_id=artifact.id if artifact else None, artifact_sha256=artifact.sha256 if artifact else None)
            _commit(session, row)
            return _view(session, row, actor)
