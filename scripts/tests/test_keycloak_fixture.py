"""Verify the disposable realm declares the scope requested by browser login."""

from scripts.keycloak_fixture import realm_fixture


def test_browser_profile_scope_is_declared_and_assigned():
    public_url = "https://agentic-company.example"
    fixture = realm_fixture(public_url, "synthetic fixture secret")
    scopes = {scope["name"]: scope for scope in fixture["clientScopes"]}
    browser = next(client for client in fixture["clients"] if client["clientId"] == "agentic-company-browser")

    assert scopes["profile"]["protocol"] == "openid-connect"
    assert "profile" in browser["defaultClientScopes"]
    assert browser["attributes"]["pkce.code.challenge.method"] == "S256"
    assert browser["redirectUris"] == [public_url + "/api/auth/callback"]
