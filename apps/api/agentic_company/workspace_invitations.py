"""OIDC invitation lifecycle using current Workspace membership authority.

The invite link contains a random one-time secret in a URL fragment, not a
request path or query. Acceptance is an authenticated, CSRF-protected POST.
All membership mutations share a workspace lock, including direct grants.
"""

import hashlib
import json
import re
import secrets
import time
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError

from agentic_company.db import WorkspaceRow
from agentic_company.security_models import SecurityAuditRow, WorkspaceMemberRow
from agentic_company.workspace_invitation_models import WorkspaceInvitationRow

ACCEPT_ROUTE = "/api/auth/workspace-invitations/accept"
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]{43}")


def principal_for(issuer: str, subject: str) -> str:
    return hashlib.sha256((issuer + "\0" + subject).encode()).hexdigest()


def lock_membership_workspace(session, workspace_id: str, *, active: bool = True, read: bool = False):
    """Serialize direct membership, archive, invitation and acceptance writes."""
    if session.get_bind().dialect.name == "sqlite":
        session.execute(update(WorkspaceRow).where(WorkspaceRow.id == workspace_id)
                        .values(version=WorkspaceRow.version))
    workspace = session.scalar(select(WorkspaceRow).where(WorkspaceRow.id == workspace_id)
                               .with_for_update(read=read).execution_options(populate_existing=True))
    if workspace is None:
        raise HTTPException(404, "Workspace not found")
    if active and workspace.archived_at is not None:
        raise HTTPException(409, "Workspace is archived")
    return workspace


def _current_admin(session, security, workspace_id: str, subject: str, principal_id: str) -> bool:
    if principal_for(security.settings.issuer, subject) != principal_id:
        return False
    if subject in security.settings.admin_subjects:
        return True
    member = session.get(WorkspaceMemberRow, (workspace_id, principal_id), populate_existing=True)
    return bool(member and member.subject == subject and member.role == "admin")


def require_membership_admin(session, security, workspace_id: str, request: Request):
    who = request.state.principal
    if not _current_admin(session, security, workspace_id, who.subject, who.id):
        raise HTTPException(403, "Current Workspace administrator required")
    return who


def invalidate_member_invitations(session, workspace_id: str, principal_id: str, *, issuer: bool):
    """A direct grant/revocation supersedes pending invitations for its target.

    Demotion/revocation also permanently revokes invitations from that issuer,
    even if they later regain the administrator role.
    """
    identities = [WorkspaceInvitationRow.principal_id == principal_id]
    if issuer:
        identities.append(WorkspaceInvitationRow.creator_principal_id == principal_id)
    session.execute(update(WorkspaceInvitationRow).where(
        WorkspaceInvitationRow.workspace_id == workspace_id,
        WorkspaceInvitationRow.accepted_at.is_(None),
        WorkspaceInvitationRow.revoked_at.is_(None),
        or_(*identities),
    ).values(revoked_at=int(time.time())))


class InvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    subject: str = Field(min_length=1, max_length=255)
    role: Literal["viewer", "editor", "reviewer", "admin"]
    expires_in_seconds: Annotated[int, Field(strict=True, ge=300, le=604800)] = 86400


class InvitationAccept(BaseModel):
    model_config = ConfigDict(extra="forbid")
    invitation_id: UUID
    token: SecretStr


def invitation_view(row: WorkspaceInvitationRow, now: int):
    state = ("accepted" if row.accepted_at is not None else "revoked" if row.revoked_at is not None
             else "expired" if row.expires_at <= now else "pending")
    return {"id": row.id, "workspace_id": row.workspace_id, "subject": row.subject,
            "principal_id": row.principal_id, "role": row.role, "state": state,
            "created_at": row.created_at, "expires_at": row.expires_at,
            "accepted_at": row.accepted_at, "revoked_at": row.revoked_at}


def _audit(session, request, row, action):
    # Store only opaque IDs, reviewed role and transition, never raw token,
    # token hash, share link, subject or request body.
    session.add(SecurityAuditRow(
        request_id=request.state.request_id, principal_id=request.state.principal.id,
        target_principal_id=row.principal_id, target_role=row.role, workspace_id=row.workspace_id,
        bindings_json=json.dumps({"workspace_id": row.workspace_id, "invitation_id": row.id}, sort_keys=True),
        action=action, route=request.scope["route"].path, method=request.method,
        status_code=201 if action == "invitation_create" else 200, created_at=int(time.time()),
    ))


def register_workspace_invitations(app: FastAPI, security) -> None:
    factory = security.factory

    def require_oidc():
        if not security.enabled:
            raise HTTPException(409, "Workspace invitations require OIDC mode")

    @app.get("/api/workspaces/{workspace_id}/invitations")
    def list_invitations(workspace_id: str, request: Request,
                         limit: Annotated[int, Query(ge=1, le=100)] = 50,
                         after: UUID | None = None):
        require_oidc()
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            require_membership_admin(session, security, workspace_id, request)
            query = select(WorkspaceInvitationRow).where(WorkspaceInvitationRow.workspace_id == workspace_id)
            if after is not None:
                anchor = session.get(WorkspaceInvitationRow, str(after))
                if anchor is None or anchor.workspace_id != workspace_id:
                    raise HTTPException(422, "Invalid invitation cursor")
                query = query.where(or_(WorkspaceInvitationRow.created_at < anchor.created_at, and_(
                    WorkspaceInvitationRow.created_at == anchor.created_at, WorkspaceInvitationRow.id > anchor.id)))
            rows = session.scalars(query.order_by(WorkspaceInvitationRow.created_at.desc(),
                                                  WorkspaceInvitationRow.id).limit(limit + 1)).all()
            now = int(time.time())
            return {"items": [invitation_view(row, now) for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].id if len(rows) > limit else None}

    @app.post("/api/workspaces/{workspace_id}/invitations", status_code=201)
    def create_invitation(workspace_id: str, payload: InvitationCreate, request: Request):
        require_oidc()
        if payload.subject.strip() != payload.subject or any(ord(c) < 32 or ord(c) == 127 for c in payload.subject):
            raise HTTPException(422, "Supply the exact OIDC subject")
        with factory() as session:
            lock_membership_workspace(session, workspace_id)
            who = require_membership_admin(session, security, workspace_id, request)
            issuer = security.settings.issuer
            pid = principal_for(issuer, payload.subject)
            now = int(time.time())
            previous = session.scalar(select(WorkspaceInvitationRow).where(
                WorkspaceInvitationRow.workspace_id == workspace_id,
                WorkspaceInvitationRow.creator_principal_id == who.id,
                WorkspaceInvitationRow.request_id == str(payload.request_id)))
            if previous is not None:
                raise HTTPException(409, "Invitation request already recorded; the secret cannot be recovered")
            if session.get(WorkspaceMemberRow, (workspace_id, pid)) is not None:
                raise HTTPException(409, "Identity already has Workspace access; use member management")
            pending = session.scalar(select(WorkspaceInvitationRow.id).where(
                WorkspaceInvitationRow.workspace_id == workspace_id,
                WorkspaceInvitationRow.principal_id == pid,
                WorkspaceInvitationRow.expires_at > now,
                WorkspaceInvitationRow.accepted_at.is_(None),
                WorkspaceInvitationRow.revoked_at.is_(None)).limit(1))
            if pending is not None:
                raise HTTPException(409, "A pending invitation already exists; revoke it before creating another")
            token = secrets.token_urlsafe(32)
            row = WorkspaceInvitationRow(
                id=str(uuid4()), workspace_id=workspace_id, request_id=str(payload.request_id),
                issuer=issuer, subject=payload.subject, principal_id=pid, role=payload.role,
                creator_subject=who.subject, creator_principal_id=who.id,
                token_hash=hashlib.sha256(token.encode()).hexdigest(), created_at=now,
                expires_at=now + payload.expires_in_seconds)
            session.add(row)
            _audit(session, request, row, "invitation_create")
            result = invitation_view(row, now)
            try:
                session.commit()
            except IntegrityError:
                raise HTTPException(409, "Invitation changed concurrently; refresh invitations") from None
            return {**result, "invite_link": security.settings.public_url.rstrip("/") +
                    "/#workspace-invite=" + row.id + "." + token}

    @app.post("/api/workspaces/{workspace_id}/invitations/{invitation_id}/revoke")
    def revoke_invitation(workspace_id: str, invitation_id: UUID, request: Request):
        require_oidc()
        with factory() as session:
            lock_membership_workspace(session, workspace_id, active=False)
            require_membership_admin(session, security, workspace_id, request)
            row = session.get(WorkspaceInvitationRow, str(invitation_id), populate_existing=True)
            if row is None or row.workspace_id != workspace_id:
                raise HTTPException(404, "Invitation not found")
            if row.accepted_at is not None:
                raise HTTPException(409, "Invitation already accepted; use member management")
            if row.revoked_at is None:
                row.revoked_at = int(time.time())
                _audit(session, request, row, "invitation_revoke")
            result = invitation_view(row, int(time.time()))
            session.commit()
            return result

    @app.post(ACCEPT_ROUTE)
    def accept_invitation(payload: InvitationAccept, request: Request):
        require_oidc()
        token = payload.token.get_secret_value()
        if TOKEN_PATTERN.fullmatch(token) is None:
            raise HTTPException(404, "Invitation unavailable")
        hashed = hashlib.sha256(token.encode()).hexdigest()
        who = request.state.principal
        key = str(payload.invitation_id)
        # Discover the workspace from a scoped authenticated token lookup, then
        # use a new transaction so SQLite obtains its writer before any reads.
        with factory() as session:
            wid = session.scalar(select(WorkspaceInvitationRow.workspace_id).where(
                WorkspaceInvitationRow.id == key, WorkspaceInvitationRow.token_hash == hashed,
                WorkspaceInvitationRow.principal_id == who.id,
                WorkspaceInvitationRow.issuer == security.settings.issuer,
                WorkspaceInvitationRow.subject == who.subject))
        if wid is None:
            raise HTTPException(404, "Invitation unavailable")
        with factory() as session:
            lock_membership_workspace(session, wid)
            row = session.get(WorkspaceInvitationRow, key, populate_existing=True)
            now = int(time.time())
            if (row is None or row.workspace_id != wid or row.issuer != security.settings.issuer or
                    row.subject != who.subject or row.principal_id != who.id or
                    not secrets.compare_digest(row.token_hash, hashed) or
                    row.accepted_at is not None or row.revoked_at is not None or row.expires_at <= now):
                raise HTTPException(404, "Invitation unavailable")
            if not _current_admin(session, security, wid, row.creator_subject, row.creator_principal_id):
                raise HTTPException(409, "Invitation issuer no longer has administrator authority")
            if session.get(WorkspaceMemberRow, (wid, who.id)) is not None:
                raise HTTPException(409, "Identity already has Workspace access")
            session.add(WorkspaceMemberRow(workspace_id=wid, principal_id=who.id,
                                           subject=who.subject, role=row.role))
            row.accepted_at = now
            request.state.audit_workspace_id = wid
            _audit(session, request, row, "invitation_accept")
            result = {"workspace_id": wid, "principal_id": who.id, "role": row.role}
            try:
                session.commit()
            except IntegrityError:
                raise HTTPException(409, "Membership changed concurrently") from None
            return result
