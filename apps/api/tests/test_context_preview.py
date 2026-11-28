"""Explicit reference previews do not imply permission to run a model."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.db import MemoryRevisionRow, ModelRunRow
from agentic_company.main import create_app
from test_knowledge_sources import source
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def memory(client, wid, content="SKU-42 is in stock", *, headers=None, **extra):
    return client.post(f"/api/workspaces/{wid}/memory", headers=headers, json={
        "request_id": str(uuid4()), "kind": "fact", "content": content, **extra})


def cite(hit):
    return {key: hit[key] for key in
        ("source_id", "revision", "content_sha256", "start", "end", "quote")}


def test_preview_pins_exact_selected_sources_and_rechecks_changes(tmp_path):
    url = f"sqlite:///{tmp_path / 'preview.db'}"
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        sid = client.post(f"/api/workspaces/{wid}/knowledge/sources",
            json=source(content="SKU-42 کالا", visibility="workspace")).json()["id"]
        hit = client.get(f"/api/workspaces/{wid}/knowledge/search", params={"q": "SKU-42"}).json()["items"][0]
        note = memory(client, wid).json()
        route = f"/api/workspaces/{wid}/context-preview"
        body = {"knowledge": [cite(hit)], "memory": [{"record_id": note["id"],
            "revision": note["revision"], "content_sha256": note["content_sha256"]}]}
        first = client.post(route, json=body)
        assert first.status_code == 200, first.text
        preview = first.json()
        assert preview["model_context_granted"] is False
        assert [(item["kind"], item["text"]) for item in preview["items"]] == [
            ("knowledge_quote", "SKU-42"), ("memory_note", "SKU-42 is in stock")]
        assert "source_turn_id" not in str(preview) and client.post(route, json=body).json()["sha256"] == preview["sha256"]
        assert client.post(route, json={"knowledge": [cite(hit), cite(hit)]}).status_code == 422
        assert client.post(route, json={"knowledge": [], "memory": []}).status_code == 422
        assert client.post(route, json={"knowledge": [{**cite(hit), "quote": "false"}]}).status_code == 409
        revised = client.post(f"/api/workspaces/{wid}/knowledge/sources/{sid}/revisions",
            json={"request_id": str(uuid4()), "expected_version": 1, "content": "Changed"})
        assert revised.status_code == 201
        assert client.post(route, json=body).status_code == 409
        assert client.delete(f"/api/workspaces/{wid}/memory/{note['id']}",
            params={"expected_version": 1}).status_code == 204
        assert client.post(route, json={"memory": body["memory"]}).status_code == 404
        assert client.post(route, json={"knowledge": [{**cite(hit), "source_id": str(uuid4())}]}).status_code == 404
        assert client.post(route, json={"knowledge": [cite(hit)], "memory": []}).status_code == 409
        with client.app.state.security.factory() as session:
            assert session.query(ModelRunRow).count() == 0


def test_preview_rejects_oversized_selection(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'limit.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        claims = []
        for index in range(5):
            note = memory(client, wid, content=f"{index}:" + "x" * 1900).json()
            claims.append({"record_id": note["id"], "revision": 1,
                           "content_sha256": note["content_sha256"]})
        assert client.post(f"/api/workspaces/{wid}/context-preview",
            json={"memory": claims}).status_code == 413


def test_preview_expiry_and_corrupt_memory_fail_closed(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'expiry.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        expiry = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        expired = memory(client, wid, expires_at=expiry).json()
        route = f"/api/workspaces/{wid}/context-preview"
        claim = {"record_id": expired["id"], "revision": 1,
                 "content_sha256": expired["content_sha256"]}
        assert client.post(route, json={"memory": [claim]}).status_code == 409
        current = memory(client, wid, content="fresh").json()
        claim = {"record_id": current["id"], "revision": 1,
                 "content_sha256": current["content_sha256"]}
        with client.app.state.security.factory.begin() as session:
            session.query(MemoryRevisionRow).filter_by(record_id=current["id"]).one().content = "tampered"
        assert client.post(route, json={"memory": [claim]}).status_code == 503


def test_preview_is_scoped_to_current_reader(secured):
    client, _, token, _ = secured
    first = workspace(client, token)
    second = workspace(client, token, "Second")
    grant(client, token, first, "viewer", "viewer")
    admin = {"Authorization": "Bearer " + token()}
    viewer = {"Authorization": "Bearer " + token("viewer")}
    private = memory(client, first, content="private", headers=admin).json()
    shared = memory(client, first, content="shared", headers=admin,
        visibility="workspace", confirm_workspace_visibility=True).json()
    private_source = client.post(f"/api/workspaces/{first}/knowledge/sources",
        headers=admin, json=source(content="private evidence")).json()["id"]
    private_hit = client.get(f"/api/workspaces/{first}/knowledge/search", headers=admin,
        params={"q": "private evidence"}).json()["items"][0]
    assert private_hit["source_id"] == private_source
    def claim(note):
        return {"record_id": note["id"], "revision": note["revision"],
                "content_sha256": note["content_sha256"]}
    route = f"/api/workspaces/{first}/context-preview"
    assert client.post(route, headers=viewer, json={"memory": [claim(private)]}).status_code == 404
    assert client.post(route, headers=viewer, json={"knowledge": [cite(private_hit)]}).status_code == 404
    assert client.post(route, headers=viewer, json={"memory": [claim(shared)]}).status_code == 200
    assert client.post(f"/api/workspaces/{second}/context-preview", headers=admin,
        json={"memory": [claim(shared)]}).status_code == 404
    assert client.post(f"/api/workspaces/{second}/context-preview", headers=viewer,
        json={"memory": [claim(shared)]}).status_code == 403
