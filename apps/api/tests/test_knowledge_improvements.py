"""A reviewed update preserves source ownership, evidence and search history."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from agentic_company.main import create_app
from test_knowledge_sources import source
from test_security import grant, secured, signing_key, workspace  # noqa: F401


@pytest.fixture
def client_and_root(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'improvement.db'}")) as client:
        created = client.post("/api/workspaces", json={"name": "Knowledge review", "blueprint_id": "blank"})
        yield client, f"/api/workspaces/{created.json()['id']}/knowledge"


def create(client, root, title, content, visibility="workspace", **kwargs):
    base = root + "/sources"
    response = client.post(base, json=source(title, content, visibility), **kwargs)
    assert response.status_code == 201, response.text
    endpoint = base + "/" + response.json()["id"]
    return endpoint, client.get(endpoint, **kwargs).json()


def claim(row, stance="supports"):
    return {"source_id": row["id"], "revision": row["content_revision"],
            "content_sha256": row["content_sha256"], "start": 0, "end": len(row["content"]),
            "quote": row["content"], "stance": stance}


def draft(*proofs):
    return {"request_id": str(uuid4()), "expected_version": 1, "expected_revision": 1,
            "content": "Renewal: heliotrope schedule.", "reason": "Follow the signed schedule.",
            "evidence": list(proofs)}


def review_draft(client, target, payload, **kwargs):
    endpoint = target + "/improvements"
    result = client.post(endpoint, json=payload, **kwargs)
    assert result.status_code == 201, result.text
    detail = endpoint + "/" + result.json()["id"]
    return detail, client.get(detail, **kwargs).json()


def decision(view):
    return {"review_sha256": view["review_sha256"], "confirm": True}


def test_publish_then_revert_replaces_only_current_search_index(client_and_root):
    client, root = client_and_root
    target, _ = create(client, root, "Runbook", "Current anemone schedule.")
    evidence, proof = create(client, root, "Operator schedule", "Approved: heliotrope schedule.")
    payload = draft(claim(proof))
    path, view = review_draft(client, target, payload)
    assert view["state"] == "ready" and view["before"] == "Current anemone schedule."
    assert view["after"] == payload["content"] and view["evidence"][0]["verified"]
    assert review_draft(client, target, payload)[0] == path
    assert client.post(target + "/improvements", json={**payload, "reason": "Changed"}).status_code == 409

    publish = client.post(path + "/apply", json=decision(view))
    assert publish.status_code == 201, publish.text
    assert publish.json()["applied_revision"] == 2
    assert client.post(path + "/apply", json=decision(view)).json()["applied_revision"] == 2
    assert client.get(target + "/revisions/1").json()["content"] == view["before"]
    assert client.get(root + "/search", params={"q": "anemone"}).json()["items"] == []
    hits = client.get(root + "/search", params={"q": "heliotrope"}).json()["items"]
    assert any(hit["source_id"] == target.split("/")[-1] and hit["revision"] == 2 for hit in hits)

    assert client.delete(evidence, params={"expected_version": 1}).status_code == 204
    old = client.get(path).json()
    assert old["state"] == "applied" and not old["evidence_available"] and "after" not in old
    restored = client.post(path + "/revert", json=decision(view)).json()
    assert restored["reverted_revision"] == 3
    assert client.post(path + "/revert", json=decision(view)).json() == restored
    assert client.get(target).json()["content"] == view["before"]
    assert client.get(root + "/search", params={"q": "anemone"}).json()["items"][0]["revision"] == 3


def test_conflict_stale_evidence_and_destination_prevent_publish(client_and_root):
    client, root = client_and_root
    target, _ = create(client, root, "Destination", "Old guidance.")
    supporting, support = create(client, root, "Signed instruction", "Do this.")
    _, dissent = create(client, root, "Other instruction", "Wait for approval.")
    conflicting, view = review_draft(client, target, draft(claim(support), claim(dissent, "conflicts")))
    assert view["state"] == "conflicting"
    assert client.post(conflicting + "/apply", json=decision(view)).status_code == 409
    later, stale = review_draft(client, target, draft(claim(support)))
    assert client.post(supporting + "/revisions", json={"request_id": str(uuid4()), "expected_version": 1,
                         "content": "Replaced instruction."}).status_code == 201
    latest = client.get(later).json()
    assert latest["state"] == "stale" and not latest["evidence_available"] and "after" not in latest
    assert client.post(later + "/apply", json=decision(stale)).status_code == 409
    pending, basis = review_draft(client, target, draft(claim(dissent)))
    assert client.post(target + "/revisions", json={"request_id": str(uuid4()), "expected_version": 1,
        "content": "Independent edit."}).status_code == 201
    assert client.post(pending + "/apply", json=decision(basis)).status_code == 409
    assert client.get(target).json()["content"] == "Independent edit."


def test_workspaces_owners_and_private_evidence_are_isolated(secured):
    client, _, token, _ = secured
    first = workspace(client, token)
    second = workspace(client, token, "Different workspace")
    root = f"/api/workspaces/{first}/knowledge"
    other_root = f"/api/workspaces/{second}/knowledge"
    grant(client, token, first, "editor", "editor")
    owner = {"Authorization": "Bearer " + token()}
    editor = {"Authorization": "Bearer " + token("editor")}
    target, _ = create(client, root, "Shared destination", "Existing text", headers=owner)
    _, evidence = create(client, root, "Private note", "Private customer context", "private", headers=owner)
    _, external = create(client, other_root, "Other workspace note", "Other scope", headers=owner)
    for rejected in (evidence, external):
        denied = client.post(target + "/improvements", json=draft(claim(rejected)), headers=owner)
        assert denied.status_code == 404
    private_target, _ = create(client, root, "Private destination", "Existing note", "private", headers=owner)
    private_path, review = review_draft(client, private_target, draft(claim(evidence)), headers=owner)
    assert review["state"] == "ready"
    assert client.get(private_path, headers=editor).status_code == 404
    _, accepted = create(client, root, "Shared supporting note", "Approved text", headers=owner)
    shared_path, public = review_draft(client, target, draft(claim(accepted)), headers=owner)
    assert client.get(shared_path, headers=editor).status_code == 404
    assert client.post(shared_path + "/apply", json=decision(public), headers=editor).status_code == 404
    assert client.get(shared_path.replace(root, other_root), headers=owner).status_code == 404
