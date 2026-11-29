"""Manage explicit Project run access, reviewed checkout links and fixed USD caps."""
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from agentic_company.conversations import principal
from agentic_company.model_budget_policy import BudgetPolicyUpdate, budget_view
from agentic_company.model_budget_units import BudgetUnit, USD, budget_fields
from agentic_company.project_scope import ProjectScopeError, checkout_revision, get_project
from agentic_company.project_scope_models import ProjectBudgetRow, ProjectCheckoutRow, ProjectExecutorRow
from agentic_company.security_models import WorkspaceMemberRow


class ExecutorUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_version: int = Field(ge=0)
    enabled: bool


class CheckoutUpdate(ExecutorUpdate):
    expected_sha: str = Field(pattern=r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")


def require_project(session, workspace_id, project_id, *, active=False):
    try:
        row = get_project(session, workspace_id, project_id)
    except ProjectScopeError:
        raise HTTPException(404, "Project not found") from None
    if active and row.status != "active":
        raise HTTPException(409, "Project is archived")
    return row


def put_versioned(session, model, key: dict, expected_version: int, changes: dict, *, conditions=()):
    row = session.get(model, key, populate_existing=True)
    if row is None and expected_version == 0:
        row = model(**key, **changes, version=1)
        session.add(row)
    elif row and row.version == expected_version:
        statement = update(model).filter_by(**key, version=expected_version).where(*conditions)
        if session.execute(statement.values(**changes, version=model.version + 1)).rowcount != 1:
            raise HTTPException(409, "Project setup changed. Refresh before saving.")
    else:
        raise HTTPException(409, "Project setup changed. Refresh before saving.")
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Project setup changed. Refresh before saving.") from None
    session.refresh(row)
    return row


def executor_view(row):
    return {"principal_id": row.principal_id, "enabled": row.enabled, "version": row.version}


def checkout_view(row):
    return {"checkout_id": row.checkout_id, "enabled": row.enabled, "version": row.version,
            "revision_sha": row.revision_sha}


def register_project_execution_routes(app: FastAPI, factory):
    base = "/api/workspaces/{workspace_id}/projects/{project_id}/execution"

    @app.get(base)
    def execution_context(workspace_id: str, project_id: UUID, request: Request):
        actor = principal(request)
        security = request.app.state.security
        admin = not security.enabled or security.role(workspace_id, request.state.principal) == "admin"
        with factory() as session:
            project = require_project(session, workspace_id, str(project_id))
            key = {"workspace_id": workspace_id, "project_id": project.id}
            own = session.get(ProjectExecutorRow, {**key, "principal_id": actor})
            enrolled = own is not None and own.enabled
            checkouts = session.scalars(select(ProjectCheckoutRow).filter_by(**key)
                .order_by(ProjectCheckoutRow.checkout_id).limit(101)).all() if admin or enrolled else []
            return {
                "can_execute": enrolled and project.status == "active",
                "own_executor": executor_view(own) if own else None,
                "budget_configured": session.get(ProjectBudgetRow, key) is not None if admin or enrolled else False,
                "checkouts": [checkout_view(row) for row in checkouts[:100] if admin or row.enabled],
                "has_more_checkouts": len(checkouts) > 100,
            }

    @app.get(base + "/executors")
    def list_executors(workspace_id: str, project_id: UUID,
                       after: str = Query(default="", max_length=64)):
        with factory() as session:
            project = require_project(session, workspace_id, str(project_id))
            rows = session.scalars(select(ProjectExecutorRow).where(
                ProjectExecutorRow.workspace_id == workspace_id, ProjectExecutorRow.project_id == project.id,
                ProjectExecutorRow.principal_id > after).order_by(ProjectExecutorRow.principal_id).limit(101)).all()
            return {"items": [executor_view(row) for row in rows[:100]],
                    "next_cursor": rows[99].principal_id if len(rows) > 100 else None}

    @app.put(base + "/executors/{principal_id}")
    def set_executor(workspace_id: str, project_id: UUID, principal_id: str,
                     payload: ExecutorUpdate, request: Request):
        if len(principal_id) > 64:
            raise HTTPException(404, "Workspace member not found")
        with factory() as session:
            project = require_project(session, workspace_id, str(project_id), active=payload.enabled)
            key = {"workspace_id": workspace_id, "project_id": project.id, "principal_id": principal_id}
            if not payload.enabled and payload.expected_version == 0:
                raise HTTPException(404, "Project executor not found")
            if payload.enabled and principal_id != principal(request):
                member = session.get(WorkspaceMemberRow, (workspace_id, principal_id))
                if not member or member.role not in {"admin", "editor", "reviewer"}:
                    raise HTTPException(404, "Eligible Workspace member not found")
            return executor_view(put_versioned(session, ProjectExecutorRow, key,
                                               payload.expected_version, {"enabled": payload.enabled}))

    @app.put(base + "/checkouts/{checkout_id}")
    def set_checkout(workspace_id: str, project_id: UUID, checkout_id: UUID, payload: CheckoutUpdate):
        with factory() as session:
            project = require_project(session, workspace_id, str(project_id), active=payload.enabled)
            key = {"workspace_id": workspace_id, "project_id": project.id, "checkout_id": str(checkout_id)}
            if payload.enabled:
                if checkout_revision(session, workspace_id, str(checkout_id)) != payload.expected_sha:
                    raise HTTPException(409, "Reviewed checkout revision is unavailable")
            else:
                existing = session.get(ProjectCheckoutRow, key)
                if not existing or existing.revision_sha != payload.expected_sha:
                    raise HTTPException(404, "Project checkout not found")
            return checkout_view(put_versioned(session, ProjectCheckoutRow, key, payload.expected_version,
                                                {"enabled": payload.enabled, "revision_sha": payload.expected_sha}))

    @app.get(base + "/budget")
    def read_budget(workspace_id: str, project_id: UUID, currency: BudgetUnit = USD):
        with factory() as session:
            project = require_project(session, workspace_id, str(project_id))
            return {**budget_view(session.get(ProjectBudgetRow, (workspace_id, project.id)), currency),
                    "enforcement_available": True}

    @app.put(base + "/budget")
    def set_budget(workspace_id: str, project_id: UUID, payload: BudgetPolicyUpdate):
        limit, reserved, spent = budget_fields(payload.unit)
        with factory() as session:
            project = require_project(session, workspace_id, str(project_id), active=True)
            key = {"workspace_id": workspace_id, "project_id": project.id}
            row = put_versioned(session, ProjectBudgetRow, key, payload.expected_version,
                {limit: payload.amount}, conditions=(
                    getattr(ProjectBudgetRow, reserved) + getattr(ProjectBudgetRow, spent) <= payload.amount,))
            return {**budget_view(row, payload.unit), "enforcement_available": True}
