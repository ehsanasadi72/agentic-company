"""Knowledge revisions remain private to their Workspace and source policy."""
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from agentic_company.main import create_app
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def source(title="Runbook", content="Hello, world", visibility="private"):
    return {"request_id": str(uuid4()), "title": title, "content": content,
            "format": "markdown", "visibility": visibility}


def test_source_revision_idempotency_and_revoke(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'knowledge.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        payload = source()
        created = client.post(base, json=payload)
        assert created.status_code == 201, created.text
        document = created.json()
        sid = document["id"]
        assert document["current_revision"] == 1 and document["version"] == 1
        assert client.post(base, json=payload).json()["id"] == sid
        assert client.post(base, json={**payload, "content": "changed"}).status_code == 409
        assert client.get(f"{base}/{sid}").json()["content"] == "Hello, world"
        assert client.get(f"{base}/{sid}").json()["content_revision"] == 1

        revision = {"request_id": str(uuid4()), "expected_version": 1, "content": "Hello, second revision"}
        changed = client.post(f"{base}/{sid}/revisions", json=revision)
        assert changed.status_code == 201, changed.text
        assert changed.json()["content_revision"] == 2 and changed.json()["version"] == 2
        assert client.post(f"{base}/{sid}/revisions", json=revision).json()["content_revision"] == 2
        assert client.post(f"{base}/{sid}/revisions", json={**revision, "content": "other"}).status_code == 409
        assert client.post(f"{base}/{sid}/revisions", json={**revision, "request_id": str(uuid4())}).status_code == 409
        assert client.get(f"{base}/{sid}/revisions/1").json()["content"] == "Hello, world"
        assert client.get(f"{base}/{sid}").json()["content"] == "Hello, second revision"
        assert client.delete(f"{base}/{sid}?expected_version=1").status_code == 409
        assert client.delete(f"{base}/{sid}?expected_version=2").status_code == 204
        assert client.delete(f"{base}/{sid}?expected_version=2").status_code == 204
        assert client.get(f"{base}/{sid}").status_code == 404
        assert client.get(f"{base}/{sid}/revisions/1").status_code == 404
        assert client.get(base).json()["items"] == []
        assert client.post(f"{base}/{sid}/revisions", json={**revision, "expected_version": 3}).status_code == 404


def test_workspace_visibility_private_owner_and_role(secured):
    client, _, token, _ = secured
    first = workspace(client, token)
    second = workspace(client, token, "Other")
    grant(client, token, first, "editor", "editor")
    grant(client, token, first, "viewer", "viewer")
    admin = {"Authorization": "Bearer " + token()}
    editor = {"Authorization": "Bearer " + token("editor")}
    viewer = {"Authorization": "Bearer " + token("viewer")}
    base = f"/api/workspaces/{first}/knowledge/sources"
    private = client.post(base, headers=admin, json=source("Private")).json()["id"]
    shared = client.post(base, headers=admin, json=source("Shared", visibility="workspace")).json()["id"]
    assert client.get(f"{base}/{private}", headers=editor).status_code == 404
    assert client.get(f"{base}/{private}/revisions/1", headers=viewer).status_code == 404
    assert {row["id"] for row in client.get(base, headers=editor).json()["items"]} == {shared}
    assert client.get(f"{base}/{shared}", headers=viewer).status_code == 200
    assert client.get(f"{base}/{shared}", headers=viewer).json()["owner_is_current_user"] is False
    assert client.get(f"{base}/{shared}", headers=admin).json()["owner_is_current_user"] is True
    assert client.post(f"{base}/{shared}/revisions", headers=editor,
                       json={"request_id": str(uuid4()), "expected_version": 1, "content": "hijack"}).status_code == 404
    assert client.delete(f"{base}/{shared}?expected_version=1", headers=editor).status_code == 404
    assert client.post(base, headers=viewer, json=source()).status_code == 403
    assert client.get(f"/api/workspaces/{second}/knowledge/sources/{shared}", headers=admin).status_code == 404
    assert client.get(f"/api/workspaces/{second}/knowledge/sources", headers=editor).status_code == 403


def test_source_validation_and_pagination(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'validation.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        for bad in ["", "nul\x00here", "x" * 60001]:
            assert client.post(base, json=source(content=bad)).status_code == 422
        for index in range(3):
            assert client.post(base, json=source(title=f"Doc {index}")).status_code == 201
        page = client.get(base, params={"limit": 2}).json()
        assert len(page["items"]) == 2 and page["next_cursor"]
        last = client.get(base, params={"limit": 2, "after": page["next_cursor"]}).json()
        assert len(last["items"]) == 1 and last["next_cursor"] is None
        assert client.get(base, params={"after": "invalid"}).status_code == 422


def test_knowledge_migration_refuses_data_loss(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/knowledge/sources"
        assert client.post(base, json=source()).status_code == 201
        assert_legacy_and_current_downgrade_guards(config, 'knowledge_sources',
                                                  'model_usage_finalization', 'knowledge sources')
        assert len(client.get(base).json()["items"]) == 1
