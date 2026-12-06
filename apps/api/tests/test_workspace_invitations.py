"""Invitation and human session contracts over the supported HTTP paths."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from itertools import count
import os
from threading import Barrier
from types import SimpleNamespace
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select, text

from agentic_company import workspace_invitations
from agentic_company.security_models import SecurityAuditRow, WorkspaceMemberRow
from agentic_company.workspace_invitation_models import WorkspaceInvitationRow
from test_security import grant, login, secured_client, signing_key, workspace  # noqa: F401


_browser_addresses = count(1)


@pytest.fixture
def oidc_workspace(tmp_path, monkeypatch, signing_key):
    database_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    if database_url:
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with secured_client(database_url or f"sqlite:///{tmp_path / 'identity.db'}", signing_key,
                        bootstrap=not database_url) as (admin, app, token, identity):
        factory = app.state.security.factory
        if database_url:
            with factory() as session:
                assert session.scalar(text("SELECT current_user")) == "agentic_company_api"
        wid = workspace(admin, token)
        yield SimpleNamespace(admin=admin, app=app, token=token, identity=identity, factory=factory,
                              wid=wid, url=f"/api/workspaces/{wid}",
                              bearer={"Authorization": "Bearer " + token()})


@contextmanager
def browser_member(context, subject):
    client = TestClient(context.app, base_url=context.admin.base_url, follow_redirects=False,
                        client=(f"192.0.2.{next(_browser_addresses)}", 50000))
    context.identity["subject"] = subject
    flow = login(client, context.identity)
    result = client.get("/api/auth/callback", params={"state": flow, "code": "trusted-code"})
    assert result.status_code == 302, result.text
    info = client.get("/api/auth/session").json()
    assert info["authenticated"] and info["csrf_token"]
    client.headers.update({"Origin": str(context.admin.base_url).rstrip("/"),
                           "X-CSRF-Token": info["csrf_token"]})
    try:
        yield client
    finally:
        client.close()


def invitation(context, subject, role="editor", *, headers=None, rid=None):
    form = {"request_id": rid or str(uuid4()), "subject": subject, "role": role, "expires_in_seconds": 300}
    result = context.admin.post(context.url + "/invitations", json=form, headers=headers or context.bearer)
    assert result.status_code == 201, result.text
    created = result.json()
    link = urlsplit(created.pop("invite_link"))
    assert not link.query and link.fragment.startswith("workspace-invite=")
    ident, secret = link.fragment.removeprefix("workspace-invite=").split(".")
    assert ident == created["id"]
    return created, {"invitation_id": ident, "token": secret}, form


def parallel(*operations):
    barrier = Barrier(len(operations))

    def run(operation):
        barrier.wait(timeout=10)
        return operation()

    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        return list(pool.map(run, operations))


def test_invitation_binds_identity_role_and_audit_without_disclosing_secret(oidc_workspace, caplog):
    c = oidc_workspace
    created, proof, form = invitation(c, "invited-reviewer", "reviewer")
    route = c.url + "/invitations"
    assert c.admin.post(route, json=form, headers=c.bearer).status_code == 409
    wrong_issuer = {"Authorization": "Bearer " + c.token("invited-reviewer", iss="https://other.example")}
    accept = workspace_invitations.ACCEPT_ROUTE
    assert c.admin.post(accept, headers=wrong_issuer, json=proof).status_code == 401
    c.identity["override"] = {"email": "invited-reviewer@example.invalid", "email_verified": False}
    with browser_member(c, "other-subject") as other:
        assert other.post(accept, json=proof).status_code == 404
        assert other.get(route).status_code in {403, 404}
    c.identity["override"] = {}
    with browser_member(c, "invited-reviewer") as invited:
        csrf = invited.headers.pop("X-CSRF-Token")
        assert invited.post(accept, json=proof).status_code == 403
        invited.headers["X-CSRF-Token"] = csrf
        assert invited.post(accept, json=proof, headers={"Origin": "https://other.example"}).status_code == 403
        result = invited.post(accept, json=proof)
        assert result.status_code == 200 and result.json() == {
            "workspace_id": c.wid, "principal_id": created["principal_id"], "role": "reviewer"}
        assert invited.post(accept, json=proof).status_code == 404
        assert invited.get(route).status_code == 403
    listed = c.admin.get(route, headers=c.bearer)
    assert listed.status_code == 200 and listed.json()["items"][0]["state"] == "accepted"
    with c.factory() as session:
        row = session.get(WorkspaceInvitationRow, created["id"])
        hashed = sha256(proof["token"].encode()).hexdigest()
        assert row.token_hash == hashed and row.accepted_at is not None
        member = session.get(WorkspaceMemberRow, (c.wid, created["principal_id"]))
        assert member.role == "reviewer"
        audit = list(session.scalars(select(SecurityAuditRow).where(SecurityAuditRow.workspace_id == c.wid,
            SecurityAuditRow.action.in_(("invitation_create", "invitation_accept")))))
        assert sorted(row.action for row in audit) == ["invitation_accept", "invitation_create"]
        audit_projection = " ".join(f"{row.route} {row.bindings_json}" for row in audit)
        assert "invited-reviewer" not in audit_projection
        output = audit_projection + listed.text + caplog.text
        assert proof["token"] not in output and hashed not in output and "invite_link" not in output


def test_expiry_revocation_and_issuer_demotion_revoke_pending_authority(oidc_workspace, monkeypatch):
    c = oidc_workspace
    accept = workspace_invitations.ACCEPT_ROUTE
    route = c.url + "/invitations"
    expiring, proof, _ = invitation(c, "expires")
    with monkeypatch.context() as frozen, browser_member(c, "expires") as invited:
        frozen.setattr(workspace_invitations, "time", SimpleNamespace(time=lambda: expiring["expires_at"]))
        assert invited.post(accept, json=proof).status_code == 404
        assert c.admin.get(route, headers=c.bearer).json()["items"][0]["state"] == "expired"
    revoked, proof, _ = invitation(c, "revoked")
    foreign = workspace(c.admin, c.token, "Second workspace")
    assert c.admin.post(f"/api/workspaces/{foreign}/invitations/{revoked['id']}/revoke",
                        headers=c.bearer).status_code == 404
    for _ in range(2):
        result = c.admin.post(route + f"/{revoked['id']}/revoke", headers=c.bearer)
        assert result.status_code == 200 and result.json()["state"] == "revoked"
    with browser_member(c, "revoked") as invited:
        assert invited.post(accept, json=proof).status_code == 404
    replaced, original_proof, _ = invitation(c, "now-direct-member", "reviewer")
    grant(c.admin, c.token, c.wid, "now-direct-member", "viewer")
    with browser_member(c, "now-direct-member") as directly_granted:
        assert directly_granted.post(accept, json=original_proof).status_code == 404
    with c.factory() as session:
        assert session.get(WorkspaceInvitationRow, replaced["id"]).revoked_at is not None
        assert session.get(WorkspaceMemberRow, (c.wid, replaced["principal_id"])).role == "viewer"
    grant(c.admin, c.token, c.wid, "delegated-admin", "admin")
    delegated = {"Authorization": "Bearer " + c.token("delegated-admin")}
    stale, proof, _ = invitation(c, "stale-issuer", headers=delegated)
    grant(c.admin, c.token, c.wid, "delegated-admin", "viewer")
    assert c.admin.get(route, headers=delegated).status_code == 403
    grant(c.admin, c.token, c.wid, "delegated-admin", "admin")
    with browser_member(c, "stale-issuer") as invited:
        assert invited.post(accept, json=proof).status_code == 404
    with c.factory() as session:
        assert session.get(WorkspaceInvitationRow, stale["id"]).revoked_at is not None
        assert session.get(WorkspaceMemberRow, (c.wid, stale["principal_id"])) is None


@pytest.mark.parametrize("revoke", [False, True], ids=["duplicate-accept", "accept-versus-revoke"])
def test_invitation_has_one_atomic_transition_under_concurrency(oidc_workspace, revoke):
    c = oidc_workspace
    created, proof, _ = invitation(c, "concurrent-editor")
    with browser_member(c, "concurrent-editor") as first, browser_member(c, "concurrent-editor") as second:
        def accept(client):
            return client.post(workspace_invitations.ACCEPT_ROUTE, json=proof)

        def revoke_invitation():
            return c.admin.post(c.url + f"/invitations/{created['id']}/revoke", headers=c.bearer)

        left, right = parallel(lambda: accept(first), revoke_invitation if revoke else lambda: accept(second))
    expected = {(200, 409), (404, 200)} if revoke else {(200, 404), (404, 200)}
    assert (left.status_code, right.status_code) in expected, (left.text, right.text)
    with c.factory() as session:
        row = session.get(WorkspaceInvitationRow, created["id"])
        member = session.get(WorkspaceMemberRow, (c.wid, created["principal_id"]))
        assert (row.accepted_at is not None) != (row.revoked_at is not None)
        assert (member is not None) == (row.accepted_at is not None)
        if member is not None:
            assert member.role == "editor"
