"""A human grant can authorize one scoped read without exposing private data."""
from pathlib import Path
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine

from agentic_company.db import make_session_factory
from agentic_company.main import create_app
from agentic_company.migration_check import verify_schema
from agentic_company.model_runs import claim_model_dispatch, prepare_model_run
from agentic_company.tool_invocation import ToolInvocationError, invoke_knowledge_search
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow
from test_knowledge_sources import source
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def grant_body(*, calls=2, request_id=None):
    return {"request_id": request_id or str(uuid4()), "tool_key": "knowledge.search",
            "max_calls": calls, "expires_in_minutes": 60,
            "confirm_workspace_data_to_agent": True}


def test_granted_search_is_workspace_visible_only_and_replay_is_current(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'tool.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, _, _ = setup(client)
        base = f"/api/workspaces/{wid}/organization/agents/{agent}/tool-grants"
        private = client.post(f"/api/workspaces/{wid}/knowledge/sources",
            json=source("Private", "SKU-12 is private", "private")).json()["id"]
        shared = client.post(f"/api/workspaces/{wid}/knowledge/sources",
            json=source("Shared", "SKU-12 is available", "workspace")).json()["id"]
        assert client.get(f"/api/workspaces/{wid}/tool-catalog").json()["items"][0]["effect"] == "read"
        body = grant_body(calls=1)
        created = client.post(base, json=body)
        assert created.status_code == 201, created.text
        gid = created.json()["id"]
        assert client.post(base, json=body).json()["id"] == gid
        assert client.post(base, json={**body, "max_calls": 2}).status_code == 409
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run_id = prepare_model_run(session, wid, str(uuid4()), agent, 100).id
        with factory.begin() as session:
            assert claim_model_dispatch(session, wid, run_id)
        key = str(uuid4())
        with factory.begin() as session:
            output = invoke_knowledge_search(session, wid, run_id, gid, key,
                {"query": "sku-12", "limit": 5})
            assert [item["source_id"] for item in output["hits"]] == [shared]
            assert output["hits"][0]["quote"] == "SKU-12"
            assert output["context"]["quote"] == "SKU-12 is available"
            assert (output["context"]["start"], output["context"]["end"]) == (0, len("SKU-12 is available"))
            assert private not in str(output)
        with factory.begin() as session:
            assert invoke_knowledge_search(session, wid, run_id, gid, key,
                {"query": "sku-12", "limit": 5}) == output
            assert session.get(ToolGrantRow, gid).used_calls == 1
            assert session.query(ToolInvocationRow).count() == 1
            with pytest.raises(ToolInvocationError, match="TOOL_REQUEST_CONFLICT"):
                invoke_knowledge_search(session, wid, run_id, gid, key, {"query": "other"})
            with pytest.raises(ToolInvocationError, match="TOOL_GRANT_EXHAUSTED"):
                invoke_knowledge_search(session, wid, run_id, gid, str(uuid4()), {"query": "sku-12"})
        assert client.delete(f"/api/workspaces/{wid}/knowledge/sources/{shared}",
            params={"expected_version": 1}).status_code == 204
        with factory.begin() as session:
            with pytest.raises(ToolInvocationError, match="TOOL_RESULT_STALE"):
                invoke_knowledge_search(session, wid, run_id, gid, key, {"query": "sku-12", "limit": 5})
        assert client.post(f"{base}/{gid}/revoke", json={"expected_version": 1}).status_code == 200
        with factory.begin() as session:
            with pytest.raises(ToolInvocationError, match="TOOL_GRANT_DENIED"):
                invoke_knowledge_search(session, wid, run_id, gid, key, {"query": "sku-12", "limit": 5})
        engine.dispose()


def test_cross_workspace_grant_and_run_cannot_mix(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'scope.db'}"
    with TestClient(create_app(url)) as client:
        first, first_agent, _, _, _ = setup(client)
        second, second_agent, _, _, _ = setup(client)
        gid = client.post(f"/api/workspaces/{first}/organization/agents/{first_agent}/tool-grants",
            json=grant_body()).json()["id"]
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run_id = prepare_model_run(session, second, str(uuid4()), second_agent, 100).id
        with factory.begin() as session:
            assert claim_model_dispatch(session, second, run_id)
        with factory.begin() as session:
            with pytest.raises(ToolInvocationError, match="TOOL_SCOPE_DENIED"):
                invoke_knowledge_search(session, second, run_id, gid, str(uuid4()), {"query": "sku"})
        engine.dispose()


def test_expired_or_disabled_grant_cannot_read(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'lifecycle.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, _, _ = setup(client)
        gid = client.post(f"/api/workspaces/{wid}/organization/agents/{agent}/tool-grants",
            json=grant_body()).json()["id"]
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run_id = prepare_model_run(session, wid, str(uuid4()), agent, 100).id
        with factory.begin() as session:
            assert claim_model_dispatch(session, wid, run_id)
        with factory.begin() as session:
            with pytest.raises(ToolInvocationError, match="TOOL_GRANT_EXPIRED"):
                invoke_knowledge_search(session, wid, run_id, gid, str(uuid4()), {"query": "sku"},
                    now=datetime.now(timezone.utc) + timedelta(days=2))
        profile = client.get(f"/api/workspaces/{wid}/organization/agents").json()
        current = next(item for item in profile if item["id"] == agent)
        disabled = client.put(f"/api/workspaces/{wid}/organization/agents/{agent}",
            json={"role": current["role"], "enabled": False,
                  "expected_version": current["version"]})
        assert disabled.status_code == 200, disabled.text
        with factory.begin() as session:
            with pytest.raises(ToolInvocationError, match="TOOL_GRANT_DENIED"):
                invoke_knowledge_search(session, wid, run_id, gid, str(uuid4()), {"query": "sku"})
        engine.dispose()


def test_only_admin_can_issue_or_revoke_grant(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    admin = {"Authorization": "Bearer " + token()}
    agent = client.post(f"/api/workspaces/{wid}/organization/agents", headers=admin,
        json={"name": "Reader", "role": "Reader"}).json()["id"]
    grant(client, token, wid, "editor", "editor")
    editor = {"Authorization": "Bearer " + token("editor")}
    base = f"/api/workspaces/{wid}/organization/agents/{agent}/tool-grants"
    assert client.post(base, headers=editor, json=grant_body()).status_code == 403
    assert client.get(base, headers=editor).status_code == 403
    created = client.post(base, headers=admin, json=grant_body())
    assert created.status_code == 201, created.text
    assert client.post(f"{base}/{created.json()['id']}/revoke", headers=editor,
        json={"expected_version": 1}).status_code == 403


def test_tool_migration_round_trip_on_empty_database(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "grounded_response")
    command.upgrade(config, "head")
    engine = create_engine(url)
    verify_schema(engine)
    command.downgrade(config, "grounded_response")
    command.upgrade(config, "head")
    verify_schema(engine)
    engine.dispose()
