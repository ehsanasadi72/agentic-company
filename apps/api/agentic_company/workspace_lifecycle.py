"""Workspace configuration and admission of new work."""

from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Literal

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import event, select, update
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from agentic_company.authorized_routes import workspace_route_key
from agentic_company.db import WorkspaceRow


ARCHIVED_OPERATIONS = frozenset({
    ("PUT", "/api/workspaces/{}/identity/managed-mapping/members/{}"),
    ("POST", "/api/workspaces/{}/identity/service-grants/{}/revoke"),
    ("POST", "/api/workspaces/{}/memory/summaries/preview"),
    ("PATCH", "/api/workspaces/{}/lifecycle"),
    ("DELETE", "/api/workspaces/{}/artifacts/{}"),
    ("DELETE", "/api/workspaces/{}/knowledge/sources/{}"),
    ("DELETE", "/api/workspaces/{}/memory/{}"),
    ("DELETE", "/api/workspaces/{}/members/{}"),
    ("POST", "/api/workspaces/{}/invitations/{}/revoke"),
    ("POST", "/api/workspaces/{}/context-preview"),
    ("POST", "/api/workspaces/{}/conversations/{}/turns/{}/run/cancel"),
    ("POST", "/api/workspaces/{}/knowledge/citations/verify"),
    ("POST", "/api/workspaces/{}/knowledge/import-jobs/{}/cancel"),
    ("POST", "/api/workspaces/{}/missions/{}/execution/review"),
    ("POST", "/api/workspaces/{}/missions/{}/execution/cancel"),
    ("POST", "/api/workspaces/{}/missions/{}/tasks/{}/review"),
    ("POST", "/api/workspaces/{}/model-runs/{}/close-unknown"),
    ("POST", "/api/workspaces/{}/model-runs/{}/reconcile-unknown"),
    ("POST", "/api/workspaces/{}/model-connections/{}/disable"),
    ("POST", "/api/workspaces/{}/model-connections/{}/models/{}/disable"),
    ("POST", "/api/workspaces/{}/organization/agents/{}/tool-grants/{}/revoke"),
    ("POST", "/api/workspaces/{}/organization/collaborations/{}/respond"),
    ("POST", "/api/workspaces/{}/organization/collaborations/{}/stop"),
    ("POST", "/api/workspaces/{}/skills/{}/deactivate"),
})


class WorkspaceLifecycleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    expected_version: int = Field(ge=1)
    name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    status: Literal["active", "archived"] | None = None

    @model_validator(mode="after")
    def require_change(self):
        if self.name is None and self.description is None and self.status is None:
            raise ValueError("A Workspace update is required")
        return self


def update_workspace_lifecycle(session: Session, workspace_id: str, payload: WorkspaceLifecycleUpdate):
    row = session.get(WorkspaceRow, workspace_id)
    if row is None:
        raise HTTPException(404, "Workspace not found")
    if row.version != payload.expected_version:
        raise HTTPException(409, "Workspace settings changed; reload and review your changes")
    changes = {}
    if payload.name is not None and payload.name != row.name:
        changes["name"] = payload.name
    if payload.description is not None and payload.description != row.description:
        changes["description"] = payload.description
    if payload.status == "archived" and row.archived_at is None:
        changes["archived_at"] = datetime.now(timezone.utc)
    if payload.status == "active" and row.archived_at is not None:
        changes["archived_at"] = None
    if not changes:
        return row
    result = session.execute(update(WorkspaceRow).where(
        WorkspaceRow.id == workspace_id, WorkspaceRow.version == payload.expected_version,
    ).values(**changes, version=WorkspaceRow.version + 1))
    if result.rowcount != 1:
        raise HTTPException(409, "Workspace settings changed; reload and review your changes")
    session.commit()
    session.refresh(row)
    return row


def workspace_admission(factory):
    """Use the request scope to fence existing API writes in their own transaction."""
    admitted_workspace: ContextVar[str | None] = ContextVar("workspace_for_new_work", default=None)

    def require_active(session: Session, workspace_id: str, *, lock: bool = False) -> None:
        lookup = select(WorkspaceRow.archived_at).where(WorkspaceRow.id == workspace_id)
        row = session.execute(lookup.with_for_update(read=True) if lock else lookup).first()
        if row is None:
            raise HTTPException(404, "Workspace not found")
        if row.archived_at is not None:
            raise HTTPException(409, "This Workspace is archived and cannot accept new work")

    def preflight(workspace_id: str):
        with factory() as session:
            require_active(session, workspace_id)

    @event.listens_for(factory, "before_commit")
    def fence_archival(session):
        workspace_id = admitted_workspace.get()
        if workspace_id is None:
            return
        if session.get_bind().dialect.name == "sqlite":
            # SQLite has no row locks. Reserve its writer in the same
            # transaction before allowing pending business records to flush.
            locked = session.execute(update(WorkspaceRow).where(
                WorkspaceRow.id == workspace_id, WorkspaceRow.archived_at.is_(None),
            ).values(version=WorkspaceRow.version))
            if locked.rowcount == 1:
                return
        require_active(session, workspace_id, lock=True)

    async def admit(request: Request):
        workspace_id = request.path_params.get("workspace_id") or request.path_params.get("wid")
        route = request.scope["route"].path
        if (not workspace_id or not route.startswith("/api/workspaces/")
                or request.method in {"GET", "HEAD", "OPTIONS"}
                or workspace_route_key(request.method, route) in ARCHIVED_OPERATIONS):
            yield
            return
        await run_in_threadpool(preflight, workspace_id)
        token = admitted_workspace.set(workspace_id)
        try:
            yield
        finally:
            admitted_workspace.reset(token)

    return admit
