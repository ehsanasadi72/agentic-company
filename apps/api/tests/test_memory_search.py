"""Only current, unexpired and visible memory may appear in retrieval."""
from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.db import MemoryRevisionRow
from agentic_company.main import create_app
from test_memory_records import memory
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_memory_search_current_revision_expiry_and_forget(tmp_path):
    url = f"sqlite:///{tmp_path / 'search.db'}"
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name":"Fixture","blueprint_id":"blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/memory"
        route = base + "/search"
        first = client.post(base, json=memory("Ｃafe SKU-42", visibility="workspace")).json()
        expired = client.post(base, json={**memory("SKU-42 expired"),
            "expires_at":"2020-01-01T00:00:00Z"}).json()
        hits = client.get(route, params={"q":"Cafe"}).json()["items"]
        assert len(hits)==1 and hits[0]["record_id"]==first["id"] and hits[0]["quote"]=="Ｃafe"
        assert hits[0]["content_sha256"]==first["content_sha256"]
        assert [hit["record_id"] for hit in client.get(route, params={"q":"SKU-42"}).json()["items"]]==[first["id"]]
        assert expired["id"] not in [hit["record_id"] for hit in hits]
        changed = client.post(f"{base}/{first['id']}/revisions", json={
            "request_id":str(uuid4()),"expected_version":1,"content":"New SKU-99",
            "source_turn_id":None,"expires_at":None})
        assert changed.status_code==201
        assert client.get(route, params={"q":"SKU-42"}).json()["items"]==[]
        assert client.get(route, params={"q":"sku-99"}).json()["items"][0]["revision"]==2
        assert client.delete(f"{base}/{first['id']}",params={"expected_version":2}).status_code==204
        assert client.get(route, params={"q":"SKU-99"}).json()["items"]==[]
        assert client.get(route, params={"q":" "}).status_code==422


def test_memory_search_scope_and_corruption(secured):
    client, app, token, _ = secured
    first=workspace(client,token)
    second=workspace(client,token,"Other")
    grant(client,token,first,"viewer","viewer")
    admin={"Authorization":"Bearer "+token()}
    viewer={"Authorization":"Bearer "+token("viewer")}
    base=f"/api/workspaces/{first}/memory"
    private=client.post(base,headers=admin,json=memory("private SKU-88")).json()["id"]
    shared=client.post(base,headers=admin,json=memory("shared SKU-88",visibility="workspace")).json()["id"]
    route=base+"/search"
    assert {h["record_id"] for h in client.get(route,headers=admin,params={"q":"SKU-88"}).json()["items"]}=={private,shared}
    assert [h["record_id"] for h in client.get(route,headers=viewer,params={"q":"SKU-88"}).json()["items"]]==[shared]
    assert client.get(f"/api/workspaces/{second}/memory/search",headers=viewer,params={"q":"SKU-88"}).status_code==403
    assert client.get(f"/api/workspaces/{second}/memory/search",headers=admin,params={"q":"SKU-88"}).json()["items"]==[]
    with app.state.security.factory.begin() as session:
        session.query(MemoryRevisionRow).filter_by(record_id=shared).one().content="tampered"
    assert client.get(route,headers=viewer,params={"q":"SKU-88"}).status_code==503


def test_exact_memory_phrase_ignores_embedded_and_longer_identifiers(tmp_path):
    url = f"sqlite:///{tmp_path / 'identifier.db'}"
    with TestClient(create_app(url)) as client:
        workspace = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"})
        assert workspace.status_code == 201
        base = f"/api/workspaces/{workspace.json()['id']}/memory"
        for text in ("XSKU-42 price", "SKU-420 price", "SKU-42-A price"):
            assert client.post(base, json=memory(text)).status_code == 201
        raw = "XSKU-42 price. Exact price SKU-42 PRICE"
        valid = client.post(base, json=memory(raw))
        assert valid.status_code == 201
        response = client.get(base + "/search", params={"q": "sku-42 price"})
        assert response.status_code == 200
        hits = response.json()["items"]
        assert [hit["record_id"] for hit in hits] == [valid.json()["id"]]
        hit = hits[0]
        assert raw[hit["start"]:hit["end"]] == hit["quote"] == "SKU-42 PRICE"


def test_memory_search_refuses_partial_corpus(tmp_path,monkeypatch):
    import agentic_company.memory_search as search_module
    monkeypatch.setattr(search_module,"MAX_VISIBLE_MEMORIES",1)
    with TestClient(create_app(f"sqlite:///{tmp_path / 'limit.db'}")) as client:
        wid=client.post("/api/workspaces",json={"name":"Fixture","blueprint_id":"blank"}).json()["id"]
        base=f"/api/workspaces/{wid}/memory"
        for _ in range(2):
            assert client.post(base,json=memory("common marker")).status_code==201
        assert client.get(base+"/search",params={"q":"common"}).status_code==503
