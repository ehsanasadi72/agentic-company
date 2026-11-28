"""Identity diagnostics cannot promote provider fixtures to live acceptance."""

import json

from cryptography.hazmat.primitives.asymmetric import rsa
import httpx
import jwt
import pytest

from agentic_company.identity_preflight import check_identity
from agentic_company.oidc import SecuritySettings


@pytest.fixture
def provider():
    settings = SecuritySettings(mode="oidc", issuer="https://identity.example/realms/test",
                                public_url="https://agentic-company.example", client_id="browser", audience="api",
                                client_secret="DO_NOT_LOG_THIS_SECRET", admin_subjects=frozenset({"operator"}))
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwk.update(kid="one", alg="RS256", use="sig")
    state = {"metadata": {"issuer": settings.issuer, "jwks_uri": "https://identity.example/keys",
             "authorization_endpoint": "https://identity.example/authorize", "token_endpoint": "https://identity.example/token",
             "code_challenge_methods_supported": ["S256"], "response_types_supported": ["code"],
             "id_token_signing_alg_values_supported": ["RS256"], "token_endpoint_auth_methods_supported": ["client_secret_basic"]},
             "keys": [jwk], "workspace_status": 401, "mode": "oidc", "authenticated": False,
             "session_status": 200, "requests": []}
    def handler(request):
        state["requests"].append(request)
        assert request.method == "GET" and not request.content
        if request.url.path.endswith("openid-configuration"):
            return httpx.Response(200, json=state["metadata"])
        if request.url.path == "/keys":return httpx.Response(200, json={"keys": state["keys"]})
        if request.url.path == "/api/health":return httpx.Response(200, json={"status": "ok"})
        if request.url.path == "/api/auth/session":
            return httpx.Response(state["session_status"], json={"mode": state["mode"], "authenticated": state["authenticated"]})
        if request.url.path == "/api/workspaces":return httpx.Response(state["workspace_status"])
        raise AssertionError("No login, token exchange or mutation is allowed")
    return settings, state, httpx.MockTransport(handler)


def test_report_has_exact_revision_and_never_claims_full_acceptance(provider):
    settings, state, transport = provider
    result = check_identity(settings, "a" * 40, transport=transport)
    assert result["status"] == "PRECHECKS_PASS"
    assert result["source_revision"] == "a" * 40
    assert result["full_identity_acceptance"] is False
    assert "browser_login_pkce_nonce" in result["not_run"]
    assert settings.client_secret not in json.dumps(result)
    assert all("cookie" not in r.headers for r in state["requests"])
    assert all("authorization" not in r.headers or r.headers["authorization"] == "Bearer agentic-company-invalid-preflight" for r in state["requests"])


@pytest.mark.parametrize("bad", ["wrong-issuer", "cross-origin", "no-pkce", "weak-key", "duplicate-kid",
                                  "unsupported-auth", "no-code", "anonymous-access", "local-mode", "authenticated", "redirect", "numeric-auth"])
def test_broken_live_contract_blocks_preflight(provider, bad):
    settings, state, transport = provider
    if bad == "wrong-issuer":state["metadata"]["issuer"] = "https://elsewhere.example"
    if bad == "cross-origin":state["metadata"]["jwks_uri"] = "https://elsewhere.example/keys"
    if bad == "no-pkce":state["metadata"]["code_challenge_methods_supported"] = ["plain"]
    if bad == "weak-key":
        key = rsa.generate_private_key(public_exponent=65537, key_size=1024)
        state["keys"] = [dict(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True), kid="weak")]
    if bad == "duplicate-kid":state["keys"].append(state["keys"][0].copy())
    if bad == "unsupported-auth":state["metadata"]["token_endpoint_auth_methods_supported"] = ["private_key_jwt"]
    if bad == "no-code":state["metadata"]["response_types_supported"] = ["token"]
    if bad == "anonymous-access":state["workspace_status"] = 200
    if bad == "local-mode":state["mode"] = "local"
    if bad == "authenticated":state["authenticated"] = True
    if bad == "numeric-auth":state["authenticated"] = 0
    if bad == "redirect":state["session_status"] = 302
    result = check_identity(settings, "a" * 40, transport=transport)
    assert result["status"] == "BLOCKED"
    assert any(c["status"] == "FAIL" for c in result["checks"])
    assert result["full_identity_acceptance"] is False


def test_transport_exception_does_not_leak_secrets(provider):
    settings, _, _ = provider
    def unavailable(request):
        raise httpx.ConnectError(settings.client_secret, request=request)
    result = check_identity(settings, "a" * 40, transport=httpx.MockTransport(unavailable))
    assert result["status"] == "BLOCKED"
    assert settings.client_secret not in json.dumps(result)


def test_invalid_revision_performs_no_network(provider):
    settings, _, _ = provider
    def forbidden(request):raise AssertionError("No request allowed")
    with pytest.raises(ValueError):check_identity(settings, "main", transport=httpx.MockTransport(forbidden))
