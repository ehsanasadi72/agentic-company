"""Explicit API admission and a synthetic one-shot Worker, with no paid calls."""
import logging
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.chat_run_preparation import claim_linked_chat_dispatch
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ModelBudgetRow, ModelRunRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.provider_egress import ProviderEgressError
from test_chat_dispatch import CONTRACT_MESSAGE, CONTEXT_TOKENS, OUTPUT_TOKENS, RESERVATION, result
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn, price
from test_model_runs import setup


def configure(client, wid, provider, model, *, context_tokens=20):
    price(client, wid, provider, model, 0, 1_000_000)
    route = f"/api/workspaces/{wid}/model-connections/{provider['id']}/models/{model['id']}/capacity"
    saved = client.put(route, json={"expected_revision": 0, "expected_connection_version": 1,
        "expected_model_version": 1, "context_tokens": context_tokens, "output_tokens": 10,
        "source_kind": "operator_contract"})
    assert saved.status_code == 200, saved.text
    return route


def configure_dispatch(client, wid, provider, model):
    """Admit the current native prompt and reserve the declared test capacity."""
    configure(client, wid, provider, model, context_tokens=CONTEXT_TOKENS * 2)
    assert client.put(f"/api/workspaces/{wid}/model-connections/budget-policy/current", json={
        "expected_version": 1, "limit_microusd": 100000,
    }).is_success


def start_body(readiness):
    return {"expected_capacity_revision": readiness["capacity_revision"],
            "expected_price_revision": readiness["price_revision"],
            "confirm_max_reservation_microusd": readiness["max_reservation_microusd"]}


@pytest.mark.parametrize("outcome", ["completed", "unknown", "cancelled"])
def test_credit_run_keeps_usd_separate_through_settlement(tmp_path, master_key, outcome, caplog, monkeypatch):
    url = f"sqlite:///{tmp_path / 'credit-chat.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, connections, provider, model = setup(client)
        configure(client, wid, provider, model, context_tokens=CONTEXT_TOKENS)
        reservation = CONTEXT_TOKENS * 5 + OUTPUT_TOKENS * 30
        policy = connections + "/budget-policy/current"
        pricing = f"{connections}/{provider['id']}/models/{model['id']}/pricing"
        rates = {"expected_revision": 1, "expected_connection_version": 1, "expected_model_version": 1,
                 "input_microcredits_per_million": 5_000_000, "output_microcredits_per_million": 30_000_000}
        assert client.put(pricing, json={**rates, "input_microusd_per_million": 5}).status_code == 422
        assert client.put(pricing, json=rates).json()["currency"] == "codex_credit"
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness"
        assert client.get(readiness).json()["ready"] is False
        assert client.put(policy, json={"expected_version": 1, "limit_microcredits": reservation}).json()["limit_microcredits"] == reservation
        quote = client.get(readiness).json()
        assert quote["ready"] and quote["max_reservation_microcredits"] == reservation
        assert "max_reservation_microusd" not in quote
        request = {"expected_capacity_revision": 1, "expected_price_revision": 2}
        prefix = f"{turns}/{turn['id']}"
        assert client.post(prefix + "/start", json={**request, "confirm_max_reservation_microusd": reservation}).status_code == 409
        started = client.post(prefix + "/start", json={**request, "confirm_max_reservation_microcredits": reservation})
        assert started.status_code == 202, started.text

        def send(*args, **kwargs):
            if outcome == "unknown":
                raise ProviderEgressError("PROVIDER_REJECTED", outcome_unknown=True, http_status=503)
            if outcome == "cancelled":
                pytest.fail("A cancelled run must never dispatch")
            return result(model["model_id"])

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            if outcome == "cancelled":
                assert client.post(prefix + "/run/cancel").status_code == 200
            monkeypatch.setattr(logging.getLogger("agentic_company.chat_model_worker"), "disabled", False)
            with caplog.at_level("INFO", logger="agentic_company.chat_model_worker"):
                assert worker.run_once() is (outcome != "cancelled")
            inspection = client.get(prefix + "/run").json()
            assert inspection["state"] == outcome
            assert inspection["reservation"]["currency"] == "codex_credit"
            assert inspection["reservation"]["reserved_microcredits"] == reservation
            if outcome == "unknown":
                assert "state unknown reason PROVIDER_REJECTED HTTP 503" in caplog.text
                unknown = client.get(f"/api/workspaces/{wid}/model-runs/unknown").json()["items"][0]
                assert unknown["reserved_microcredits"] == reservation
                closed = client.post(f"/api/workspaces/{wid}/model-runs/{unknown['run_id']}/close-unknown", json={
                    "request_id": str(uuid4()), "expected_run_version": unknown["run_version"],
                    "confirm_charge_full_reservation": True})
                assert closed.status_code == 200, closed.text
                assert closed.json()["charged_microcredits"] == reservation
            dollar = client.get(policy).json()
            credits = client.get(policy, params={"currency": "codex_credit"}).json()
            assert dollar["limit_microusd"] == 100 and dollar["reserved_microusd"] == dollar["spent_microusd"] == 0
            assert credits["reserved_microcredits"] == 0
            assert credits["spent_microcredits"] == {"completed": 110, "unknown": reservation, "cancelled": 0}[outcome]
            assert worker.run_once() is False
        finally:
            worker.engine.dispose()


def test_two_turn_api_to_worker_flow_is_durable_and_never_resends(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'chat-path.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        configure(client, wid, provider, model, context_tokens=CONTEXT_TOKENS)
        assert client.put(f"/api/workspaces/{wid}/model-connections/budget-policy/current", json={
            "expected_version": 1, "limit_microusd": 10000,
        }).is_success
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        base = f"/api/workspaces/{wid}/conversations/{conv['id']}"
        readiness = client.get(base + "/readiness").json()
        assert readiness["ready"] is True and readiness["token_bound_verified"] is False
        assert readiness["max_reservation_microusd"] == RESERVATION
        first = client.post(f"{turns}/{turn['id']}/start", json=start_body(readiness))
        assert first.status_code == 202 and first.json()["state"] == "queued"
        sends = []

        def send(base_url, api_key, payload, *, timeout_seconds):
            sends.append(payload["messages"])
            return result(model["model_id"])

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() is True
            assert client.get(turns).json()["items"][0]["response_text"] == "A recorded answer"
            message = client.post(base + "/messages", json={
                "request_id": str(uuid4()), "content": "And why?"}).json()
            second_turn = client.post(turns, json={
                "request_id": str(uuid4()), "message_id": message["id"]}).json()
            second = client.post(f"{turns}/{second_turn['id']}/start", json=start_body(
                client.get(base + "/readiness").json()))
            assert second.status_code == 202 and second.json()["state"] == "queued"
            assert worker.run_once() is True
            assert len(sends) == 2 and sends[1] == [
                CONTRACT_MESSAGE,
                {"role": "user", "content": "Explain this briefly"},
                {"role": "assistant", "content": "A recorded answer"},
                {"role": "user", "content": "And why?"}]
            repeated = client.post(f"{turns}/{second_turn['id']}/start", json=start_body(readiness))
            assert repeated.status_code == 202 and repeated.json()["state"] == "completed"
            assert worker.run_once() is False and len(sends) == 2
            _, factory = make_session_factory(url)
            with factory() as session:
                budget = session.get(ModelBudgetRow, wid)
                assert budget.reserved_microusd == 0 and budget.spent_microusd == 14
        finally:
            worker.engine.dispose()


def test_changed_quote_does_not_create_a_run(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'stale-quote.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        configure(client, wid, provider, model)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        body = start_body(readiness)
        body["confirm_max_reservation_microusd"] += 1
        assert client.post(f"{turns}/{turn['id']}/start", json=body).status_code == 409
        engine, factory = make_session_factory(url)
        with factory() as session:
            assert session.query(ModelRunRow).count() == 0
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        engine.dispose()


def test_explicit_output_limit_uses_its_own_quote_and_dispatch_bound(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'output-limit.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, registry, provider, model = setup(client)
        capacity = configure(client, wid, provider, model)
        assert client.put(registry + "/budget-policy/current", json={"expected_version":1,"limit_microusd":6000}).status_code == 200
        assert client.put(capacity, json={"expected_revision":1,"expected_connection_version":1,
            "expected_model_version":1,"context_tokens":4096,"output_tokens":1500,"source_kind":"operator_contract"}).status_code == 200
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        checks = f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness"
        start = f"{turns}/{turn['id']}/start"
        default = client.get(checks).json()
        assert default["output_tokens"] == 256 and default["max_reservation_microusd"] == 4096 + 256
        assert client.get(checks, params={"output_tokens":1501}).json()["ready"] is False
        assert client.get(checks, params={"output_tokens":2049}).status_code == 422
        quote = client.get(checks, params={"output_tokens":1200}).json()
        assert quote["output_tokens"] == 1200 and quote["max_reservation_microusd"] == 4096 + 1200
        assert client.post(start, json={**start_body(default),"output_tokens":1200}).status_code == 409
        started = client.post(start, json={**start_body(quote),"output_tokens":1200})
        assert started.status_code == 202, started.text

        def send(_base, _key, payload, **_kwargs):
            assert payload["max_completion_tokens"] == 1200
            return result(model["model_id"], output_tokens=800)

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once()
            assert client.get(turns).json()["items"][0]["state"] == "completed"
            assert client.get(start.rsplit('/', 1)[0] + "/run").json()["reservation"]["actual_microusd"] == 804
        finally:
            worker.engine.dispose()


def test_policy_change_before_claim_blocks_without_sending(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'capacity-change.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        capacity_route = configure(client, wid, provider, model)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        assert client.post(f"{turns}/{turn['id']}/start", json=start_body(readiness)).status_code == 202
        changed = client.put(capacity_route, json={"expected_revision": 1,
            "expected_connection_version": 1, "expected_model_version": 1,
            "context_tokens": 18, "output_tokens": 8, "source_kind": "operator_contract"})
        assert changed.status_code == 200
        sends = []

        def send(*args, **kwargs):
            sends.append(1)
            return result(model["model_id"])

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() is True and sends == []
            visible = client.get(turns).json()["items"][0]
            assert visible["state"] == "blocked" and visible["response_available"] is False
            with worker.factory() as session:
                assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        finally:
            worker.engine.dispose()


def test_price_change_before_claim_releases_reservation_without_sending(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'price-change.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        configure(client, wid, provider, model)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        assert client.post(f"{turns}/{turn['id']}/start", json=start_body(readiness)).status_code == 202
        price(client, wid, provider, model, 1, 2_000_000)
        sends = []
        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"),
                                 send=lambda *args, **kwargs: sends.append(1))
        try:
            assert worker.run_once() is True and sends == []
            assert client.get(turns).json()["items"][0]["state"] == "blocked"
            with worker.factory() as session:
                budget = session.get(ModelBudgetRow, wid)
                assert budget.reserved_microusd == 0 and budget.spent_microusd == 0
        finally:
            worker.engine.dispose()


@pytest.mark.parametrize("send_started", [False, True])
def test_interrupted_claim_recovers_at_the_send_fence_without_replay(tmp_path, master_key, send_started):
    from agentic_company.model_run_calls import start_model_call
    url = f"sqlite:///{tmp_path / 'interrupted.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        configure(client, wid, provider, model)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        started = client.post(f"{turns}/{turn['id']}/start", json=start_body(readiness))
        assert started.status_code == 202
        sends = []
        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"),
                                 send=lambda *args, **kwargs: sends.append(1))
        try:
            with worker.factory.begin() as session:
                claimed, _, _ = claim_linked_chat_dispatch(session, worker.authority, wid,
                                                            started.json()["run_id"])
                assert claimed is True
                if send_started:
                    start_model_call(session, wid, started.json()["run_id"], 1)
            assert worker.recover_interrupted() == 1
            assert worker.run_once() is False and sends == []
            assert worker.recover_interrupted() == 0
            assert client.get(turns).json()["items"][0]["state"] == ("unknown" if send_started else "blocked")
            with worker.factory() as session:
                budget = session.get(ModelBudgetRow, wid)
                assert budget.reserved_microusd == (readiness["max_reservation_microusd"] if send_started else 0)
        finally:
            worker.engine.dispose()
