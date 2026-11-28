"""Source policy is enforced at selection, admission, send and history boundaries."""
import json
import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ModelRunRow
from agentic_company.main import create_app
from test_chat_dispatch import result
from test_chat_transcript import add_message_turn
from test_knowledge_sources import source
from test_model_connections import master_key  # noqa: F401
from test_project_execution import enroll, thread
from test_provider_results import tool_response
from test_run_references import configured
from test_security import grant, secured, signing_key, workspace  # noqa: F401
from test_tool_grants import grant_body


def knowledge_claim(hit):
    return {key: hit[key] for key in ("source_id", "revision", "content_sha256", "start", "end", "quote")}


def test_only_workspace_admin_can_manage_agent_knowledge_policy(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, "editor", "editor")
    admin = {"Authorization": "Bearer " + token()}
    editor = {"Authorization": "Bearer " + token("editor")}
    base = f"/api/workspaces/{wid}/organization/agents"
    agent = client.post(base, headers=admin, json={"name": "Catalog reader", "role": "Catalog specialist"})
    assert agent.status_code == 201, agent.text
    policy = f"{base}/{agent.json()['id']}/knowledge-policy"
    assert client.get(policy, headers=editor).status_code == 403
    payload = {"source_ids": [], "expected_revision": 0}
    assert client.put(policy, headers=editor, json=payload).status_code == 403
    assert client.put(policy, headers=admin, json=payload).status_code == 200


@pytest.mark.parametrize("case", ["complete", "revoke_queued", "revoke_during_send"])
def test_project_references_share_search_suggestion_and_replay_policy(tmp_path, master_key, monkeypatch, case):
    api_url, worker_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL"), os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")
    url = api_url or f"sqlite:///{tmp_path / 'agent-policy.db'}"
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        projects = [enroll(client, root, name)[0] for name in ("Approved project", "Other project")]
        policy = f"{root}/organization/agents/{agent}/knowledge-policy"
        ids = {}
        for title, visibility in (("Approved", "workspace"), ("Wrong scope", "workspace"), ("Private", "private")):
            created = client.post(root + "/knowledge/sources", json=source(title, f"SKU-42 {title} record", visibility))
            assert created.status_code == 201, created.text
            ids[title] = created.json()["id"]

        assert client.get(policy).json() == {"revision": 0, "policy": None}
        denied = client.put(policy, json={"source_ids": [ids["Private"]], "expected_revision": 0})
        assert denied.status_code == 404, denied.text
        saved = client.put(policy, json={"source_ids": [ids["Approved"]], "expected_revision": 0})
        assert saved.status_code == 200, saved.text
        project_policy = policy + "?project_id=" + projects[0]
        rule = {"source_ids": [ids["Approved"], ids["Wrong scope"]], "suggest_references": True, "expected_revision": 1}
        assert client.put(project_policy, json=rule).status_code == 200
        assert client.put(project_policy, json=rule).status_code == 409

        def fixture_thread(project):
            created = client.post(root + "/conversations", json={"request_id": str(uuid4()), "title": "Catalog fixture",
                "agent_id": agent, "project_id": project})
            assert created.status_code == 201, created.text
            cid = created.json()["id"]
            _, turn, _ = add_message_turn(client, wid, cid, "SKU-42")
            return f"{root}/conversations/{cid}", cid, turn["id"]

        path, cid, tid = fixture_thread(projects[0])
        other, _, _ = fixture_thread(projects[1])
        assert client.get(other + "/knowledge/search", params={"q": "SKU-42"}).json() == {"items": []}
        hits = client.get(path + "/knowledge/search", params={"q": "SKU-42"}).json()["items"]
        assert [item["source_id"] for item in hits] == [ids["Approved"]]
        ready = client.get(path + "/readiness", params={"turn_id": tid}).json()
        suggested = ready["suggested_knowledge"]
        assert len(suggested) == 1 and suggested[0]["quote"] == "SKU-42 Approved record"
        claims = {"knowledge": [knowledge_claim(suggested[0])], "memory": []}
        assert client.post(path + "/knowledge/preview", json=claims).status_code == 200
        assert client.post(other + "/knowledge/preview", json=claims).status_code == 409
        outside = client.get(root + "/knowledge/search", params={"q": "Wrong scope"}).json()["items"][0]
        start_body = {"expected_price_revision": ready["price_revision"], "expected_capacity_revision": ready["capacity_revision"],
            "expected_context_sha256": ready["context_sha256"],
            "confirm_max_reservation_microusd": ready["max_reservation_microusd"], "confirm_reference_send": True}
        denied = client.post(path + f"/turns/{tid}/start", json={
            **start_body, "selected_references": {"knowledge": [knowledge_claim(outside)]}})
        assert denied.status_code == 409, denied.text
        started = client.post(path + f"/turns/{tid}/start", json={**start_body, "selected_references": claims})
        assert started.status_code == 202, started.text
        run_id = started.json()["run_id"]

        def narrow():
            response = client.put(project_policy, json={"source_ids": [], "expected_revision": 2})
            assert response.status_code == 200 and response.json()["policy"]["source_ids"] == []

        if case == "revoke_queued":
            narrow()
        calls = []

        def send(_url, _secret, payload, **_kwargs):
            frame = json.dumps(payload["messages"])
            assert "SKU-42 Approved record" in frame and "SKU-42 Wrong scope record" not in frame
            calls.append(1)
            if case == "revoke_during_send":
                narrow()
            response = result(model["model_id"])
            response["choices"][0]["message"]["content"] = '{"state":"answered","answer":"Found it","citations":[1]}'
            return response

        if worker_url:
            monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_model_worker")
        worker = ChatModelWorker(worker_url or url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once()
            assert calls == ([] if case == "revoke_queued" else [1])
            with worker.factory() as session:
                assert session.get(ModelRunRow, run_id).state == ("cancelled" if case == "revoke_queued" else "completed")
            recorded = client.get(path + "/turns").json()["items"][0]
            assert recorded["response_available"] == (case == "complete")
            if case == "complete":
                assert recorded["grounding_state"] == "cited"
                narrow()
                _, followup, _ = add_message_turn(client, wid, cid, "SKU-42 again")
                revised = client.get(path + "/readiness", params={"turn_id": followup["id"]}).json()
                assert revised["omitted_prior_replies"] == 1
                assert "suggested_knowledge" not in revised
        finally:
            worker.engine.dispose()


def test_workspace_tool_grant_cannot_override_saved_knowledge_policy(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'scoped-grant.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        label = "Approved policy"
        keep = client.post(root + "/knowledge/sources", json=source(label, "private catalog approved", "workspace")).json()["id"]
        client.post(root + "/knowledge/sources", json=source("Excluded", "private catalog excluded", "workspace"))
        agent_base = f"{root}/organization/agents/{agent}"
        assert client.put(agent_base + "/knowledge-policy", json={"source_ids": [keep], "expected_revision": 0}).status_code == 200
        legacy = client.post(agent_base + "/tool-grants", json=grant_body(calls=1)).json()["id"]
        path, tid, _ = thread(client, root, agent)
        ready = client.get(path + "/readiness", params={"tool_grant_id": legacy}).json()
        assert client.post(path + f"/turns/{tid}/start", json={"expected_price_revision": ready["price_revision"],
            "expected_capacity_revision": ready["capacity_revision"],
            "confirm_max_reservation_microusd": ready["max_reservation_microusd"],
            "tool_grant_id": legacy, "confirm_workspace_read": True}).status_code == 202
        reads = []

        def send(_url, _secret, payload, **_kwargs):
            if payload["tool_choice"] == "auto":
                request = tool_response()
                request["model"] = model["model_id"]
                return request
            reads.extend(json.loads(payload["messages"][-1]["content"])["hits"])
            return result(model["model_id"])

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once()
            assert [hit["source_id"] for hit in reads] == [keep]
        finally:
            worker.engine.dispose()
