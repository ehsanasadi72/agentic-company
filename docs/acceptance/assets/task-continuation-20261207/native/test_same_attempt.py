"""Exercise the Task-owned checkpoint contract with the normal dispatcher and scoped databases."""
from uuid import uuid4

import pytest
from sqlalchemy import event

from agentic_company import chat_dispatch
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.db import ConversationTurnRow, ModelBudgetReservationRow, ModelBudgetRow, ModelRunCallRow
from agentic_company.oidc import SecuritySettings
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.task_native_models import TaskNativeContinuationRow
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_native_decisions import ask_for_region, envelope
from test_security import grant, secured_client, signing_key  # noqa: F401
from test_task_document_returns import attachment, review
from test_task_native_execution import native_task, rework_body  # noqa: F401
from test_workspace_invitations import parallel


def response(reply, code):
    assert reply.status_code == code, (reply.status_code, reply.text)
    return reply.json()


def confirmation(request, quote):
    data = {**request, "request_id": str(uuid4()), "expected_quote_sha256": quote["quote_sha256"],
            "confirm_reservation_amount": quote["reservation_amount"], "budget_unit": quote["budget_unit"],
            "confirm_provider_send": True}
    if "resume_checkpoint_sha256" in quote:
        data["expected_resume_checkpoint_sha256"] = quote["resume_checkpoint_sha256"]
    return data


def prepare(fixture):
    api, _, _, _, task_url, task, _, _ = fixture
    path = task_url + "/native-run"
    data = {"expected_task_version": task["version"], "output_tokens": 128}
    quoted = response(api.post(path + "/quote", json=data), 200)
    initial = confirmation(data, quoted)
    root = response(api.post(path, json=initial), 202)
    pause = {"expected_task_version": root["task_version"], "run_id": root["run_id"], "confirm": True}
    resume = {"expected_task_version": root["task_version"], "resume_from_run_id": root["run_id"], "output_tokens": 128}
    return path, initial, root, pause, resume


def dispatch(fixture, run_id, send):
    return dispatch_reserved_chat_run(fixture[2], SecuritySettings(), fixture[3], run_id, send=send)


def no_send(*args, **kwargs):
    pytest.fail("A previously sent or paused Run reached provider dispatch")


@pytest.mark.parametrize("kind", ["document", "input_required", "unknown"])
def test_same_attempt_lifecycle(native_task, kind, monkeypatch, signing_key):
    api, factory, _, wid, task_url, _, docs, model = native_task
    path, initial, root, pause, resume = prepare(native_task)
    stopped = response(api.post(path + "/pause", json=pause), 200)
    assert stopped["state"] == "paused" and stopped["settlement_state"] == "settled"
    assert dispatch(native_task, root["run_id"], no_send).state == "not_claimed"
    quote = response(api.post(path + "/quote", json=resume), 200)
    assert quote["parent_settled_amount"] == 0
    body = confirmation(resume, quote)
    for field in ("expected_quote_sha256", "expected_resume_checkpoint_sha256"):
        assert api.post(path, json={**body, field: "0" * 64}).status_code == 409
    assert api.post(path, json={**body, "request_id": initial["request_id"]}).status_code == 409
    assert api.post(path, json={**body, "confirm_reservation_amount": quote["reservation_amount"] + 1}).status_code == 409
    with factory() as s:
        turn = s.get(ConversationTurnRow, root["turn_id"])
        assert turn.run_id == root["run_id"] and s.query(TaskNativeContinuationRow).filter_by(workspace_id=wid).count() == 0
    requests = [body, {**body, "request_id": str(uuid4())}]
    results = parallel(*(lambda item=item: api.post(path, json=item) for item in requests))
    assert sorted(r.status_code for r in results) == [202, 409], [r.text for r in results]
    winner = next(i for i, r in enumerate(results) if r.status_code == 202)
    body, child = requests[winner], results[winner].json()
    assert response(api.post(path, json=body), 202) == child
    assert child["run_id"] != root["run_id"] and child["root_run_id"] == root["run_id"]
    for field in ("task_attempt", "task_version", "turn_id", "conversation_id", "task_id", "reservation_amount", "budget_unit"):
        assert child[field] == root[field]
    assert response(api.post(path, json=initial), 202)["historical_only"]
    turn_path = f"/api/workspaces/{wid}/conversations/{root['conversation_id']}/turns/{root['turn_id']}"
    assert api.post(turn_path + "/run/pause").status_code == 409
    assert api.post(path + "/pause", json={**pause, "run_id": child["run_id"]}).status_code == 409
    assert api.post(path + "/quote", json={**resume, "resume_from_run_id": child["run_id"]}).status_code == 409
    with factory() as s:
        accounting = {r.run_id: r for r in s.query(ModelBudgetReservationRow).filter_by(workspace_id=wid)}
        assert set(accounting) == {root["run_id"], child["run_id"]}
        assert accounting[root["run_id"]].actual_microusd == 0
        assert accounting[child["run_id"]].state == "reserved"
        assert s.get(ModelBudgetRow, wid).reserved_microusd == root["reservation_amount"]
    outputs = []
    def send(*args, **kwargs):
        outputs.append(kind)
        if kind == "unknown":
            raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)
        result = answer(model)
        if kind == "input_required":
            result["choices"][0]["message"]["content"] = envelope(ask_for_region())
        return result

    outcome = dispatch(native_task, child["run_id"], send)
    assert outcome.state == ("unknown" if kind == "unknown" else "completed"), outcome
    assert dispatch(native_task, child["run_id"], no_send).state == "not_claimed"
    assert outputs == [kind]
    current = response(api.get(task_url), 200)
    assert (current["attempts"], current["version"]) == (root["task_attempt"], root["task_version"])
    status = response(api.get(path), 200)
    assert response(api.post(path, json=body), 202) == status
    historical = response(api.post(path, json=initial), 202)
    assert historical["run_id"] == root["run_id"] and historical["historical_only"] and not historical["response_sha256"]
    assert api.post(path + "/quote", json=resume).status_code == 409
    with factory() as s:
        assert s.query(ModelRunCallRow).filter_by(run_id=root["run_id"]).count() == 0
        assert s.query(ModelRunCallRow).filter_by(run_id=child["run_id"]).count() == 1
        assert s.get(ModelBudgetRow, wid).reserved_microusd == (root["reservation_amount"] if kind == "unknown" else 0)
    if kind == "unknown":
        assert api.post(path + "/rework", json=rework_body(current, child["run_id"])).status_code == 409
    elif kind == "document":
        content = answer(model)["choices"][0]["message"]["content"]
        document = response(api.post(docs, json=attachment({"child": current, "turn_id": root["turn_id"], "content": content})), 201)
        binding = document["source_refs"]["task_delivery"]["native_admission"]
        assert binding["root_run_id"] == root["run_id"] and binding["quote_sha256"] == quote["quote_sha256"]
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        with secured_client(factory.kw["bind"].url.render_as_string(hide_password=False), signing_key) as (signed, _, token, _):
            grant(signed, token, wid, "child-reviewer", "reviewer")
            signed.headers["Authorization"] = "Bearer " + token("child-reviewer")
            assert response(review(signed, docs, document), 201)["decision"] == "accepted"
    else:
        question = status["input_request"]
        assert question["task_attempt"] == root["task_attempt"] and question["can_answer"]
        next_request = {"expected_task_version": current["version"], "output_tokens": 128, "input_resolution": {
            "run_id": child["run_id"], "decision_sha256": question["decision_sha256"], "answer": {"region": "North"}}}
        next_quote = response(api.post(path + "/quote", json=next_request), 200)
        fresh = response(api.post(path, json=confirmation(next_request, next_quote)), 202)
        assert fresh["task_attempt"] == root["task_attempt"] + 1 and fresh["turn_id"] != root["turn_id"]


@pytest.mark.parametrize("state", ["claimed-unsent", "sent", "unknown"])
def test_stop_boundary(native_task, monkeypatch, state):
    api = native_task[0]
    path, _, root, pause, resume = prepare(native_task)
    count = []
    if state == "claimed-unsent":
        original = chat_dispatch.claim_linked_chat_dispatch
        def claim(session, *args, **kwargs):
            result = original(session, *args, **kwargs)
            event.listen(session, "after_commit", lambda _: response(api.post(path + "/pause", json=pause), 200), once=True)
            return result
        monkeypatch.setattr(chat_dispatch, "claim_linked_chat_dispatch", claim)
    def send(*args, **kwargs):
        count.append(state)
        response(api.post(path + "/pause", json=pause), 200)
        if state == "unknown":
            raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)
        return answer(native_task[-1])
    dispatch(native_task, root["run_id"], send)
    assert len(count) == int(state != "claimed-unsent")
    status = response(api.get(path), 200)
    if state == "claimed-unsent":
        assert status["state"] == "paused", status
        quote = response(api.post(path + "/quote", json=resume), 200)
        assert quote["parent_settled_amount"] == 0
    else:
        assert status["state"] == ("completed" if state == "sent" else "unknown"), status
        assert api.post(path + "/quote", json=resume).status_code == 409
        assert dispatch(native_task, root["run_id"], no_send).state == "not_claimed"


def test_credit_continuation_keeps_distinct_budget_unit(native_task):
    from agentic_company.db import ModelProfileRow
    api, factory, _, wid, _, _, _, model = native_task
    with factory() as s:
        profile = s.query(ModelProfileRow).filter_by(workspace_id=wid).one()
        pricing = f"/api/workspaces/{wid}/model-connections/{profile.connection_id}/models/{profile.id}/pricing"
    rates = {"expected_revision": 1, "expected_connection_version": 1, "expected_model_version": 1,
             "input_microcredits_per_million": 5_000_000, "output_microcredits_per_million": 30_000_000}
    assert response(api.put(pricing, json=rates), 200)["currency"] == "codex_credit"
    budget = f"/api/workspaces/{wid}/model-connections/budget-policy/current"
    response(api.put(budget, json={"expected_version": 1, "limit_microcredits": 1_000_000}), 200)
    path, _, root, pause, resume = prepare(native_task)
    response(api.post(path + "/pause", json=pause), 200)
    quote = response(api.post(path + "/quote", json=resume), 200)
    assert quote["budget_unit"] == root["budget_unit"] == "codex_credit"
    assert quote["parent_settled_amount"] == 0
    body = confirmation(resume, quote)
    assert api.post(path, json={**body, "budget_unit": "USD"}).status_code == 409
    child = response(api.post(path, json=body), 202)
    with factory() as s:
        ledger = s.get(ModelBudgetRow, wid)
        assert ledger.reserved_microcredits == child["reservation_amount"] == root["reservation_amount"]
        assert ledger.reserved_microusd == ledger.spent_microusd == 0
    result = dispatch(native_task, child["run_id"], lambda *_args, **_kwargs: answer(model))
    assert result.state == "completed", result
    with factory() as s:
        ledger = s.get(ModelBudgetRow, wid)
        assert ledger.spent_microcredits > 0 and ledger.reserved_microcredits == 0
        assert ledger.reserved_microusd == ledger.spent_microusd == 0


@pytest.mark.parametrize("change", ["revoked-source", "nonzero-settlement", "foreign-parent", "stale-task", "wrong-output-bound"])
@pytest.mark.parametrize("native_task", ["declared-input"], indirect=True)
def test_stale_confirmation_never_relinks(native_task, change):
    api, factory, _, wid, task_url, _, _, _ = native_task
    path, _, root, pause, resume = prepare(native_task)
    response(api.post(path + "/pause", json=pause), 200)
    body = confirmation(resume, response(api.post(path + "/quote", json=resume), 200))
    if change == "revoked-source":
        contracts = task_url.rsplit("/tasks/", 1)[0] + "/contracts"
        source = response(api.get(contracts), 200)["items"][0]["contract"]["source_refs"][0]
        assert api.delete(f"/api/workspaces/{wid}/artifacts/{source['object_id']}").status_code == 204
    elif change == "nonzero-settlement":
        with factory.begin() as s:
            s.query(ModelBudgetReservationRow).filter_by(run_id=root["run_id"]).one().actual_microusd = 1
    elif change == "foreign-parent":
        body["resume_from_run_id"] = str(uuid4())
    elif change == "stale-task":
        body["expected_task_version"] -= 1
    else:
        body["output_tokens"] -= 1
    assert api.post(path, json=body).status_code == 409
    with factory() as s:
        assert s.get(ConversationTurnRow, root["turn_id"]).run_id == root["run_id"]
        assert s.query(TaskNativeContinuationRow).filter_by(workspace_id=wid).count() == 0
        assert s.query(ModelBudgetReservationRow).filter_by(workspace_id=wid).count() == 1
        assert s.get(ModelBudgetRow, wid).reserved_microusd == 0
