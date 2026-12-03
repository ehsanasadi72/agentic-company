"""Bounded OIDC back-channel logout, with durable anti-resurrection fences."""
from hashlib import sha256
import time
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Request, Response
from sqlalchemy import delete, or_, select, text, update
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from agentic_company.managed_identity_models import ManagedMembershipRow
from agentic_company.oidc import InvalidIdentity, OIDCUnavailable, _bounded_identity_text
from agentic_company.security_models import ProviderLogoutFenceRow, SecurityAuditRow, SessionRow

PATH = "/api/auth/backchannel-logout"
MAX_BODY_BYTES = 20 * 1024


def target_digest(issuer, kind, value):
    return sha256((issuer + "\0" + kind + "\0" + value).encode("utf-8")).hexdigest()


def lock_provider_identity(session, issuer):
    # Both login completion and logout apply this lock before changing sessions.
    # This serializes only the low-volume identity transitions for this issuer.
    if session.get_bind().dialect.name == "postgresql":
        key = int.from_bytes(sha256(("identity-transition:" + issuer).encode()).digest()[:8],
                             "big", signed=True)
        session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})
    else:
        session.execute(update(ProviderLogoutFenceRow).where(False)
                        .values(revoked_through=ProviderLogoutFenceRow.revoked_through))


def login_session_binding(session, settings, claims):
    """Return only the signed identity issuance time and hashed provider sid."""
    issued = claims.get("iat")
    sid = claims.get("sid")
    if type(issued) is not int or issued < 1:
        raise HTTPException(401, "Invalid identity issuance time")
    if sid is not None and not _bounded_identity_text(sid):
        raise HTTPException(401, "Invalid identity session binding")
    sid_hash = target_digest(settings.issuer, "sid", sid) if sid else None
    if settings.backchannel_logout:
        if not sid_hash:
            raise HTTPException(401, "Identity provider session binding required")
        lock_provider_identity(session, settings.issuer)
        sid_fence = session.get(ProviderLogoutFenceRow, sid_hash)
        subject_fence = session.get(ProviderLogoutFenceRow,
            target_digest(settings.issuer, "sub", claims["sub"]))
        if sid_fence or (subject_fence and issued <= subject_fence.revoked_through):
            raise HTTPException(401, "Identity session has been revoked")
    return sid_hash, issued


def revoke_provider_sessions(security, claims, request_id):
    issuer = security.settings.issuer
    sid = claims.get("sid")
    subject = claims.get("sub")
    issued = claims["iat"]
    kind, value = ("sid", sid) if sid else ("sub", subject)
    key = target_digest(issuer, kind, value)
    with security.factory.begin() as session:
        lock_provider_identity(session, issuer)
        fence = session.get(ProviderLogoutFenceRow, key)
        if fence and issued <= fence.revoked_through:
            return  # Valid replay has no further effect.
        if fence:
            fence.revoked_through = issued
        else:
            session.add(ProviderLogoutFenceRow(target_sha256=key, revoked_through=issued))
        conditions = [SessionRow.issuer == issuer]
        if sid:
            conditions.append(SessionRow.provider_sid_sha256 == key)
            if subject:
                conditions.append(SessionRow.subject == subject)
        else:
            conditions.extend([SessionRow.subject == subject, or_(
                SessionRow.identity_issued_at.is_(None), SessionRow.identity_issued_at <= issued)])
        hashes = select(SessionRow.token_hash).where(*conditions)
        session.execute(delete(ManagedMembershipRow).where(
            ManagedMembershipRow.session_hash.in_(hashes)))
        removed = session.execute(delete(SessionRow).where(*conditions)).rowcount
        session.add(SecurityAuditRow(request_id=request_id, principal_id=None,
            action="oidc_backchannel_logout", route=PATH, method="POST", status_code=204,
            created_at=int(time.time()), bindings_json='{}'))
    return removed


def register_backchannel_logout(app: FastAPI, security):
    @app.post(PATH, status_code=204)
    async def backchannel_logout(request: Request):
        if not security.enabled or not security.settings.backchannel_logout:
            raise HTTPException(404, "Back-channel logout unavailable")
        if request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/x-www-form-urlencoded":
            raise HTTPException(415, "Expected logout token form")
        await run_in_threadpool(security.rate_limit, request.client.host if request.client else "unknown",
                                "backchannel_logout", 120)
        raw = bytearray()
        async for part in request.stream():
            raw.extend(part)
            if len(raw) > MAX_BODY_BYTES:
                raise HTTPException(413, "Logout form too large")
        try:
            form = parse_qs(raw.decode("ascii"), strict_parsing=True, max_num_fields=1)
            if set(form) != {"logout_token"} or len(form["logout_token"]) != 1:
                raise ValueError()
            claims = await run_in_threadpool(security.provider.verify_logout, form["logout_token"][0])
            await run_in_threadpool(revoke_provider_sessions, security, claims, request.state.request_id)
        except (InvalidIdentity, UnicodeError, ValueError):
            raise HTTPException(400, "Invalid logout token") from None
        except (OIDCUnavailable, SQLAlchemyError):
            raise HTTPException(503, "Identity logout temporarily unavailable") from None
        return Response(status_code=204)
