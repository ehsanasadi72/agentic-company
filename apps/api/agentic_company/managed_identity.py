"""Reviewed mapping revisions and short-lived browser-only managed membership.

Only viewer authority is activated here. Directory claims never manufacture
a durable manual grant, an administrator or a Worker execution principal.
The claims used for reconciliation come exclusively from the verified login
callback; preview request bodies cannot reach that path.
"""
from __future__ import annotations

import hashlib
import json
import time
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import and_, delete, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased

from agentic_company.db import WorkspaceRow
from agentic_company.identity_mapping_preview import MappingPreview, MappingRule, evaluate_mapping_preview
from agentic_company.managed_identity_models import (
    IdentityObservationRow, IdentityPolicyRevisionRow as Policy,
    ManagedIdentityBlockRow as Block, ManagedMembershipRow as Grant,
)
from agentic_company.security_models import SecurityAuditRow, SessionRow, WorkspaceMemberRow
from agentic_company.workspace_invitations import lock_membership_workspace, require_membership_admin

MAX_FRESHNESS_SECONDS = 180
MAX_ACTIVE_POLICIES = 500
BASE = "/api/workspaces/{workspace_id}/identity/managed-mapping"


class MappingActivation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issuer: str = Field(min_length=1, max_length=512)
    version: int = Field(ge=1, le=2147483647, strict=True)
    rules: list[MappingRule] = Field(min_length=1, max_length=100)
    expected_proposal_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    enabled: bool = Field(strict=True)


class BlockChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=0, le=2147483646, strict=True)
    blocked: bool = Field(strict=True)


def _latest_policy(session, wid):
    return session.scalar(select(Policy).where(Policy.workspace_id == wid)
                          .order_by(Policy.version.desc()).limit(1))


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def _normalize_verified_claims(claims):
    """Reject malformed/oversized claims rather than tolerating partial roles."""
    groups = claims.get("groups", [])
    resources = claims.get("resource_access", {})
    if not isinstance(groups, list) or not isinstance(resources, dict):
        raise ValueError("Invalid directory claim shape")
    if len(groups) > 200 or len(resources) > 30:
        raise ValueError("Directory claims exceed bound")
    if any(not isinstance(item, str) or not item or len(item) > 255 or
           "\x00" in item or not item.startswith("/") for item in groups):
        raise ValueError("Invalid group claim")
    roles = {}
    for client, record in resources.items():
        if not isinstance(client, str) or not client or len(client) > 120 or not isinstance(record, dict):
            raise ValueError("Invalid client claim")
        values = record.get("roles")
        if not isinstance(values, list) or len(values) > 100 or any(
                not isinstance(item, str) or not item or len(item) > 255 or "\x00" in item for item in values):
            raise ValueError("Invalid client role claim")
        roles[client] = sorted(set(values))
    return sorted(set(groups)), roles


def _lock_observation(session, pid, issuer, issued_at, fingerprint):
    # The row serializes observations of the same stable identity. An older
    # login response must never renew an already superseded directory snapshot.
    row = session.get(IdentityObservationRow, pid, with_for_update=True, populate_existing=True)
    if row is not None:
        return row
    try:
        with session.begin_nested():
            row = IdentityObservationRow(principal_id=pid, issuer=issuer, issued_at=issued_at,
                                         claims_sha256=fingerprint, conflicted=False)
            session.add(row)
            session.flush()
        return row
    except IntegrityError:
        return session.get(IdentityObservationRow, pid, with_for_update=True, populate_existing=True)


def reconcile_verified_login(session, issuer, principal_id, session_hash, claims, now):
    """Reconcile only validated, fresh ID-token claims in the login transaction.

    No raw token or directory claim values are stored. Failure to obtain a
    fresh observation cannot extend an existing membership. A malformed newer
    observation revokes that identity's managed leases without touching manual
    grants. Concurrent older observations cannot resurrect stale access.
    """
    issued_at, token_expiry = claims.get("iat"), claims.get("exp")
    if (type(issued_at) is not int or type(token_expiry) is not int or
            issued_at > now + 5 or token_expiry <= now):
        return
    expires = min(token_expiry, issued_at + MAX_FRESHNESS_SECONDS)
    if expires <= now:
        return
    try:
        groups, roles = _normalize_verified_claims(claims)
        fingerprint = _digest([groups, roles, "groups" in claims, "resource_access" in claims])
        valid = True
    except (ValueError, TypeError):
        groups, roles, fingerprint, valid = [], {}, _digest(["invalid"]), False
    if session.get_bind().dialect.name == "sqlite":
        session.execute(update(IdentityObservationRow).where(IdentityObservationRow.principal_id == principal_id)
                        .values(issued_at=IdentityObservationRow.issued_at))
    observation = _lock_observation(session, principal_id, issuer, issued_at, fingerprint)
    if observation is None or observation.issuer != issuer or issued_at < observation.issued_at:
        return
    if issued_at == observation.issued_at and observation.claims_sha256 != fingerprint:
        observation.conflicted = True
    elif issued_at > observation.issued_at:
        observation.issued_at = issued_at
        observation.claims_sha256 = fingerprint
        observation.conflicted = False
    # One current observation, one browser session: old sessions cannot reuse
    # the fresh observation from a different login.
    session.execute(delete(Grant).where(Grant.principal_id == principal_id))
    if observation.conflicted or not valid:
        return
    newer = aliased(Policy)
    policies = list(session.scalars(select(Policy).join(WorkspaceRow, WorkspaceRow.id == Policy.workspace_id).where(
        Policy.issuer == issuer, Policy.enabled.is_(True), WorkspaceRow.archived_at.is_(None),
        ~select(newer.version).where(newer.workspace_id == Policy.workspace_id,
                                    newer.version > Policy.version).exists()
    ).order_by(Policy.workspace_id).limit(MAX_ACTIVE_POLICIES + 1)))
    if len(policies) > MAX_ACTIVE_POLICIES:
        return  # Do not silently grant a partial directory snapshot.
    for policy in policies:
        if session.get(WorkspaceMemberRow, (policy.workspace_id, principal_id)):
            continue  # Manual grants remain authoritative and independent.
        block = session.get(Block, (policy.workspace_id, principal_id))
        if block and block.blocked:
            continue
        try:
            proposal = MappingPreview(issuer=issuer, version=policy.version,
                                     rules=json.loads(policy.rules_json), groups=groups, client_roles=roles)
            # An omitted claim family is not evidence that a deny rule did not match.
            if any(rule.kind == "group" for rule in proposal.rules) and "groups" not in claims:
                continue
            if any(rule.kind == "client_role" for rule in proposal.rules) and "resource_access" not in claims:
                continue
            result = evaluate_mapping_preview(policy.workspace_id, issuer, proposal)
        except (ValidationError, ValueError, HTTPException):
            continue
        if result["proposal_sha256"] != policy.proposal_sha256 or result["proposed_role"] != "viewer":
            continue
        session.add(Grant(workspace_id=policy.workspace_id, principal_id=principal_id,
                          policy_version=policy.version, block_version=block.version if block else 0,
                          role="viewer", session_hash=session_hash,
                          observed_at=now, expires_at=expires))


def managed_workspace_ids(issuer, who, now=None):
    """SQL scope for a live browser-bound managed viewer. Never used by workers."""
    now = int(time.time()) if now is None else now
    newer = aliased(Policy)
    query = select(Grant.workspace_id).join(Policy, and_(
        Policy.workspace_id == Grant.workspace_id, Policy.version == Grant.policy_version
    )).join(IdentityObservationRow, IdentityObservationRow.principal_id == Grant.principal_id
    ).join(WorkspaceRow, WorkspaceRow.id == Grant.workspace_id).where(
        Grant.principal_id == who.id, Grant.session_hash == who.session_hash,
        Grant.expires_at > now, Grant.role == "viewer", Policy.enabled.is_(True),
        Policy.issuer == issuer, IdentityObservationRow.issuer == issuer,
        IdentityObservationRow.conflicted.is_(False), WorkspaceRow.archived_at.is_(None),
        select(SessionRow.token_hash).where(SessionRow.token_hash == Grant.session_hash,
            SessionRow.issuer == issuer, SessionRow.expires_at > now).exists(),
        Grant.block_version == func.coalesce(select(Block.version).where(
            Block.workspace_id == Grant.workspace_id, Block.principal_id == Grant.principal_id).scalar_subquery(), 0),
        ~select(newer.version).where(newer.workspace_id == Policy.workspace_id,
                                    newer.version > Policy.version).exists(),
        ~select(Block.principal_id).where(Block.workspace_id == Grant.workspace_id,
            Block.principal_id == Grant.principal_id, Block.blocked.is_(True)).exists(),
    )
    if not who.session_hash:
        return query.where(False)
    return query


def block_managed_membership(session, wid, pid, actor, blocked=True):
    """Caller owns Workspace mutation lock. A block outlives rule changes."""
    row = session.get(Block, (wid, pid), populate_existing=True)
    if row is None:
        row = Block(workspace_id=wid, principal_id=pid, version=1, blocked=blocked,
                    changed_by=actor, changed_at=int(time.time()))
        session.add(row)
    else:
        row.version += 1
        row.blocked = blocked
        row.changed_by = actor
        row.changed_at = int(time.time())
    session.execute(delete(Grant).where(Grant.workspace_id == wid, Grant.principal_id == pid))
    return row


def _audit(session, request, wid, action, actor, bindings, target=None):
    session.add(SecurityAuditRow(request_id=getattr(request.state, "request_id", str(uuid4())),
        principal_id=actor, target_principal_id=target, workspace_id=wid, action=action,
        bindings_json=json.dumps(bindings, sort_keys=True),
        route=getattr(request.scope.get("route"), "path", BASE)[:240], method=request.method,
        status_code=200, created_at=int(time.time())))


def _browser_admin(security, request):
    if not security.enabled:
        raise HTTPException(409, "OIDC is not configured")
    who = request.state.principal
    if not who.session_hash:
        raise HTTPException(403, "Browser administrator sign-in required")
    return who


def register_managed_identity_routes(app: FastAPI, security):
    @app.get(BASE)
    def current_mapping(workspace_id: str, request: Request):
        _browser_admin(security, request)
        with security.factory() as session:
            require_membership_admin(session, security, workspace_id, request)
            row = _latest_policy(session, workspace_id)
            return {"issuer": security.settings.issuer, "version": row.version if row else 0,
                    "enabled": bool(row and row.enabled and row.issuer == security.settings.issuer),
                    "rules": json.loads(row.rules_json) if row else [],
                    "proposal_sha256": row.proposal_sha256 if row else None,
                    "supported_managed_roles": ["viewer"], "freshness_seconds": MAX_FRESHNESS_SECONDS}

    @app.put(BASE)
    def activate_mapping(workspace_id: str, payload: MappingActivation, request: Request):
        who = _browser_admin(security, request)
        proposal = MappingPreview(issuer=payload.issuer, version=payload.version, rules=payload.rules)
        result = evaluate_mapping_preview(workspace_id, security.settings.issuer, proposal)
        if result["proposal_sha256"] != payload.expected_proposal_sha256:
            raise HTTPException(409, "Preview the exact mapping revision before activation")
        if payload.enabled and any(rule.effect == "grant" and rule.role != "viewer" for rule in payload.rules):
            raise HTTPException(422, "Managed write, review and admin authority is not available")
        with security.factory.begin() as session:
            lock_membership_workspace(session, workspace_id)
            require_membership_admin(session, security, workspace_id, request)
            previous = _latest_policy(session, workspace_id)
            if payload.version != (previous.version + 1 if previous else 1):
                raise HTTPException(409, "Mapping version changed; refresh and preview again")
            session.add(Policy(workspace_id=workspace_id, version=payload.version, issuer=payload.issuer,
                rules_json=json.dumps([rule.model_dump(mode="json") for rule in payload.rules],
                                      ensure_ascii=True, separators=(",", ":"), sort_keys=True),
                proposal_sha256=result["proposal_sha256"], enabled=payload.enabled,
                activated_by=who.id, activated_at=int(time.time())))
            # Existing leases immediately fail current-revision comparison,
            # even if a concurrent login was evaluating the previous policy.
            session.execute(delete(Grant).where(Grant.workspace_id == workspace_id))
            _audit(session, request, workspace_id, "identity_mapping_activate", who.id,
                {"version": payload.version, "proposal_sha256": result["proposal_sha256"],
                 "enabled": payload.enabled})
        return {"version": payload.version, "enabled": payload.enabled,
                "proposal_sha256": result["proposal_sha256"], "requires_new_login": True}

    @app.get(BASE + "/members")
    def list_managed(workspace_id: str, request: Request, after: str | None = None):
        _browser_admin(security, request)
        if after is not None and (len(after) != 64 or any(c not in "0123456789abcdef" for c in after)):
            raise HTTPException(422, "Invalid cursor")
        with security.factory() as session:
            require_membership_admin(session, security, workspace_id, request)
            # Union includes explicitly blocked identities even if no live lease.
            members = select(Grant.principal_id).where(Grant.workspace_id == workspace_id)
            blocks = select(Block.principal_id).where(Block.workspace_id == workspace_id)
            ids = members.union(blocks).subquery()
            query = select(ids.c.principal_id).order_by(ids.c.principal_id).limit(51)
            if after is not None:
                query = query.where(ids.c.principal_id > after)
            page = list(session.scalars(query))
            policy = _latest_policy(session, workspace_id)
            items = []
            for pid in page[:50]:
                grant = session.get(Grant, (workspace_id, pid))
                block = session.get(Block, (workspace_id, pid))
                manual = session.get(WorkspaceMemberRow, (workspace_id, pid))
                observation = session.get(IdentityObservationRow, pid)
                browser = session.get(SessionRow, grant.session_hash) if grant else None
                workspace = session.get(WorkspaceRow, workspace_id)
                items.append({"principal_id": pid, "source": "managed", "manual_role": manual.role if manual else None,
                    "policy_version": grant.policy_version if grant else None,
                    "expires_at": grant.expires_at if grant else None,
                    "eligible_lease": bool(grant and policy and policy.enabled and workspace and
                        workspace.archived_at is None and observation and not observation.conflicted and
                        observation.issuer == security.settings.issuer and browser and
                        browser.issuer == security.settings.issuer and browser.expires_at > int(time.time()) and
                        policy.issuer == security.settings.issuer and grant.policy_version == policy.version and
                        grant.expires_at > int(time.time()) and grant.block_version == (block.version if block else 0)
                        and not (block and block.blocked)),
                    "blocked": bool(block and block.blocked), "block_version": block.version if block else 0})
            return {"items": items, "next_cursor": page[49] if len(page) > 50 else None}

    @app.put(BASE + "/members/{principal_id}")
    def change_block(workspace_id: str, principal_id: str, payload: BlockChange, request: Request):
        who = _browser_admin(security, request)
        if len(principal_id) != 64 or any(c not in "0123456789abcdef" for c in principal_id):
            raise HTTPException(422, "Invalid principal")
        with security.factory.begin() as session:
            lock_membership_workspace(session, workspace_id, active=False)
            require_membership_admin(session, security, workspace_id, request)
            block = session.get(Block, (workspace_id, principal_id), populate_existing=True)
            if payload.expected_version != (block.version if block else 0):
                raise HTTPException(409, "Managed block changed; refresh")
            row = block_managed_membership(session, workspace_id, principal_id, who.id, payload.blocked)
            _audit(session, request, workspace_id, "identity_managed_block", who.id,
                   {"version": row.version, "blocked": row.blocked}, target=principal_id)
            return {"blocked": row.blocked, "version": row.version, "requires_new_login": True}
