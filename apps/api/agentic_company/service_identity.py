"""Audience-separated, short-lived service authentication and exact read grants.

Service principals never enter the human role registry. A delegated operation
must be narrower than its active grant. No worker execution, approval or
credential issuance is enabled by these metadata routes.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import time
from typing import Literal, Protocol
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import func, select

from agentic_company.db import MissionTaskRow, ProjectRow, ProjectMissionLinkRow, ProjectTaskLinkRow, WorkspaceRow
from agentic_company.oidc import InvalidIdentity, OIDCUnavailable
from agentic_company.service_identity_models import ServiceGrantRow
from agentic_company.managed_identity import _audit
from agentic_company.workspace_invitations import lock_membership_workspace, require_membership_admin

ADMIN = "/api/workspaces/{workspace_id}/identity/service-grants"
SERVICE = "/api/service/workspaces/{workspace_id}/grants/{grant_id}"
SERVICE_ROUTES = frozenset({SERVICE + "/workspace", SERVICE + "/projects/{project_id}/tasks/{task_id}"})
SERVICE_MCP = SERVICE + "/mcp"
SERVICE_A2A = SERVICE + "/a2a"
SERVICE_VIRTUAL_MCP = "/api/service/workspaces/{workspace_id}/virtual-mcp/{server_name}"
TOKEN_MAX_SECONDS = 300
SERVICE_SCOPE = "agentic-company-service"
Operation = Literal["workspace.metadata.read", "project.task.read"]


def service_principal_id(issuer, client, subject):
    return hashlib.sha256(("service\0" + issuer + "\0" + client + "\0" + subject).encode()).hexdigest()


@dataclass(frozen=True)
class ServicePrincipal:
    id: str
    issuer: str
    client_id: str
    subject: str
    audience: str
    issued_at: int
    expires_at: int


@dataclass(frozen=True)
class DelegationScope:
    workspace_id: str
    operations: frozenset[str]
    audience: str
    expires_at: int
    project_id: str | None = None
    mission_id: str | None = None
    task_id: str | None = None
    run_id: str | None = None

    def contains(self, child: DelegationScope, now: int) -> bool:
        if (self.workspace_id != child.workspace_id or self.audience != child.audience or
                not child.operations or not child.operations.issubset(self.operations) or
                not now < child.expires_at <= self.expires_at):
            return False
        return all(getattr(self, field) is None or getattr(self, field) == getattr(child, field)
                   for field in ("project_id", "mission_id", "task_id", "run_id"))


@dataclass(frozen=True)
class CredentialIntent:
    """A broker input, not a credential and not an execution authorization."""
    service_principal_id: str
    grant_id: str
    grant_version: int
    scope: DelegationScope


class ScopedCredentialBroker(Protocol):
    def authorize_intent(self, intent: CredentialIntent) -> None:
        """Recheck current grant and downstream scope before any future issuance."""
        ...


class CreateServiceGrant(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    client_id: str = Field(min_length=1, max_length=120, pattern=r"^[A-Za-z0-9._:-]+$")
    subject: str = Field(min_length=1, max_length=255)
    operation: Operation
    project_id: UUID | None = None
    task_id: UUID | None = None
    purpose: str = Field(min_length=3, max_length=240)
    expires_in_seconds: int = Field(ge=300, le=2592000, strict=True)

    @model_validator(mode="after")
    def check_scope(self):
        try:
            self.subject.encode("utf-8")
            self.purpose.encode("utf-8")
        except UnicodeError:
            raise ValueError("Invalid service identity text") from None
        if "\x00" in self.subject or "\x00" in self.purpose:
            raise ValueError("Invalid service identity text")
        if self.operation == "project.task.read":
            if not self.project_id or not self.task_id:
                raise ValueError("Task reads require exact Project and Task IDs")
        elif self.project_id or self.task_id:
            raise ValueError("Workspace metadata grants must not imply Project access")
        return self


class RevokeServiceGrant(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1, strict=True)


def _require_enabled(security):
    if not security.enabled or not security.settings.service_audience:
        raise HTTPException(409, "Separate service audience is not configured")


def authenticate_service_request(security, request: Request) -> ServicePrincipal:
    route = request.scope["route"].path
    mcp = (route in {SERVICE_MCP, SERVICE_VIRTUAL_MCP} and request.method in {"GET", "POST"}
           or route == SERVICE_A2A and request.method == "POST"
           or route == SERVICE_A2A + "/agent-card" and request.method == "GET")
    if (not security.enabled or not security.settings.service_audience or
            not (mcp or request.method == "GET" and route in SERVICE_ROUTES)):
        raise HTTPException(403, "Service route unavailable")
    if mcp:
        origins = request.headers.getlist("origin")
        if origins and origins != [security.settings.public_url]:
            raise HTTPException(403, "MCP Origin unavailable")
    if request.cookies.get("__Host-agentic_company_session"):
        raise HTTPException(401, "Service access requires a service bearer token only")
    scheme, separator, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not separator or not token:
        raise HTTPException(401, "Service bearer token required")
    try:
        claims = security.provider.verify(token, audience=security.settings.service_audience,
                                          required_scope=SERVICE_SCOPE)
    except OIDCUnavailable:
        raise HTTPException(503, "Identity provider unavailable") from None
    except InvalidIdentity:
        raise HTTPException(401, "Invalid service credentials") from None
    audience = security.settings.service_audience
    client = claims.get("azp")
    issued, expiry = claims.get("iat"), claims.get("exp")
    now = int(time.time())
    scope = claims.get("scope")
    subject = claims.get("sub")
    if (not isinstance(scope, str) or SERVICE_SCOPE not in scope.split() or
            not isinstance(subject, str) or not subject or len(subject) > 255 or
            claims.get("agentic_principal_type") != "service" or
            claims.get("aud") not in (audience, [audience]) or
            not isinstance(client, str) or not client or len(client) > 120 or
            client in {security.settings.client_id, security.settings.audience, audience} or
            type(issued) is not int or type(expiry) is not int or
            issued > now + 5 or not now < expiry <= issued + TOKEN_MAX_SECONDS or
            now - issued >= TOKEN_MAX_SECONDS or "\x00" in client or "\x00" in subject):
        raise HTTPException(401, "Invalid service identity or token lifetime")
    try:
        pid = service_principal_id(security.settings.issuer, client, subject)
    except UnicodeError:
        raise HTTPException(401, "Invalid service identity") from None
    return ServicePrincipal(pid, security.settings.issuer, client, subject, audience, issued, expiry)


def _task_scope(session, wid, project_id, task_id):
    project = session.get(ProjectRow, project_id, populate_existing=True)
    task = session.get(MissionTaskRow, task_id, populate_existing=True)
    if (not project or project.workspace_id != wid or project.status != "active" or
            not task or task.workspace_id != wid):
        raise HTTPException(404, "Service target unavailable")
    projects = set(session.scalars(select(ProjectTaskLinkRow.project_id).where(
        ProjectTaskLinkRow.workspace_id == wid, ProjectTaskLinkRow.task_id == task_id)))
    if task.mission_id:
        projects.update(session.scalars(select(ProjectMissionLinkRow.project_id).where(
            ProjectMissionLinkRow.workspace_id == wid, ProjectMissionLinkRow.mission_id == task.mission_id)))
    if projects != {project_id}:
        raise HTTPException(404, "Service target unavailable")
    return task


def current_service_intent(session, who, wid, grant_id, operation, *, project_id=None, task_id=None):
    """Call at the resource boundary; no cached grant authorizes a later use."""
    now = int(time.time())
    row = session.get(ServiceGrantRow, grant_id, populate_existing=True)
    workspace = session.get(WorkspaceRow, wid, populate_existing=True)
    if (not row or not workspace or workspace.archived_at is not None or not row.enabled or
            row.workspace_id != wid or row.issuer != who.issuer or row.audience != who.audience or
            row.service_principal_id != who.id or row.client_id != who.client_id or row.subject != who.subject or
            who.issued_at < row.created_at or row.expires_at <= now or who.expires_at <= now or
            row.operation != operation or row.project_id != project_id or row.task_id != task_id):
        raise HTTPException(404, "Service grant unavailable")
    parent = DelegationScope(wid, frozenset({row.operation}), row.audience,
                             row.expires_at, row.project_id, task_id=row.task_id)
    child = DelegationScope(wid, frozenset({operation}), who.audience,
                            min(row.expires_at, who.expires_at), project_id, task_id=task_id)
    if not parent.contains(child, now):
        raise HTTPException(403, "Delegation exceeds current grant")
    return CredentialIntent(who.id, row.id, row.version, child)


def revalidate_credential_intent(session, intent: CredentialIntent, settings):
    """Reusable pre-dispatch fence; issuing actual downstream credentials is separate."""
    now = int(time.time())
    row = session.get(ServiceGrantRow, intent.grant_id, populate_existing=True)
    workspace = session.get(WorkspaceRow, intent.scope.workspace_id, populate_existing=True)
    if (settings.mode != "oidc" or not settings.service_audience or
            not row or row.issuer != settings.issuer or row.audience != settings.service_audience or
            not workspace or workspace.archived_at is not None or not row.enabled or
            row.version != intent.grant_version or row.service_principal_id != intent.service_principal_id):
        raise HTTPException(403, "Service grant revoked or changed")
    parent = DelegationScope(row.workspace_id, frozenset({row.operation}), row.audience,
        row.expires_at, row.project_id, task_id=row.task_id)
    if (not parent.contains(intent.scope, now) or
            intent.scope.project_id != row.project_id or intent.scope.task_id != row.task_id or
            intent.scope.mission_id is not None or intent.scope.run_id is not None):
        raise HTTPException(403, "Service delegation expired or changed")
    if row.operation == "project.task.read":
        _task_scope(session, row.workspace_id, row.project_id, row.task_id)
    return intent


class DatabaseCredentialAuthority:
    """No secret retrieval or minting; this is the current durable scope check."""
    def __init__(self, factory, settings):
        self.factory = factory
        self.settings = settings

    def authorize_intent(self, intent: CredentialIntent) -> None:
        with self.factory() as session:
            revalidate_credential_intent(session, intent, self.settings)


def _view(row):
    return {"id": row.id, "client_id": row.client_id, "subject": row.subject,
            "service_principal_id": row.service_principal_id, "audience": row.audience,
            "operation": row.operation, "project_id": row.project_id, "task_id": row.task_id,
            "purpose": row.purpose, "version": row.version, "enabled": row.enabled,
            "created_at": row.created_at, "expires_at": row.expires_at,
            "expired": row.expires_at <= int(time.time())}


def _admin(security, request):
    _require_enabled(security)
    who = request.state.principal
    if not who.session_hash:
        raise HTTPException(403, "Browser administrator sign-in required")
    return who


def register_service_identity_routes(app: FastAPI, security):
    @app.get(ADMIN)
    def grants(workspace_id: str, request: Request, after: UUID | None = None):
        _admin(security, request)
        with security.factory() as session:
            require_membership_admin(session, security, workspace_id, request)
            query = select(ServiceGrantRow).where(ServiceGrantRow.workspace_id == workspace_id)
            if after is not None:
                query = query.where(ServiceGrantRow.id > str(after))
            rows = list(session.scalars(query.order_by(ServiceGrantRow.id).limit(51)))
            return {"audience": security.settings.service_audience, "scope": SERVICE_SCOPE,
                    "token_max_seconds": TOKEN_MAX_SECONDS, "items": [_view(row) for row in rows[:50]],
                    "next_cursor": rows[49].id if len(rows) > 50 else None}

    @app.post(ADMIN, status_code=201)
    def create_grant(workspace_id: str, payload: CreateServiceGrant, request: Request):
        who = _admin(security, request)
        if payload.client_id in {security.settings.client_id, security.settings.audience,
                                 security.settings.service_audience} or payload.subject in security.settings.admin_subjects:
            raise HTTPException(422, "Service and human clients/subjects must be distinct")
        from agentic_company.security import principal_id
        from agentic_company.security_models import WorkspaceMemberRow
        with security.factory.begin() as session:
            lock_membership_workspace(session, workspace_id)
            require_membership_admin(session, security, workspace_id, request)
            digest = hashlib.sha256(json.dumps(payload.model_dump(mode="json", exclude={"request_id"}),
                ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            previous = session.scalar(select(ServiceGrantRow).where(ServiceGrantRow.workspace_id == workspace_id,
                ServiceGrantRow.request_id == str(payload.request_id)))
            if previous:
                if previous.request_sha256 != digest:
                    raise HTTPException(409, "Request ID already used for a different service grant")
                return _view(previous)
            if session.scalar(select(func.count()).select_from(ServiceGrantRow).where(
                    ServiceGrantRow.workspace_id == workspace_id, ServiceGrantRow.enabled.is_(True),
                    ServiceGrantRow.expires_at > int(time.time()))) >= 100:
                raise HTTPException(409, "Active service grant limit reached")
            if session.get(WorkspaceMemberRow, (workspace_id, principal_id(security.settings.issuer, payload.subject))):
                raise HTTPException(409, "Subject already has a human grant")
            project_id = str(payload.project_id) if payload.project_id else None
            task_id = str(payload.task_id) if payload.task_id else None
            if project_id:
                _task_scope(session, workspace_id, project_id, task_id)
            now = int(time.time())
            row = ServiceGrantRow(id=str(uuid4()), workspace_id=workspace_id,
                request_id=str(payload.request_id), request_sha256=digest, issuer=security.settings.issuer,
                client_id=payload.client_id, subject=payload.subject, audience=security.settings.service_audience,
                service_principal_id=service_principal_id(security.settings.issuer, payload.client_id, payload.subject),
                operation=payload.operation, project_id=project_id, task_id=task_id, purpose=payload.purpose,
                version=1, enabled=True, created_by=who.id, created_at=now, expires_at=now+payload.expires_in_seconds)
            session.add(row)
            _audit(session, request, workspace_id, "identity_service_grant", who.id,
                {"grant_id": row.id, "version": row.version, "operation": row.operation}, target=row.service_principal_id)
            result = _view(row)
        return result

    @app.post(ADMIN + "/{grant_id}/revoke")
    def revoke_grant(workspace_id: str, grant_id: UUID, payload: RevokeServiceGrant, request: Request):
        who = _admin(security, request)
        with security.factory.begin() as session:
            lock_membership_workspace(session, workspace_id, active=False)
            require_membership_admin(session, security, workspace_id, request)
            row = session.get(ServiceGrantRow, str(grant_id), with_for_update=True, populate_existing=True)
            if not row or row.workspace_id != workspace_id:
                raise HTTPException(404, "Service grant unavailable")
            if row.version != payload.expected_version:
                raise HTTPException(409, "Service grant changed; refresh")
            if row.enabled:
                row.enabled = False
                row.version += 1
                _audit(session, request, workspace_id, "identity_service_revoke", who.id,
                    {"grant_id": row.id, "version": row.version}, target=row.service_principal_id)
            result = _view(row)
        return result

    @app.get(SERVICE + "/workspace")
    def service_workspace(workspace_id: str, grant_id: UUID, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with security.factory.begin() as session:
            intent = current_service_intent(session, request.state.service_principal, workspace_id, str(grant_id),
                                            "workspace.metadata.read")
            revalidate_credential_intent(session, intent, security.settings)
            _audit(session, request, workspace_id, "identity_service_read", intent.service_principal_id,
                   {"grant_id": intent.grant_id, "version": intent.grant_version, "operation": "workspace.metadata.read"})
            row = session.get(WorkspaceRow, workspace_id, populate_existing=True)
            return {"id": row.id, "version": row.version, "status": "active"}

    @app.get(SERVICE + "/projects/{project_id}/tasks/{task_id}")
    def service_task(workspace_id: str, grant_id: UUID, project_id: UUID, task_id: UUID,
                     request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with security.factory.begin() as session:
            intent = current_service_intent(session, request.state.service_principal, workspace_id, str(grant_id),
                "project.task.read", project_id=str(project_id), task_id=str(task_id))
            revalidate_credential_intent(session, intent, security.settings)
            _audit(session, request, workspace_id, "identity_service_read", intent.service_principal_id,
                   {"grant_id": intent.grant_id, "version": intent.grant_version, "operation": "project.task.read",
                    "project_id": str(project_id), "task_id": str(task_id)})
            task = _task_scope(session, workspace_id, str(project_id), str(task_id))
            return {"id": task.id, "project_id": str(project_id), "state": task.state, "version": task.version}
