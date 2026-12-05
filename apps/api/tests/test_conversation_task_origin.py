"""A reviewed Task keeps a private, settled reply origin without copying it automatically."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import MissionTaskRow, make_session_factory
from agentic_company.main import create_app
from test_chat_dispatch import result
from test_chat_execution_path import configure, configure_dispatch, start_body
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_model_runs import setup
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def task_body():
    return {"request_id": str(uuid4()), "title": "Review the recommended change",
            "expected_result": "A reviewed decision is recorded", "owner_agent_id": None,
            "assign_to_self": True, "priority": "normal", "due_on": None,
            "confirm_workspace_visibility": True}


def test_only_settled_owned_reply_can_create_idempotent_sourced_task(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'task-origin.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        configure_dispatch(client, wid, provider, model)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        route = f"{turns}/{turn['id']}/task"
        body = task_body()
        assert client.post(route, json=body).status_code == 409
        assert client.post(route, json={**body, "confirm_workspace_visibility": False}).status_code == 422
        assert client.post(route.replace(wid, str(uuid4())), json=body).status_code == 404

        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        assert client.post(f"{turns}/{turn['id']}/start", json=start_body(readiness)).status_code == 202
        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"),
            send=lambda *args, **kwargs: result(model["model_id"]))
        try:
            assert worker.run_once()
            saved = client.post(route, json=body)
            assert saved.status_code == 201, saved.text
            task = saved.json()
            assert task["owner_type"] == "human" and task["owner_is_current_user"]
            assert task["state"] == "pending" and task["execution_available"] is False
            assert client.post(route, json=body).json()["id"] == task["id"]
            assert client.post(route, json={**body, "request_id":str(uuid4())}).json()["id"] == task["id"]
            assert client.get(turns).json()["items"][0]["saved_task_id"] == task["id"]
            assert client.post(route, json={**body, "title": "A different title"}).status_code == 409
            manual_body = {key: value for key, value in body.items() if key != "confirm_workspace_visibility"}
            assert client.post(f"/api/workspaces/{wid}/manual-tasks", json=manual_body).status_code == 409
            detail = client.get(f"/api/workspaces/{wid}/manual-tasks/{task['id']}").json()
            assert detail["origin_kind"] == "conversation_response"
            assert detail["origin_conversation_id"] == conv["id"]
            assert detail["origin_turn_id"] == turn["id"]
            with worker.factory() as session:
                row = session.get(MissionTaskRow, task["id"])
                assert row.origin_turn_id == turn["id"]
                assert row.origin_response_sha256 == hashlib.sha256(b"A recorded answer").hexdigest()
            with ThreadPoolExecutor(max_workers=4) as executor:
                requests = [{**body, "title":"Review another change", "request_id":str(uuid4())} for _ in range(4)]
                saved_again = list(executor.map(lambda draft: client.post(route, json=draft), requests))
            assert all(response.status_code == 201 for response in saved_again)
            other_ids = {response.json()["id"] for response in saved_again}
            assert len(other_ids) == 1 and task["id"] not in other_ids
            assert client.get(turns).json()["items"][0]["saved_task_id"] in other_ids
        finally:
            worker.engine.dispose()


def test_source_must_match_the_conversation_path(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'task-scope.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        configure(client, wid, provider, model)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        other, _, _, _ = prepared_turn(client, wid, agent)
        body = task_body()
        wrong = f"/api/workspaces/{wid}/conversations/{other['id']}/turns/{turn['id']}/task"
        assert client.post(wrong, json=body).status_code == 404
        engine, factory = make_session_factory(url)
        with factory() as session:
            assert session.query(MissionTaskRow).count() == 0
        engine.dispose()


def test_private_origin_is_hidden_from_other_workspace_members(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    admin = {"Authorization": "Bearer " + token("admin")}
    base = f"/api/workspaces/{wid}/conversations"
    conversation = client.post(base, headers=admin, json={
        "request_id": str(uuid4()), "title": "Private", "agent_id": None}).json()
    messages = base + f"/{conversation['id']}/messages"
    message = client.post(messages, headers=admin, json={
        "request_id": str(uuid4()), "content": "Private text"}).json()
    turns = base + f"/{conversation['id']}/turns"
    turn = client.post(turns, headers=admin, json={
        "request_id": str(uuid4()), "message_id": message["id"]}).json()
    grant(client, token, wid, "editor", "editor")
    editor = {"Authorization": "Bearer " + token("editor")}
    route = turns + f"/{turn['id']}/task"
    assert client.post(route, headers=editor, json=task_body()).status_code == 404
    assert client.post(route, json=task_body()).status_code == 401

    with app.state.security.factory.begin() as session:
        row = MissionTaskRow(workspace_id=wid, mission_id=None, plan_sha256=None,
            request_key=str(uuid4()), request_sha256="a" * 64,
            task_key="manual-" + uuid4().hex, title="Reviewed private proposal",
            expected_result="A public decision is recorded", origin_turn_id=turn["id"],
            origin_response_sha256="b" * 64)
        session.add(row)
        session.flush()
        task_id = row.id
    detail = f"/api/workspaces/{wid}/manual-tasks/{task_id}"
    visible = client.get(detail, headers=editor).json()
    assert visible["origin_kind"] == "conversation_response"
    assert "origin_conversation_id" not in visible and "origin_turn_id" not in visible
    own = client.get(detail, headers=admin).json()
    assert own["origin_conversation_id"] == conversation["id"]
    assert own["origin_turn_id"] == turn["id"]
