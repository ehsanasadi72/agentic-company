"""Memory revisions, private scope and deletion are independent of model context."""
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import MemoryRevisionRow, make_session_factory
from agentic_company.main import create_app
from test_chat_dispatch import result
from test_chat_execution_path import configure_dispatch, start_body
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_model_runs import setup
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def memory(content="The supplier uses SKU-72", *, visibility="private", source_turn_id=None):
    return {"request_id": str(uuid4()), "kind": "fact", "content": content,
            "visibility": visibility, "confirm_workspace_visibility": visibility == "workspace",
            "source_turn_id": source_turn_id, "expires_at": None}


def test_create_correct_expire_and_forget_purges_revisions(tmp_path):
    url = f"sqlite:///{tmp_path / 'memory.db'}"
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/memory"
        payload = memory()
        assert client.post(base, json={**payload, "visibility": "workspace"}).status_code == 422
        assert client.post(base, json={**payload, "expires_at": "tomorrow"}).status_code == 422
        created = client.post(base, json=payload)
        assert created.status_code == 201, created.text
        record = created.json()
        rid = record["id"]
        assert record["confidence_basis"] == "self_reported" and record["owner_is_current_user"]
        assert client.post(base, json=payload).json()["id"] == rid
        assert client.post(base, json={**payload, "content": "changed"}).status_code == 409
        change = {"request_id": str(uuid4()), "expected_version": 1,
                  "content": "Corrected SKU-72", "source_turn_id": None,
                  "expires_at": "2020-01-01T00:00:00Z"}
        updated = client.post(f"{base}/{rid}/revisions", json=change)
        assert updated.status_code == 201, updated.text
        assert updated.json()["supersedes_revision"] == 1 and updated.json()["expired"] is True
        assert client.post(f"{base}/{rid}/revisions", json=change).json()["revision"] == 2
        assert client.post(f"{base}/{rid}/revisions", json={**change, "content": "other"}).status_code == 409
        assert client.get(f"{base}/{rid}/revisions/1").json()["content"] == payload["content"]
        assert client.get(f"{base}/{rid}").json()["content"] == "Corrected SKU-72"
        assert client.delete(f"{base}/{rid}?expected_version=1").status_code == 409
        assert client.delete(f"{base}/{rid}?expected_version=2").status_code == 204
        assert client.delete(f"{base}/{rid}?expected_version=2").status_code == 204
        assert client.get(f"{base}/{rid}").status_code == 404
        assert client.get(f"{base}/{rid}/revisions/1").status_code == 404
        assert client.get(base).json()["items"] == []
        assert client.post(base, json=payload).status_code == 409
    engine, factory = make_session_factory(url)
    with factory() as session:
        assert session.query(MemoryRevisionRow).count() == 0
    engine.dispose()


def test_workspace_visibility_and_owner_controls(secured):
    client, _, token, _ = secured
    first = workspace(client, token)
    second = workspace(client, token, "Other")
    grant(client, token, first, "editor", "editor")
    grant(client, token, first, "viewer", "viewer")
    admin = {"Authorization": "Bearer " + token()}
    editor = {"Authorization": "Bearer " + token("editor")}
    viewer = {"Authorization": "Bearer " + token("viewer")}
    base = f"/api/workspaces/{first}/memory"
    private = client.post(base, headers=admin, json=memory("Private note")).json()["id"]
    shared = client.post(base, headers=admin, json=memory("Shared note", visibility="workspace")).json()["id"]
    assert client.get(f"{base}/{private}", headers=editor).status_code == 404
    assert [row["id"] for row in client.get(base, headers=editor).json()["items"]] == [shared]
    assert client.get(f"{base}/{shared}", headers=viewer).status_code == 200
    assert client.post(f"{base}/{shared}/revisions", headers=editor, json={
        "request_id": str(uuid4()), "expected_version": 1, "content": "hijack"}).status_code == 404
    assert client.delete(f"{base}/{shared}?expected_version=1", headers=editor).status_code == 404
    assert client.post(base, headers=viewer, json=memory()).status_code == 403
    assert client.get(f"/api/workspaces/{second}/memory/{shared}", headers=admin).status_code == 404
    assert client.get(f"/api/workspaces/{second}/memory", headers=editor).status_code == 403


def test_reply_sourced_memory_stays_marked_as_model_suggestion(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'source.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        configure_dispatch(client, wid, provider, model)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        base = f"/api/workspaces/{wid}/memory"
        payload = memory("A proposed fact", source_turn_id=turn["id"])
        assert client.post(base, json=payload).status_code == 409
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        assert client.post(f"{turns}/{turn['id']}/start", json=start_body(readiness)).status_code == 202
        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"),
            send=lambda *args, **kwargs: result(model["model_id"]))
        try:
            assert worker.run_once()
            saved = client.post(base, json=payload)
            assert saved.status_code == 201, saved.text
            row = saved.json()
            assert row["confidence_basis"] == "model_suggested"
            assert row["source_kind"] == "conversation_response"
            assert row["source_turn_id"] == turn["id"]
            revised = client.post(f"{base}/{row['id']}/revisions", json={
                "request_id": str(uuid4()), "expected_version": 1,
                "content": "I confirmed the corrected fact", "source_turn_id": None,
                "expires_at": None})
            assert revised.status_code == 201 and revised.json()["confidence_basis"] == "self_reported"
            assert client.get(f"{base}/{row['id']}/revisions/1").json()["source_kind"] == "conversation_response"
        finally:
            worker.engine.dispose()


def test_memory_migration_refuses_downgrade_with_data(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "head")
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Fixture", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/memory"
        assert client.post(base, json=memory()).status_code == 201
        assert_legacy_and_current_downgrade_guards(config, 'memory_records',
                                                  'conversation_task_origin', 'memory records')
        assert len(client.get(base).json()["items"]) == 1
