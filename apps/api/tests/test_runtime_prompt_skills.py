"""Use scoped Skills through API admission, Worker dispatch and run inspection."""
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.main import create_app
from test_chat_dispatch import result
from test_chat_execution_path import start_body
from test_mission_plan_model import configure, confirmation_for
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_skills import MANIFEST, activate, evaluate, propose


def configure_skills(client, root, agent):
    skills = root + "/skills"
    revisions = {}
    for scope in ("consultation", "conversation", "planning"):
        response = propose(client, skills, {**MANIFEST, "slug": f"guidance-{scope}", "scope": scope,
            "instructions": f"Use the dedicated guidance for {scope} and keep the reply short."})
        assert response.is_success, response.text
        revision = response.json()
        assert evaluate(client, skills, revision).is_success
        assert activate(client, skills, revision).is_success
        revisions[scope] = revision
    response = client.put(f"{root}/organization/agents/{agent}", json={
        "expected_version": 1, "role": "Tester", "skills": [item["slug"] for item in revisions.values()]})
    assert response.is_success, response.text
    return revisions


@pytest.mark.parametrize("deactivate", [False, True])
def test_chat_skill_is_in_scope_and_pinned_before_dispatch(tmp_path, master_key, deactivate):
    url = f"sqlite:///{tmp_path / 'prompt-skills.db'}"
    with TestClient(create_app(url)) as client:
        root, agent, model, _ = configure(client)
        revisions = configure_skills(client, root, agent)
        conv, turns, turn, _ = prepared_turn(client, root.rsplit("/", 1)[-1], agent)
        quote = client.get(f"{root}/conversations/{conv['id']}/readiness").json()
        prefix = f"{turns}/{turn['id']}"
        admitted = client.post(prefix + "/start", json=start_body(quote))
        assert admitted.is_success, admitted.text
        inspection = client.get(prefix + "/run").json()
        pin, = inspection["prompt_skills"]["revisions"]
        revision = revisions["conversation"]
        assert pin["revision_id"] == revision["id"] and pin["content_sha256"] == revision["content_sha256"]
        assert "instructions" not in pin
        if deactivate:
            assert client.post(f"{root}/skills/{revision['slug']}/deactivate",
                json={"expected_generation": 1, "confirm": True}).is_success
        sent = []

        def send(_url, _key, payload, **_):
            sent.append(payload["messages"])
            return result(model["model_id"])

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once()
            inspection = client.get(prefix + "/run").json()
            if deactivate:
                assert sent == []
                assert inspection["state"] == "cancelled"
                assert inspection["blocked_reason"] == "RUN_PROMPT_SKILLS_CHANGED"
                assert inspection["reservation"]["actual_microusd"] == 0
            else:
                guidance = sent[0][0]
                assert guidance["role"] == "system"
                assert revision["manifest"]["instructions"] in guidance["content"]
                assert revisions["planning"]["manifest"]["instructions"] not in guidance["content"]
                assert revisions["consultation"]["manifest"]["instructions"] not in guidance["content"]
                assert inspection["state"] == "completed"
        finally:
            worker.engine.dispose()


def test_mission_planning_selects_its_own_skill_scope(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'plan-skills.db'}"
    with TestClient(create_app(url)) as client:
        root, agent, model, mission = configure(client)
        revisions = configure_skills(client, root, agent)
        assert client.post(mission + "/plan", json=confirmation_for(client, mission, agent)).is_success
        sent = []

        def send(_url, _key, payload, **_):
            sent.append(payload["messages"])
            return result(model["model_id"])

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once()
            guidance = sent[0][0]["content"]
            assert revisions["planning"]["manifest"]["instructions"] in guidance
            assert revisions["conversation"]["manifest"]["instructions"] not in guidance
        finally:
            worker.engine.dispose()
