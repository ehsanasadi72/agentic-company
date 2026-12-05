"""Propose, review and reconcile a version-bound external operation."""
from datetime import timedelta, timezone
from typing import Literal
import json
from uuid import UUID, NAMESPACE_URL, uuid5

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from agentic_company.authorized_routes import ROLES
from agentic_company.conversations import principal
from agentic_company.db import ProjectRow, WorkspaceRow
from agentic_company.draft_label_target import MAX_REVISION, sha256
from agentic_company.external_operation_models import ExternalOperationRow, utcnow
from agentic_company.project_scope_models import ProjectExecutorRow
from agentic_company.security_models import WorkspaceMemberRow
from agentic_company.site_models import ProjectSiteLinkRow, SiteEnvironmentRow, SiteRow
from agentic_company.tool_registry import DRAFT_LABEL_SET, DRAFT_SUMMARY_SET

SUPPORTED_EFFECTS = {spec.key: spec for spec in (DRAFT_LABEL_SET, DRAFT_SUMMARY_SET)}

OPERATIONS = "/api/workspaces/{workspace_id}/projects/{project_id}/external-operations"
APPROVAL_WINDOW = timedelta(minutes=15)
MAX_READBACKS = 4


class OperationError(ValueError):
    pass


class Propose(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    site_id: UUID
    environment_id: UUID
    expected_environment_version: int = Field(ge=1, le=MAX_REVISION, strict=True)
    resource_id: UUID
    expected_revision: int = Field(ge=1, lt=MAX_REVISION, strict=True)
    label: str = Field(min_length=1, max_length=160)
    tool_key: Literal["draft.label.set", "draft.summary.set"] = "draft.label.set"

    @field_validator("label")
    @classmethod
    def label_text(cls, value):
        value.encode("utf-8")
        if any(ord(char) < 32 or ord(char) == 127 for char in value):
            raise ValueError("Draft field value must be a single line")
        return value


class Decide(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1, le=MAX_REVISION, strict=True)
    proposal_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


def current_target(session, workspace_id, project_id, site_id, environment_id):
    pairs = session.execute(select(SiteRow, SiteEnvironmentRow)
        .join(SiteEnvironmentRow, (SiteRow.id == SiteEnvironmentRow.site_id) &
              (SiteRow.workspace_id == SiteEnvironmentRow.workspace_id))
        .join(ProjectSiteLinkRow, (ProjectSiteLinkRow.site_id == SiteRow.id) &
              (ProjectSiteLinkRow.workspace_id == SiteRow.workspace_id))
        .join(ProjectRow, (ProjectRow.id == ProjectSiteLinkRow.project_id) &
              (ProjectRow.workspace_id == ProjectSiteLinkRow.workspace_id))
        .join(WorkspaceRow, WorkspaceRow.id == SiteRow.workspace_id)
        .where(SiteRow.workspace_id == workspace_id, SiteRow.id == site_id,
               SiteEnvironmentRow.id == environment_id, ProjectRow.id == project_id,
               WorkspaceRow.archived_at.is_(None), ProjectRow.status == "active",
               SiteRow.status == "active", SiteEnvironmentRow.status == "active",
               SiteEnvironmentRow.kind == "staging").execution_options(populate_existing=True)).one_or_none()
    if pairs is None:
        raise OperationError("STAGING_TARGET_UNAVAILABLE")
    return pairs


def actor_version(session, workspace_id, project_id, actor, role, *, secured):
    if secured:
        current_role = session.scalar(select(WorkspaceMemberRow.role).where(
            WorkspaceMemberRow.workspace_id == workspace_id, WorkspaceMemberRow.principal_id == actor))
        if current_role not in ROLES[role]:
            raise OperationError("OPERATION_ACTOR_DENIED")
    elif actor != "local-operator":
        raise OperationError("OPERATION_ACTOR_DENIED")
    member = session.get(ProjectExecutorRow, (workspace_id, project_id, actor), populate_existing=True)
    if member is None or not member.enabled:
        raise OperationError("PROJECT_EXECUTION_DENIED")
    return member.version


def proposal_digest(row):
    values = (row.workspace_id, row.project_id, row.site_id, row.site_version,
              row.environment_id, row.environment_version, row.origin, row.tool_key, row.tool_version,
              row.request_id, row.resource_id, row.expected_revision, row.label, row.proposer, row.proposer_version)
    return sha256(json.dumps(values, ensure_ascii=True, separators=(",", ":")))


def verify_scope(session, row):
    site, env = current_target(session, row.workspace_id, row.project_id, row.site_id, row.environment_id)
    spec = SUPPORTED_EFFECTS.get(row.tool_key)
    if ((site.version, env.version, env.origin) != (row.site_version, row.environment_version, row.origin) or
            spec is None or row.tool_version != spec.version or
            proposal_digest(row) != row.proposal_sha256):
        raise OperationError("OPERATION_PROPOSAL_CHANGED")


def verify_approval(session, row, *, secured, now):
    verify_scope(session, row)
    if (row.approved_at is None or row.reviewer is None or
            row.approved_at.replace(tzinfo=timezone.utc) + APPROVAL_WINDOW < now or
            (secured and row.proposer == row.reviewer)):
        raise OperationError("OPERATION_APPROVAL_INVALID")
    if (actor_version(session, row.workspace_id, row.project_id, row.proposer, "edit", secured=secured) !=
            row.proposer_version or
            actor_version(session, row.workspace_id, row.project_id, row.reviewer, "review", secured=secured) !=
            row.reviewer_version):
        raise OperationError("OPERATION_ACTOR_CHANGED")


def view(row):
    return {key: getattr(row, key) for key in (
        "id", "project_id", "site_id", "site_version", "environment_id", "environment_version", "origin",
        "tool_key", "tool_version", "resource_id", "expected_revision", "label", "proposal_sha256", "proposer",
        "reviewer", "version", "state", "error_code", "created_at", "approved_at", "started_at",
        "reconcile_attempts", "next_check_at", "applied_revision", "observed_revision", "receipt_sha256", "observed_at")}


def propose_operation(factory, workspace_id, project_id, body: Propose, request: Request):
    """Shared native proposal admission; no approval or dispatch occurs here."""
    with factory() as session:
        pid, actor = str(project_id), principal(request)
        try:
            version = actor_version(session, workspace_id, pid, actor, "edit",
                                    secured=request.app.state.security.enabled)
        except OperationError as error:
            raise HTTPException(403, str(error)) from None
        oid = str(uuid5(NAMESPACE_URL, f"agentic_company:external-operation:{workspace_id}:{body.request_id}"))

        def replay(row):
            if (row.project_id != pid or row.proposer != actor or
                    any(getattr(row, key) != value for key, value in body.model_dump(mode="json").items()
                        if key != "expected_environment_version") or
                    row.environment_version != body.expected_environment_version):
                raise HTTPException(409, "External operation key already used for different work")
            return view(row)

        existing = session.get(ExternalOperationRow, oid)
        if existing:
            return replay(existing)
        try:
            site, env = current_target(session, workspace_id, pid, str(body.site_id), str(body.environment_id))
        except OperationError as error:
            raise HTTPException(409, str(error)) from None
        if env.version != body.expected_environment_version:
            raise HTTPException(409, "Staging environment changed")
        row = ExternalOperationRow(id=oid, workspace_id=workspace_id, project_id=pid,
            site_version=site.version, environment_version=env.version, origin=env.origin,
            tool_key=body.tool_key, tool_version=SUPPORTED_EFFECTS[body.tool_key].version, proposer=actor,
            proposer_version=version, **body.model_dump(mode="json", exclude={"expected_environment_version", "tool_key"}))
        row.proposal_sha256 = proposal_digest(row)
        session.add(row)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            existing = session.get(ExternalOperationRow, oid)
            if existing:
                return replay(existing)
            raise HTTPException(409, "External operation target changed") from None
        return view(row)


def register_external_operation_routes(app: FastAPI, factory) -> None:
    path = OPERATIONS + "/{operation_id}"

    def member(session, wid, pid, request, role):
        try:
            return actor_version(session, wid, str(pid), principal(request), role,
                                 secured=request.app.state.security.enabled)
        except OperationError as error:
            raise HTTPException(403, str(error)) from None

    def operation(session, wid, pid, oid, *, lock=False):
        query = select(ExternalOperationRow).where(ExternalOperationRow.workspace_id == wid,
            ExternalOperationRow.project_id == str(pid), ExternalOperationRow.id == str(oid))
        row = session.scalar(query.with_for_update() if lock else query)
        if row is None:
            raise HTTPException(404, "External operation not found")
        return row

    def advance(session, row, **values):
        change = session.execute(update(ExternalOperationRow).where(
            ExternalOperationRow.id == row.id, ExternalOperationRow.version == row.version,
            ExternalOperationRow.state == row.state)
            .values(**values, version=row.version + 1))
        if change.rowcount != 1:
            raise HTTPException(409, "External operation changed")
        session.refresh(row)
        return view(row)

    @app.get(OPERATIONS)
    def list_operations(workspace_id: str, project_id: UUID, request: Request,
                        after: UUID | None = None, limit: int = Query(default=20, ge=1, le=50)):
        with factory() as session:
            member(session, workspace_id, project_id, request, "read")
            query = select(ExternalOperationRow).where(ExternalOperationRow.workspace_id == workspace_id,
                ExternalOperationRow.project_id == str(project_id))
            if after:
                query = query.where(ExternalOperationRow.id > str(after))
            rows = list(session.scalars(query.order_by(ExternalOperationRow.id).limit(limit + 1)))
            return {"items": [view(row) for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].id if len(rows) > limit else None}

    @app.get(path)
    def inspect(workspace_id: str, project_id: UUID, operation_id: UUID, request: Request):
        with factory() as session:
            member(session, workspace_id, project_id, request, "read")
            return view(operation(session, workspace_id, project_id, operation_id))

    @app.post(OPERATIONS, status_code=201)
    def propose(workspace_id: str, project_id: UUID, body: Propose, request: Request):
        return propose_operation(factory, workspace_id, project_id, body, request)

    @app.post(path + "/approve", status_code=202)
    def approve(workspace_id: str, project_id: UUID, operation_id: UUID, body: Decide, request: Request):
        with factory.begin() as session:
            reviewer_version = member(session, workspace_id, project_id, request, "review")
            row = operation(session, workspace_id, project_id, operation_id, lock=True)
            actor, secured = principal(request), request.app.state.security.enabled
            if row.proposal_sha256 != body.proposal_sha256:
                raise HTTPException(409, "Review a current operation proposal")
            if row.reviewer == actor and row.approved_at is not None and body.expected_version == 1:
                return view(row)
            if row.state != "proposed" or row.version != body.expected_version:
                raise HTTPException(409, "Operation version changed")
            try:
                verify_scope(session, row)
                if secured and actor == row.proposer:
                    raise OperationError("INDEPENDENT_REVIEW_REQUIRED")
                proposer = actor_version(session, workspace_id, str(project_id), row.proposer, "edit", secured=secured)
                if proposer != row.proposer_version:
                    raise OperationError("OPERATION_ACTOR_CHANGED")
            except OperationError as error:
                raise HTTPException(409, str(error)) from None
            return advance(session, row, state="queued", reviewer=actor,
                           reviewer_version=reviewer_version, approved_at=utcnow())

    @app.post(path + "/reconcile", status_code=202)
    def reconcile(workspace_id: str, project_id: UUID, operation_id: UUID, body: Decide, request: Request):
        with factory.begin() as session:
            member(session, workspace_id, project_id, request, "review")
            row = operation(session, workspace_id, project_id, operation_id, lock=True)
            if (row.state != "unknown" or row.version != body.expected_version or
                    row.proposal_sha256 != body.proposal_sha256 or row.next_check_at is not None or
                    row.reconcile_attempts >= MAX_READBACKS):
                raise HTTPException(409, "Operation is not available for another readback")
            return advance(session, row, next_check_at=utcnow())
