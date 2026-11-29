"""Current, readable exact quotes are the only accepted citations."""
from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.db import KnowledgeRevisionRow, make_session_factory
from agentic_company.main import create_app
from test_knowledge_sources import source
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_citation_verifies_exact_current_quote_and_rejects_stale_or_false(tmp_path):
    url = f"sqlite:///{tmp_path / 'cite.db'}"
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        search = f"/api/workspaces/{wid}/knowledge/search"
        route = f"/api/workspaces/{wid}/knowledge/citations/verify"
        sid = client.post(base, json=source(content="Ｃafe SKU-42 is available", visibility="workspace")).json()["id"]
        claim = client.get(search, params={"q": "Cafe"}).json()["items"][0]
        assert client.post(route, json=claim).status_code == 422  # snippet/title are not part of a claim
        body = {key:claim[key] for key in ("source_id","revision","content_sha256","start","end","quote")}
        verified = client.post(route, json=body)
        assert verified.status_code == 200 and verified.json()["verified"] is True
        assert verified.json()["quote"] == "Ｃafe" and verified.json()["source_id"] == sid
        assert client.post(route, json={**body,"quote":"Cafe"}).status_code == 409
        assert client.post(route, json={**body,"content_sha256":"0"*64}).status_code == 409
        assert client.post(route, json={**body,"end":100}).status_code == 409
        assert client.post(route, json={**body,"start":body["end"]}).status_code == 422
        assert client.post(f"{base}/{sid}/revisions", json={"request_id":str(uuid4()),
            "expected_version":1,"content":"New text"}).status_code == 201
        assert client.post(route, json=body).status_code == 409
        assert client.delete(f"{base}/{sid}", params={"expected_version":2}).status_code == 204
        assert client.post(route, json=body).status_code == 404


def test_citation_acl_and_corrupt_revision(secured):
    client, app, token, _ = secured
    first = workspace(client, token)
    second = workspace(client, token, "Other")
    grant(client, token, first, "viewer", "viewer")
    admin = {"Authorization":"Bearer "+token()}
    viewer = {"Authorization":"Bearer "+token("viewer")}
    base = f"/api/workspaces/{first}/knowledge/sources"
    route = f"/api/workspaces/{first}/knowledge/citations/verify"
    private = client.post(base, headers=admin, json=source(content="private evidence")).json()["id"]
    shared = client.post(base, headers=admin, json=source(content="shared evidence", visibility="workspace")).json()["id"]
    private_hit = client.get(f"/api/workspaces/{first}/knowledge/search", headers=admin,
        params={"q":"private"}).json()["items"][0]
    shared_hit = client.get(f"/api/workspaces/{first}/knowledge/search", headers=viewer,
        params={"q":"shared"}).json()["items"][0]
    def claim(hit):
        return {key:hit[key] for key in ("source_id","revision","content_sha256","start","end","quote")}
    assert private_hit["source_id"] == private and shared_hit["source_id"] == shared
    assert client.post(route, headers=viewer, json=claim(private_hit)).status_code == 404
    assert client.post(route, headers=viewer, json=claim(shared_hit)).status_code == 200
    assert client.post(f"/api/workspaces/{second}/knowledge/citations/verify", headers=admin,
        json=claim(shared_hit)).status_code == 404
    assert client.post(f"/api/workspaces/{second}/knowledge/citations/verify", headers=viewer,
        json=claim(shared_hit)).status_code == 403
    with app.state.security.factory.begin() as session:
        session.query(KnowledgeRevisionRow).filter_by(source_id=shared).one().content = "tampered"
    assert client.post(route, headers=admin, json=claim(shared_hit)).status_code == 503
