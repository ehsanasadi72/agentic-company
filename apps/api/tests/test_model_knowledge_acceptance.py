"""Acceptance runner safety against a real API and explicitly synthetic model replies."""
import json
from pathlib import Path
import re
import sys
from urllib.error import HTTPError, URLError
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from accept_model_knowledge import (Acceptance, AcceptanceError, Journal, LocalApi, local_origin,
                                   main, preflight, settled_receipt)  # noqa: E402
from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ModelBudgetRow, ModelRunRow
from agentic_company.main import create_app
from agentic_company.provider_egress import ProviderEgressError
from test_chat_dispatch import result
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import price
from test_model_runs import setup


class ApiAdapter:
    def __init__(self, client, worker):
        self.client, self.worker = client, worker
        self.requests = []

    def request(self, method, path, body=None):
        self.requests.append((method, path))
        if method == "GET" and path.endswith("/run"):
            self.worker.run_once()
        response = self.client.request(method, path, json=body)
        if not response.is_success:
            raise AcceptanceError(f"API_HTTP_{response.status_code}")
        return response.json() if response.content else None


@pytest.fixture
def runner_setup(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'acceptance.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, connections, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1_000_000)
        saved = client.put(f"{connections}/{provider['id']}/models/{model['id']}/capacity", json={
            "expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1,
            "context_tokens": 4096, "output_tokens": 256, "source_kind": "operator_contract"})
        assert saved.status_code == 200
        assert client.put(connections + "/budget-policy/current", json={
            "expected_version": 1, "limit_microusd": 100_000}).status_code == 200
        conv = client.post(f"/api/workspaces/{wid}/conversations", json={
            "request_id": str(uuid4()), "title": "Synthetic acceptance", "agent_id": agent}).json()
        sends = []

        def send(_url, _key, payload, **kwargs):
            sends.append(payload["messages"])
            marker = re.search(r"ACCEPT-[a-f0-9]{32}", json.dumps(payload["messages"]))
            assert marker
            if len(sends) == 1:
                text = json.dumps({"state": "answered", "answer": marker.group(), "citations": [1]})
            elif len(sends) == 2:
                # Only the persisted assistant answer contains the marker here.
                assert [item["role"] for item in payload["messages"]] == ["system", "user", "assistant", "user"]
                assert marker.group() not in payload["messages"][-1]["content"]
                text = marker.group()
            else:
                text = '{"state":"no_answer","answer":"","citations":[]}'
            response = result(model["model_id"], input_tokens=200, output_tokens=30)
            response["choices"][0]["message"]["content"] = text
            return response

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        journal = Journal(tmp_path / "evidence.jsonl", {"execution_kind": "synthetic_fixture"})
        try:
            yield client, ApiAdapter(client, worker), wid, conv["id"], journal, sends, provider, model
        finally:
            journal.close()
            worker.engine.dispose()


def test_two_turn_grounded_and_no_answer_scenario_settles_every_run_once(runner_setup):
    _, api, wid, cid, journal, sends, _, _ = runner_setup
    output = Acceptance(api, wid, cid, journal, max_total_microusd=15_000, no_answer=True).execute()
    assert output["status"] == output["two_turn"] == output["grounded_reference"] == output["no_answer"] == "PASS"
    assert output["provider_requests_started"] == len(sends) == 3
    assert output["actual_total_microusd"] == 690
    assert output["revocation_during_run"] == output["independent_retrieval_benchmark"] == "NOT_RUN"
    assert output["phase_acceptance"] == "NOT_CLAIMED"
    with api.worker.factory() as session:
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        assert session.get(ModelBudgetRow, wid).spent_microusd == 690
    assert not api.worker.run_once() and len(sends) == 3
    text = journal.path.read_text()
    assert "ACCEPT-" not in text and "test-secret-123" not in text and "models.example" not in text
    # Reinvocation cannot append more paid calls to the used conversation.
    assert preflight(api, wid, cid)["reasons"] == ["EMPTY_CONVERSATION_REQUIRED"]


def test_preflight_never_writes_and_missing_price_stops_execution(runner_setup):
    client, api, wid, cid, journal, sends, _, _ = runner_setup
    # A completely unbound conversation provides several actionable blockers.
    conv = client.post(f"/api/workspaces/{wid}/conversations", json={
        "request_id": str(uuid4()), "title": "Unconfigured"}).json()
    output = Acceptance(api, wid, conv["id"], journal, max_total_microusd=15_000).execute()
    assert output["status"] == "BLOCKED" and output["provider_requests_started"] == 0
    assert {"CAPACITY_NOT_CONFIGURED", "PRICE_NOT_CONFIGURED", "MODEL_UNAVAILABLE"} <= set(output["reasons"])
    assert all(method == "GET" for method, _ in api.requests) and not sends


def test_total_cost_guard_stops_before_creating_synthetic_data(runner_setup):
    _, api, wid, cid, journal, sends, _, _ = runner_setup
    with pytest.raises(AcceptanceError, match="ACCEPTANCE_COST_CEILING"):
        Acceptance(api, wid, cid, journal, max_total_microusd=4352).execute()
    assert all(method == "GET" for method, _ in api.requests) and not sends


def test_unknown_provider_outcome_stops_without_releasing_budget_or_replay(runner_setup):
    _, api, wid, cid, journal, sends, _, _ = runner_setup

    def unknown(*args, **kwargs):
        sends.append("sent_once")
        raise ProviderEgressError("MODEL_OUTCOME_UNKNOWN", outcome_unknown=True)

    api.worker.send = unknown
    with pytest.raises(AcceptanceError, match="RUN_UNKNOWN"):
        Acceptance(api, wid, cid, journal, max_total_microusd=15_000).execute()
    assert sends == ["sent_once"] and not api.worker.run_once()
    with api.worker.factory() as session:
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 4352
        assert session.get(ModelBudgetRow, wid).spent_microusd == 0
        assert session.query(ModelRunRow).count() == 1
    events = [json.loads(line) for line in journal.path.read_text().splitlines()]
    assert any(event.get("event") == "run_observed" and event["state"] == "unknown" for event in events)


def test_lost_start_response_retains_intent_and_is_never_repeated(runner_setup):
    _, api, wid, cid, journal, sends, _, _ = runner_setup
    request = api.request

    def lost(method, path, body=None):
        response = request(method, path, body)
        if path.endswith("/start"):
            raise AcceptanceError("API_OUTCOME_UNKNOWN")
        return response

    api.request = lost
    with pytest.raises(AcceptanceError, match="API_OUTCOME_UNKNOWN"):
        Acceptance(api, wid, cid, journal, max_total_microusd=15_000).execute()
    assert len([path for method, path in api.requests if path.endswith("/start")]) == 1
    assert not sends
    events = [json.loads(line) for line in journal.path.read_text().splitlines()]
    assert events[-1]["event"] == "write_intent" and events[-1]["path"].endswith("/start")
    with api.worker.factory() as session:
        assert session.query(ModelRunRow).one().state == "queued"


def test_capacity_change_between_calls_stops_before_second_paid_request(runner_setup):
    client, api, wid, cid, journal, sends, provider, model = runner_setup
    request = api.request
    changed = False

    def change(method, path, body=None):
        nonlocal changed
        response = request(method, path, body)
        if len(sends) == 1 and not changed and path.endswith("/run"):
            changed = True
            saved = client.put(f"/api/workspaces/{wid}/model-connections/{provider['id']}/models/{model['id']}/capacity",
                json={"expected_revision": 1, "expected_connection_version": 1, "expected_model_version": 1,
                      "context_tokens": 5000, "output_tokens": 256, "source_kind": "operator_contract"})
            assert saved.status_code == 200
        return response

    api.request = change
    with pytest.raises(AcceptanceError, match="ADMISSION_CHANGED"):
        Acceptance(api, wid, cid, journal, max_total_microusd=15_000).execute()
    assert len(sends) == 1


def test_unverified_first_reply_is_charged_but_never_accepted_or_retried(runner_setup):
    _, api, wid, cid, journal, sends, _, model = runner_setup

    def unsupported(*args, **kwargs):
        sends.append("unverified")
        response = result(model["model_id"], input_tokens=200, output_tokens=30)
        response["choices"][0]["message"]["content"] = "An unsupported answer."
        return response

    api.worker.send = unsupported
    with pytest.raises(AcceptanceError, match="GROUNDED_RESPONSE_INVALID"):
        Acceptance(api, wid, cid, journal, max_total_microusd=15_000).execute()
    assert sends == ["unverified"] and not api.worker.run_once()
    with api.worker.factory() as session:
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        assert session.get(ModelBudgetRow, wid).spent_microusd == 230


def test_wait_expiry_retains_queued_run_and_does_not_cancel_or_replay(runner_setup):
    _, api, wid, cid, journal, sends, _, _ = runner_setup
    request = api.request

    def without_worker(method, path, body=None):
        if path.endswith("/run"):
            response = api.client.get(path)
            assert response.status_code == 200
            return response.json()
        return request(method, path, body)

    api.request = without_worker
    with pytest.raises(AcceptanceError, match="RUN_WAIT_EXPIRED_NO_REPLAY"):
        Acceptance(api, wid, cid, journal, max_total_microusd=15_000, wait_seconds=0).execute()
    assert not sends
    with api.worker.factory() as session:
        assert session.query(ModelRunRow).one().state == "queued"
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 4352


def test_concurrent_private_message_is_never_sent_to_provider(runner_setup):
    client, api, wid, cid, journal, sends, _, _ = runner_setup
    request = api.request

    def concurrent(method, path, body=None):
        response = request(method, path, body)
        if method == "POST" and path.endswith("/messages"):
            assert client.post(path, json={"request_id": str(uuid4()),
                                         "content": "Unrelated private user message"}).status_code == 201
        return response

    api.request = concurrent
    with pytest.raises(AcceptanceError, match="CONVERSATION_CHANGED"):
        Acceptance(api, wid, cid, journal, max_total_microusd=15_000).execute()
    assert not sends and "Unrelated private" not in journal.path.read_text()
    with api.worker.factory() as session:
        assert session.query(ModelRunRow).count() == 0


@pytest.mark.parametrize("origin", ["https://127.0.0.1", "http://example.com", "http://localhost",
    "http://127.0.0.1.evil.test", "http://user:secret@127.0.0.1", "http://127.0.0.1/path",
    "http://127.0.0.1?token=secret", "http://127.0.0.1#fragment"])
def test_transport_only_accepts_literal_loopback_origins(origin):
    with pytest.raises(AcceptanceError, match="LOOPBACK_HTTP_REQUIRED"):
        local_origin(origin)


def test_usage_receipt_rejects_operator_unknown_closure_and_missing_usage():
    run = {"id": str(uuid4()), "state": "completed", "turn_state": "completed",
           "input_tokens_used": 2, "output_tokens_used": 3, "unknown_close": None,
           "reservation": {"state": "settled", "reserved_microusd": 30, "actual_microusd": 5,
                           "source": "administrator_declared_price"}}
    assert settled_receipt(run, 30)["actual_microusd"] == 5
    for changed in ({"input_tokens_used": None}, {"input_tokens_used": True},
                    {"unknown_close": {"charged_microusd": 30}}, {"state": "unknown"}):
        with pytest.raises(AcceptanceError, match="USAGE_OR_SETTLEMENT_INVALID"):
            settled_receipt({**run, **changed}, 30)


def test_journal_refuses_existing_files_and_symlink_ancestors(tmp_path):
    target = tmp_path / "private"
    target.mkdir()
    linked = tmp_path / "linked"
    linked.symlink_to(target, target_is_directory=True)
    with pytest.raises(AcceptanceError, match="ARTIFACT_DIRECTORY_INVALID"):
        Journal(linked / "subdir" / "evidence.jsonl", {})
    existing = target / "evidence.jsonl"
    existing.write_text("keep")
    with pytest.raises(FileExistsError):
        Journal(existing, {})
    assert existing.read_text() == "keep"


def test_execute_requires_cost_cap_before_any_request(monkeypatch, capsys):
    import accept_model_knowledge as module
    monkeypatch.setattr(module, "LocalApi", lambda *_: pytest.fail("No network permitted"))
    assert main(["--workspace-id", str(uuid4()), "--conversation-id", str(uuid4()), "--execute"]) == 2
    assert json.loads(capsys.readouterr().out)["code"] == "EXPLICIT_COST_CEILING_REQUIRED"


@pytest.mark.parametrize("failure,code", [
    (HTTPError("http://127.0.0.1", 503, "private upstream message", {}, None), "API_HTTP_503"),
    (HTTPError("http://127.0.0.1", 302, "private redirect", {}, None), "API_HTTP_302"),
    (URLError("private transport message"), "API_OUTCOME_UNKNOWN"),
])
def test_transport_sanitizes_failures_and_never_repeats_mutations(failure, code):
    calls = []

    class Opener:
        def open(self, request, **kwargs):
            calls.append(request)
            raise failure

    api = LocalApi("http://127.0.0.1:8000")
    api.opener = Opener()
    with pytest.raises(AcceptanceError) as error:
        api.request("POST", "/api/test", {"request_id": str(uuid4())})
    assert str(error.value) == code and len(calls) == 1


def test_default_cli_is_read_only_and_records_preflight_without_phase_acceptance(runner_setup, monkeypatch, capsys, tmp_path):
    import accept_model_knowledge as module
    _, api, wid, cid, _, sends, _, _ = runner_setup
    monkeypatch.setattr(module, "LocalApi", lambda *_: api)
    monkeypatch.setattr(module, "runtime_images", lambda: [])
    monkeypatch.setattr(module.subprocess, "check_output", lambda args, **kw:
                        b"" if "status" in args else "f" * 40)
    assert main(["--workspace-id", wid, "--conversation-id", cid,
                 "--output-dir", str(tmp_path / "cli")]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "READY"
    assert not sends and all(method == "GET" for method, _ in api.requests)
    events = [json.loads(line) for line in next((tmp_path / "cli").glob("*.jsonl")).read_text().splitlines()]
    assert events[0]["mode"] == "read_only_preflight" and events[-1]["status"] == "READY"
