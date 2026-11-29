"""A confirmed read grant permits one bounded model/tool/model turn."""
import os

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event

import agentic_company.chat_dispatch as chat_dispatch
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ConversationTurnRow, ModelBudgetRow, ModelRunCallRow, ModelRunRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.oidc import SecuritySettings
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow
from test_chat_execution_path import start_body
from test_chat_transcript import add_message_turn
from test_knowledge_sources import source
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn, price
from test_model_runs import setup
from test_provider_results import tool_response
from test_tool_grants import grant_body


def ready_tool_turn(tmp_path, master_key, *, api_url=None, model_url=None, calls=1):
    url = api_url or f"sqlite:///{tmp_path / 'chat-tool.db'}"
    client = TestClient(create_app(url))
    client.__enter__()
    wid, agent, connections, provider, model = setup(client)
    budget = client.put(f"{connections}/budget-policy/current", json={
        "expected_version": 1, "limit_microusd": 100_000})
    assert budget.status_code == 200, budget.text
    price(client, wid, provider, model, 0, 1_000_000)
    capacity = client.put(f"{connections}/{provider['id']}/models/{model['id']}/capacity", json={
        "expected_revision": 0, "expected_connection_version": 1,
        "expected_model_version": 1, "context_tokens": 20_000,
        "output_tokens": 128, "source_kind": "operator_contract"})
    assert capacity.status_code == 200, capacity.text
    shared = client.post(f"/api/workspaces/{wid}/knowledge/sources", json=source(
        "Shared", "The private catalog may be read by this workspace.", "workspace")).json()["id"]
    private = client.post(f"/api/workspaces/{wid}/knowledge/sources", json=source(
        "Private", "A private catalog contains hidden information.", "private")).json()["id"]
    grant_base = f"/api/workspaces/{wid}/organization/agents/{agent}/tool-grants"
    grant = client.post(grant_base, json=grant_body(calls=calls))
    assert grant.status_code == 201, grant.text
    gid = grant.json()["id"]
    conv, turns, turn, _ = prepared_turn(client, wid, agent)
    readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness",
                           params={"tool_grant_id": gid})
    assert readiness.status_code == 200 and readiness.json()["ready"], readiness.text
    info = readiness.json()
    assert info["model_call_limit"] == min(calls + 1, 4)
    request = {
        "expected_capacity_revision": info["capacity_revision"],
        "expected_price_revision": info["price_revision"],
        "confirm_max_reservation_microusd": info["max_reservation_microusd"],
        "tool_grant_id": gid, "confirm_workspace_read": True}
    assert client.post(f"{turns}/{turn['id']}/start", json={
        **request, "confirm_workspace_read": False}).status_code == 422
    assert client.post(f"{turns}/{turn['id']}/start", json={
        **request, "confirm_max_reservation_microusd": info["max_reservation_microusd"] - 1}).status_code == 409
    started = client.post(f"{turns}/{turn['id']}/start", json=request)
    assert started.status_code == 202, started.text
    run_id = started.json()["run_id"]
    engine, factory = make_session_factory(model_url or url,
        expected_role="agentic_company_model_worker" if model_url else None)
    return client, engine, factory, wid, model["model_id"], gid, grant_base, run_id, shared, private


def answer(model_id):
    return {"model": model_id, "choices": [{"finish_reason": "stop",
        "message": {"role": "assistant", "content": "A recorded answer"}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 10, "total_tokens": 110}}


@pytest.mark.parametrize("case", ["full", "repeat", "unsent", "unknown"])
def test_multiple_tool_steps_and_continuation_outcomes(tmp_path, master_key, case):
    reads = 3 if case == "full" else 2
    client, engine, factory, wid, model_id, gid, _, run_id, _, _ = ready_tool_turn(tmp_path, master_key, calls=reads)
    choices = []

    def send(_url, _key, payload, *, timeout_seconds):
        choices.append(payload["tool_choice"])
        sequence = len(choices)
        if sequence <= reads:
            proposal = tool_response()
            proposal["model"] = model_id
            if sequence > 1:
                assert payload["messages"][-1]["role"] == "tool"
                call = proposal["choices"][0]["message"]["tool_calls"][0]
                call["id"] = f"call_{sequence}"
                if case != "repeat":
                    call["function"]["arguments"] = '{"query":"different search %s", "limit":3}' % sequence
            return proposal
        assert sum(item["role"] == "tool" for item in payload["messages"]) == reads
        if case in {"unsent", "unknown"}:
            raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=case == "unknown")
        return answer(model_id)

    try:
        dispatched = dispatch_reserved_chat_run(factory, SecuritySettings(), wid, run_id, send=send)
        assert dispatched.state == {"full": "completed", "repeat": "blocked", "unsent": "blocked", "unknown": "unknown"}[case]
        assert choices == ["auto"] * reads + ([] if case == "repeat" else ["none"])
        assert dispatch_reserved_chat_run(factory, SecuritySettings(), wid, run_id, send=send).state == "not_claimed"
        with factory() as session:
            calls = session.query(ModelRunCallRow).filter_by(run_id=run_id).order_by(ModelRunCallRow.sequence).all()
            assert [call.state for call in calls] == ["recorded"] * reads + {
                "full": ["recorded"], "repeat": [], "unsent": ["not_sent"], "unknown": ["started"]}[case]
            assert session.get(ToolGrantRow, gid).used_calls == (1 if case == "repeat" else reads)
            budget = session.get(ModelBudgetRow, wid)
            assert budget.spent_microusd == {"full": 158, "repeat": 32, "unsent": 32, "unknown": 0}[case]
            assert (budget.reserved_microusd > 0) == (case == "unknown")
            if case == "repeat":
                assert session.query(ConversationTurnRow).filter_by(run_id=run_id).one().blocked_reason == "TOOL_CALL_REPEATED"
    finally:
        engine.dispose()
        client.__exit__(None, None, None)


def test_confirmed_tool_turn_reads_once_and_settles_both_provider_steps(tmp_path, master_key):
    client, engine, factory, wid, model_id, gid, _, run_id, shared, private = ready_tool_turn(tmp_path, master_key)
    sends = []

    def send(_url, _key, payload, *, timeout_seconds):
        assert timeout_seconds <= 60
        sends.append(payload)
        if len(sends) == 1:
            assert payload["tool_choice"] == "auto" and payload["max_completion_tokens"] == 128
            proposal = tool_response()
            proposal["model"] = model_id
            return proposal
        assert payload["tool_choice"] == "none"
        assert payload["messages"][-1]["role"] == "tool"
        assert shared in payload["messages"][-1]["content"]
        assert private not in payload["messages"][-1]["content"]
        return answer(model_id)

    try:
        worker = ChatModelWorker(str(engine.url), ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() is True and len(sends) == 2
            assert worker.run_once() is False and len(sends) == 2
        finally:
            worker.engine.dispose()
        with factory() as session:
            run = session.get(ModelRunRow, run_id)
            assert (run.input_tokens_used, run.output_tokens_used) == (112, 14)
            assert run.tool_grant_id == gid and run.usage_steps_json == '[[12,4],[100,10]]'
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
            assert session.get(ModelBudgetRow, wid).spent_microusd == 126
            assert session.get(ToolGrantRow, gid).used_calls == 1
            assert session.query(ToolInvocationRow).count() == 1
    finally:
        engine.dispose()
        client.__exit__(None, None, None)


@pytest.mark.parametrize("change, postgres", [
    ("revoked_source", False), ("invalid_receipt", False), ("unused_grant", False),
    pytest.param("revoked_source", True, marks=pytest.mark.skipif(
        not (os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL") and os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")),
        reason="Disposable API and model PostgreSQL role URLs are required")),
])
def test_stale_tool_output_is_not_resent_via_later_chat_history(tmp_path, master_key,
                                                              monkeypatch, change, postgres):
    api_url = model_url = None
    if postgres:
        api_url = os.environ["AGENTIC_COMPANY_TEST_DB_API_URL"]
        model_url = os.environ["AGENTIC_COMPANY_TEST_DB_MODEL_URL"]
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, factory, wid, model_id, gid, _, run_id, shared, _ = ready_tool_turn(
        tmp_path, master_key, api_url=api_url, model_url=model_url)
    sent = []
    used_tool = change != "unused_grant"

    def send(_url, _key, payload, **_kwargs):
        sent.append(payload["messages"])
        if len(sent) == 1 and used_tool:
            proposal = tool_response()
            proposal["model"] = model_id
            return proposal
        return answer(model_id)

    try:
        settings = SecuritySettings()
        assert dispatch_reserved_chat_run(factory, settings, wid, run_id, send=send).state == "completed"
        with factory() as session:
            first = session.query(ConversationTurnRow).filter_by(run_id=run_id).one()
            cid = first.conversation_id
        base = f"/api/workspaces/{wid}/conversations/{cid}"

        def reply(text):
            _, turn, _ = add_message_turn(client, wid, cid, text)
            readiness = client.get(base + "/readiness").json()
            started = client.post(f"{base}/turns/{turn['id']}/start", json=start_body(readiness))
            assert started.status_code == 202, started.text
            return dispatch_reserved_chat_run(factory, settings, wid, started.json()["run_id"], send=send)

        assert reply("What did the catalog show?").state == "completed"
        assert sum(item["role"] == "assistant" for item in sent[-1]) == 1
        if change == "invalid_receipt":
            with factory.begin() as session:
                session.query(ToolInvocationRow).filter_by(run_id=run_id).one().result_sha256 = "0" * 64
        else:
            response = client.delete(f"/api/workspaces/{wid}/knowledge/sources/{shared}",
                                     params={"expected_version": 1})
            assert response.status_code == 204, response.text
        assert reply("What is still available?").state == "completed"
        assert len(sent) == (4 if used_tool else 3)
        assert sum(item["role"] == "assistant" for item in sent[-1]) == (0 if used_tool else 2)
        with factory() as session:
            assert session.get(ToolGrantRow, gid).used_calls == int(used_tool)
            assert session.query(ToolInvocationRow).filter_by(run_id=run_id).count() == int(used_tool)
    finally:
        engine.dispose()
        client.__exit__(None, None, None)


def test_second_send_timeout_keeps_full_reservation_without_replay(tmp_path, master_key):
    client, engine, factory, wid, model_id, _, _, run_id, _, _ = ready_tool_turn(tmp_path, master_key)
    sends = []

    def send(*_args, **_kwargs):
        sends.append(1)
        if len(sends) == 1:
            proposal = tool_response()
            proposal["model"] = model_id
            return proposal
        raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)

    try:
        outcome = dispatch_reserved_chat_run(factory, SecuritySettings(), wid, run_id, send=send)
        assert outcome.state == "unknown" and len(sends) == 2
        assert dispatch_reserved_chat_run(factory, SecuritySettings(), wid, run_id, send=send).state == "not_claimed"
        with factory() as session:
            assert session.get(ModelBudgetRow, wid).reserved_microusd > 0
            assert session.get(ModelRunRow, run_id).state == "unknown"
            assert session.get(ModelRunRow, run_id).usage_steps_json == '[[12,4]]'
    finally:
        engine.dispose()
        client.__exit__(None, None, None)


def test_crash_after_first_receipt_settles_known_usage_without_resend(tmp_path, master_key, monkeypatch):
    client, engine, factory, wid, model_id, _, _, run_id, _, _ = ready_tool_turn(tmp_path, master_key)
    sends = []

    def send(*_args, **_kwargs):
        sends.append(1)
        proposal = tool_response()
        proposal["model"] = model_id
        return proposal

    def crash(*_args, **_kwargs):
        raise SystemExit("simulated worker loss")

    monkeypatch.setattr(chat_dispatch, "execute_read_tool_step", crash)
    try:
        with pytest.raises(SystemExit, match="simulated worker loss"):
            dispatch_reserved_chat_run(factory, SecuritySettings(), wid, run_id, send=send)
        with factory() as session:
            run = session.get(ModelRunRow, run_id)
            assert run.state == "dispatching" and run.usage_steps_json == '[[12,4]]'
        worker = ChatModelWorker(str(engine.url), ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.recover_interrupted() == 1
            assert worker.recover_interrupted() == 0
            assert worker.run_once() is False and len(sends) == 1
            with worker.factory() as session:
                run = session.get(ModelRunRow, run_id)
                assert run.state == "completed" and run.usage_steps_json == '[[12,4]]'
                budget = session.get(ModelBudgetRow, wid)
                assert budget.reserved_microusd == 0 and budget.spent_microusd > 0
        finally:
            worker.engine.dispose()
    finally:
        engine.dispose()
        client.__exit__(None, None, None)


def test_source_revoked_between_read_and_continuation_stops_second_send(tmp_path, master_key, monkeypatch):
    client, engine, factory, wid, model_id, _, _, run_id, shared, _ = ready_tool_turn(tmp_path, master_key)
    sends = []
    original = chat_dispatch.execute_read_tool_step
    calls = []

    def read_then_revoke(*args):
        calls.append(1)
        if len(calls) == 2:
            deleted = client.delete(f"/api/workspaces/{wid}/knowledge/sources/{shared}",
                                    params={"expected_version": 1})
            assert deleted.status_code == 204, deleted.text
        return original(*args)

    def send(*_args, **_kwargs):
        sends.append(1)
        proposal = tool_response()
        proposal["model"] = model_id
        return proposal

    monkeypatch.setattr(chat_dispatch, "execute_read_tool_step", read_then_revoke)
    try:
        outcome = dispatch_reserved_chat_run(factory, SecuritySettings(), wid, run_id, send=send)
        assert outcome.state == "blocked" and outcome.reason == "TOOL_CONTINUATION_STOPPED"
        assert len(sends) == 1 and len(calls) == 2
        with factory() as session:
            run = session.get(ModelRunRow, run_id)
            assert run.state == "completed" and run.usage_steps_json == '[[12,4]]'
            budget = session.get(ModelBudgetRow, wid)
            assert budget.reserved_microusd == 0 and budget.spent_microusd > 0
            assert session.query(ToolInvocationRow).filter_by(run_id=run_id).count() == 1
    finally:
        engine.dispose()
        client.__exit__(None, None, None)


def test_definitively_unsent_second_call_settles_first_receipt(tmp_path, master_key):
    from agentic_company.db import ModelRunCallRow
    client, engine, factory, wid, model_id, _, _, run_id, _, _ = ready_tool_turn(tmp_path, master_key)
    sends = []

    def send(*_args, **_kwargs):
        sends.append(1)
        if len(sends) == 1:
            response = tool_response()
            response["model"] = model_id
            return response
        raise ProviderEgressError("PROVIDER_NOT_SENT", outcome_unknown=False)

    try:
        outcome = dispatch_reserved_chat_run(factory, SecuritySettings(), wid, run_id, send=send)
        assert outcome.state == "blocked" and len(sends) == 2
        with factory() as session:
            assert session.get(ModelRunCallRow, (run_id, 1)).state == "recorded"
            assert session.get(ModelRunCallRow, (run_id, 2)).state == "not_sent"
            budget = session.get(ModelBudgetRow, wid)
            assert budget.reserved_microusd == 0 and budget.spent_microusd > 0
    finally:
        engine.dispose()
        client.__exit__(None, None, None)


@pytest.mark.parametrize("revoke_before_send", [True, False])
def test_revoked_grant_stops_tool_execution(tmp_path, master_key, monkeypatch, revoke_before_send):
    client, engine, factory, wid, model_id, gid, grant_base, run_id, _, _ = ready_tool_turn(tmp_path, master_key)
    sends = []
    original = chat_dispatch.claim_linked_chat_dispatch

    def revoke():
        assert client.post(f"{grant_base}/{gid}/revoke", json={"expected_version": 1}).status_code == 200

    def track_claim(session, *args):
        outcome = original(session, *args)
        session.info["revoke_grant_after_claim"] = revoke_before_send and outcome[0]
        return outcome

    def revoke_after_claim(session):
        if session.info.pop("revoke_grant_after_claim", False):
            revoke()

    def send(*_args, **_kwargs):
        sends.append(1)
        if not revoke_before_send:
            revoke()
        proposal = tool_response()
        proposal["model"] = model_id
        return proposal

    monkeypatch.setattr(chat_dispatch, "claim_linked_chat_dispatch", track_claim)
    event.listen(factory, "after_commit", revoke_after_claim)
    try:
        outcome = dispatch_reserved_chat_run(factory, SecuritySettings(), wid, run_id, send=send)
        with factory() as session:
            assert session.query(ToolInvocationRow).count() == 0
            run = session.get(ModelRunRow, run_id)
            if revoke_before_send:
                assert outcome.state == "blocked" and sends == []
                assert run.state == "cancelled"
                budget = session.get(ModelBudgetRow, wid)
                assert budget.reserved_microusd == budget.spent_microusd == 0
            else:
                assert outcome.state == "blocked" and len(sends) == 1
                assert run.state == "completed"
    finally:
        event.remove(factory, "after_commit", revoke_after_claim)
        engine.dispose()
        client.__exit__(None, None, None)
