from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from agentic_company.conversation_runs import ConversationRunLinkError, link_queued_run
from agentic_company.db import ModelBudgetRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.model_runs import prepare_model_run
from agentic_company.oidc import SecuritySettings
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup


def test_private_turn_links_once_to_reserved_run_without_dispatch(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'linked.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, _, _ = setup(client)
        base = f"/api/workspaces/{wid}/conversations"
        conv = client.post(base, json={"request_id": str(uuid4()), "title": "Private", "agent_id": agent}).json()
        message = client.post(f"{base}/{conv['id']}/messages", json={
            "request_id": str(uuid4()), "content": "First question"}).json()
        key = str(uuid4())
        turns = f"{base}/{conv['id']}/turns"
        turn = client.post(turns, json={"request_id": key, "message_id": message["id"]}).json()
        assert turn["state"] == "blocked" and turn["run_id"] is None
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run_id = prepare_model_run(session, wid, key, agent, 30).id
        with factory.begin() as session:
            linked = link_queued_run(session, SecuritySettings(), "local-operator", wid,
                                     conv["id"], turn["id"], run_id)
            assert linked.run_id == run_id and linked.state == "queued"
        with factory.begin() as session:
            assert link_queued_run(session, SecuritySettings(), "local-operator", wid,
                                   conv["id"], turn["id"], run_id).id == turn["id"]
            with pytest.raises(ConversationRunLinkError, match="TURN_NOT_FOUND"):
                link_queued_run(session, SecuritySettings(), "local-operator", str(uuid4()),
                                conv["id"], turn["id"], run_id)
        response = client.get(turns).json()["items"][0]
        assert response["state"] == "queued" and response["run_id"] == run_id
        assert response["response_available"] is False
        with factory() as session:
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 30
        engine.dispose()


def test_link_rejects_wrong_actor_and_unreserved_or_mismatched_run(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'rejected.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, _, _ = setup(client)
        base = f"/api/workspaces/{wid}/conversations"
        conv = client.post(base, json={"request_id": str(uuid4()), "title": "Private", "agent_id": agent}).json()
        message = client.post(f"{base}/{conv['id']}/messages", json={
            "request_id": str(uuid4()), "content": "Private data"}).json()
        key = str(uuid4())
        turn = client.post(f"{base}/{conv['id']}/turns", json={
            "request_id": key, "message_id": message["id"]}).json()
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            wrong_key_run = prepare_model_run(session, wid, str(uuid4()), agent, 30).id
        with factory.begin() as session:
            with pytest.raises(Exception, match="MEMBERSHIP_REQUIRED"):
                link_queued_run(session, SecuritySettings(), "another-actor", wid,
                                conv["id"], turn["id"], wrong_key_run)
        with factory.begin() as session:
            with pytest.raises(ConversationRunLinkError, match="RUN_NOT_ELIGIBLE"):
                link_queued_run(session, SecuritySettings(), "local-operator", wid,
                                conv["id"], turn["id"], wrong_key_run)
        assert client.get(f"{base}/{conv['id']}/turns").json()["items"][0]["state"] == "blocked"
        engine.dispose()


def test_run_link_migration_keeps_old_turns_and_refuses_data_loss(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "manual_task_progress")
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO conversation_turns (id, workspace_id, conversation_id, message_id, request_key, state, blocked_reason, created_at) VALUES ('turn','w','c','m','r','blocked','MODEL_EXECUTION_UNAVAILABLE',CURRENT_TIMESTAMP)"))
    # This fixture deliberately contains an orphan. Test only the historical
    # linkage migration; the later scope migration must reject that orphan.
    command.upgrade(config, "conversation_run_link")
    with engine.connect() as connection:
        assert connection.execute(text("SELECT run_id FROM conversation_turns WHERE id='turn'")).scalar_one() is None
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO model_runs (id,workspace_id,request_key,agent_id,budget_microusd,config_snapshot_json,state,version,created_at) VALUES ('run','w','r','a',1,'{}','queued',1,CURRENT_TIMESTAMP)"))
        connection.execute(text("UPDATE conversation_turns SET run_id='run' WHERE id='turn'"))
    with pytest.raises(RuntimeError, match="linked to runs"):
        command.downgrade(config, "manual_task_progress")
    engine.dispose()
