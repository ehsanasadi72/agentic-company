"""Verify explicit preset admission and model identity from quote to settlement."""
import json
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from agentic_company.chat_admission import admission_for_agent
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.db import ConversationTurnRow, ModelBudgetRow, ModelRunRow
from agentic_company.main import create_app
from agentic_company.model_runs import ModelRunError
from agentic_company.oidc import SecuritySettings
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_model_profiles import profile
from test_model_run_results import prepared_turn
from test_model_runs import setup
from test_task_document_returns import worker_sessions


@pytest.fixture
def preset_workspace(tmp_path, monkeypatch, master_key):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    url = api_url or f"sqlite:///{tmp_path / 'presets.db'}"
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    app = create_app(url)
    with TestClient(app) as client, worker_sessions(url, api_url) as (_, models):
        wid, agent, connections, provider, default = setup(client)
        profiles = f"{connections}/{provider['id']}/models"
        created = client.post(profiles, json={**profile(), "model_id": "cx/economy-fixture",
            "tool_calling_enabled": False, "image_input_enabled": False,
            "structured_output_enabled": False})
        assert created.status_code == 201, created.text
        economy = created.json()
        presets = f"{connections}/agent-bindings/{agent}/presets"
        yield client, app.state.security.factory, models, wid, agent, profiles, presets, economy, default


def configure_preset(client, route, model, *, version=0, enabled=True):
    return client.put(route, json={"expected_version": version, "model_profile_id": model["id"],
        "expected_model_version": 1, "expected_connection_version": 1, "enabled": enabled})


def capacity(client, model_route):
    response = client.put(model_route + "/capacity", json={"expected_revision": 0,
        "expected_connection_version": 1, "expected_model_version": 1, "context_tokens": 4096,
        "output_tokens": 128, "source_kind": "operator_contract"})
    assert response.status_code == 200, response.text


def pricing(client, model_route):
    response = client.put(model_route + "/pricing", json={"expected_revision": 0,
        "expected_connection_version": 1, "expected_model_version": 1,
        "input_microusd_per_million": 1000, "output_microusd_per_million": 1000})
    assert response.status_code == 200, response.text


def test_preset_readiness_explains_missing_disabled_and_incompatible_profiles(preset_workspace):
    client, factory, _, wid, agent, profiles, presets, economy, default = preset_workspace
    conv, turns, _, _ = prepared_turn(client, wid, agent)
    readiness = turns.removesuffix("/turns") + "/readiness"

    def check(code, preset="economy"):
        response = client.get(readiness, params={"model_preset": preset})
        assert response.status_code == 200, response.text
        assert response.json()["ready"] is False
        assert response.json()["setup_blocker"] == code, response.text

    assert conv["agent_id"] == agent
    check("MODEL_PRESET_NOT_CONFIGURED")
    for capability in ("vision", "tool_use", "structured_output"):
        denied = configure_preset(client, f"{presets}/{capability}", economy)
        assert denied.status_code == 422 and "capabilities" in denied.text, denied.text
    selected = configure_preset(client, presets + "/economy", economy)
    assert selected.status_code == 200 and selected.json()["version"] == 1, selected.text
    with factory() as session:
        for arguments, reason in [
            ({"tool_grant_id": str(uuid4())}, "MODEL_TOOLS_UNSUPPORTED"),
            ({"requires_vision": True}, "MODEL_VISION_UNSUPPORTED"),
            ({"requires_structured_output": True}, "MODEL_STRUCTURED_OUTPUT_UNSUPPORTED"),
        ]:
            with pytest.raises(ModelRunError, match=reason):
                admission_for_agent(session, wid, agent, model_preset="economy", **arguments)

    model_route = f"{profiles}/{economy['id']}"
    check("CAPACITY_NOT_CONFIGURED")
    capacity(client, model_route)
    check("PRICE_NOT_CONFIGURED")
    pricing(client, model_route)
    assert client.get(readiness, params={"model_preset": "economy"}).json()["ready"] is True

    other = client.post("/api/workspaces", json={"name": "Unrelated preset fixture", "blueprint_id": "blank"})
    assert other.status_code == 201, other.text
    other_id = other.json()["id"]
    outsider = client.post(f"/api/workspaces/{other_id}/organization/agents",
        json={"name": "Separate agent", "role": "Tester"})
    assert outsider.status_code == 201, outsider.text
    assert configure_preset(client, presets.replace(agent, outsider.json()["id"]) + "/economy", economy).status_code == 404

    disabled = configure_preset(client, presets + "/economy", economy, version=1, enabled=False)
    assert disabled.status_code == 200, disabled.text
    check("MODEL_PRESET_DISABLED")
    disabled = client.post(f"{profiles}/{default['id']}/disable", json={
        "expected_version": 1, "expected_connection_version": 1})
    assert disabled.status_code == 200, disabled.text
    check("MODEL_DISABLED", "default")
    assert configure_preset(client, presets + "/economy", default, version=2).status_code == 409


@pytest.mark.parametrize("case", ["changed_mapping", "wrong_reported_identity"])
def test_admitted_preset_keeps_one_model_and_preserves_ambiguous_usage(preset_workspace, case):
    client, factory, models, wid, agent, profiles, presets, economy, default = preset_workspace
    economy_route = f"{profiles}/{economy['id']}"
    capacity(client, economy_route)
    pricing(client, economy_route)
    assert configure_preset(client, presets + "/economy", economy).status_code == 200
    _, turns, turn, _ = prepared_turn(client, wid, agent)
    readiness = client.get(turns.removesuffix("/turns") + "/readiness",
        params={"turn_id": turn["id"], "model_preset": "economy", "output_tokens": 128}).json()
    assert readiness["ready"] and readiness["model_preset_version"] == 1, readiness
    path = f"{turns}/{turn['id']}/start"
    amount = readiness["max_reservation_microusd"]
    pins = {"expected_capacity_revision": readiness["capacity_revision"],
        "expected_price_revision": readiness["price_revision"], "model_preset": "economy",
        "expected_model_preset_version": 1, "output_tokens": 128}
    assert client.post(path, json={**pins, "confirm_max_reservation_microcredits": amount}).status_code == 409
    assert client.post(path, json={**pins, "expected_model_preset_version": 2,
        "confirm_max_reservation_microusd": amount}).status_code == 409
    with factory() as session:
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
    started = client.post(path, json={**pins, "confirm_max_reservation_microusd": amount})
    assert started.status_code == 202, started.text
    run_id = started.json()["run_id"]
    calls = []

    def send(_url, _key, payload, **_kwargs):
        calls.append(payload["model"])
        if case == "changed_mapping":
            changed = configure_preset(client, presets + "/economy", default, version=1)
            assert changed.status_code == 200 and changed.json()["version"] == 2, changed.text
        return answer(default["model_id"] if case == "wrong_reported_identity" else economy["model_id"])

    dispatched = dispatch_reserved_chat_run(models, SecuritySettings(), wid, run_id, send=send)
    wrong = case == "wrong_reported_identity"
    assert dispatched.state == ("unknown" if wrong else "completed"), dispatched
    assert dispatch_reserved_chat_run(models, SecuritySettings(), wid, run_id, send=send).state == "not_claimed"
    assert calls == [economy["model_id"]]
    with factory() as session:
        run = session.get(ModelRunRow, run_id)
        snapshot = json.loads(run.config_snapshot_json)
        assert snapshot["profile_id"] == economy["id"] and snapshot["selection_preset_version"] == 1
        response = session.get(ConversationTurnRow, turn["id"])
        assert response.response_text == (None if wrong else "A recorded answer")
        assert session.get(ModelBudgetRow, wid).reserved_microusd == (amount if wrong else 0)
