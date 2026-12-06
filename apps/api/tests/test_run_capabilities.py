"""Exercise the native bundle through quote, admission, worker and inspection."""
from copy import deepcopy
from hashlib import sha256
import os
from threading import Barrier
from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event, select

from agentic_company import chat_dispatch
from agentic_company.call_context import capture_call_context, checked_call_context
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.db import (
    ConversationTurnRow, ModelBudgetReservationRow, ModelBudgetRow, ModelRunCallRow, ModelRunRow, make_session_factory,
)
from agentic_company.main import create_app
from agentic_company.model_run_calls import run_call_limit
from agentic_company.native_work_policy import checked_native_work_policy
from agentic_company.oidc import SecuritySettings
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.tool_invocation import ToolInvocationError, invoke_workspace_read
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow
from test_chat_execution_path import start_body
from test_chat_tool_dispatch import answer
from test_context_manifest import canonical_bytes
from test_knowledge_sources import source
from test_managed_artifacts import upload
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_project_execution import enroll
from test_provider_results import tool_response
from test_run_references import configured
from test_tool_grants import grant_body
from test_workspace_invitations import parallel


@pytest.fixture
def bundle(tmp_path, master_key, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    model_url = os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")
    local = f"sqlite:///{tmp_path / 'capabilities.db'}"
    if api_url:
        assert model_url
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with TestClient(create_app(api_url or local)) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        artifact = upload(client, wid, b"Shared fixture catalog for an approved warehouse", visibility="workspace")
        assert artifact.status_code == 201
        allowed = client.post(root + "/knowledge/sources/from-artifact", json={
            "request_id": str(uuid4()), "title": "Shared catalog", "artifact_id": artifact.json()["id"]})
        denied = client.post(root + "/knowledge/sources", json=source(
            "Excluded catalog", "Another shared catalog outside the approved scope", "workspace"))
        assert allowed.status_code == denied.status_code == 201, (allowed.text, denied.text)
        allowed_id, denied_id = allowed.json()["id"], denied.json()["id"]
        grant_path = f"{root}/organization/agents/{agent}/tool-grants"

        def issue(tool, *, calls=2, scoped=True, project=None, base=grant_path):
            payload = {**grant_body(calls=calls), "tool_key": tool}
            if scoped:
                payload["knowledge_scope"] = {"source_ids": [allowed_id]}
                if project:
                    payload["knowledge_scope"]["project_id"] = project
            result = client.post(base, json=payload)
            assert result.status_code == 201, result.text
            return result.json()["id"]

        search, excerpt = issue("knowledge.search"), issue("knowledge.artifact_excerpt")
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        engine, factory = make_session_factory(model_url or local,
            expected_role="agentic_company_model_worker" if model_url else None)
        try:
            yield {"client": client, "factory": factory, "wid": wid, "agent": agent, "model": model["model_id"],
                   "model_record": model["id"], "turn": turn["id"], "readiness": f"{root}/conversations/{conv['id']}/readiness",
                   "path": f"{turns}/{turn['id']}", "issue": issue, "grants": (search, excerpt),
                   "grant_path": grant_path, "allowed": allowed_id, "excluded": denied_id}
        finally:
            engine.dispose()


def quote(fixture, ids):
    return fixture["client"].get(fixture["readiness"], params={"turn_id": fixture["turn"], "tool_grant_ids": ids})


def admission(fixture, ids):
    ready = quote(fixture, ids).json()
    assert ready["ready"], ready
    caps = ready["capability_bundle"]
    confirmation = (start_body(ready) if "max_reservation_microusd" in ready else {
        "expected_capacity_revision": ready["capacity_revision"], "expected_price_revision": ready["price_revision"],
        "confirm_max_reservation_microcredits": ready["max_reservation_microcredits"],
    })
    return {**confirmation, "tool_grant_ids": ids, "confirm_workspace_read": True,
            "expected_context_sha256": ready["context_sha256"], "expected_capability_sha256": caps["sha256"],
            "expected_native_quote_sha256": caps["quote_sha256"]}


def queue(fixture, ids):
    response = fixture["client"].post(fixture["path"] + "/start", json=admission(fixture, ids))
    assert response.status_code == 202, response.text
    return response.json()["run_id"]


def proposal(fixture, *, key="knowledge_search", call_id="catalog-search"):
    value = tool_response()
    value["model"] = fixture["model"]
    call = value["choices"][0]["message"]["tool_calls"][0]
    call["id"], call["function"]["name"] = call_id, key
    if key == "knowledge_artifact_excerpt":
        call["function"]["arguments"] = '{"source_id":"' + fixture["allowed"] + '"}'
    else:
        call["function"]["arguments"] = '{"query":"catalog","limit":3}'
    return value


def dispatch(fixture, run, send):
    return dispatch_reserved_chat_run(fixture["factory"], SecuritySettings(), fixture["wid"], run, send=send)


def test_quote_is_ordered_finite_and_scope_checked(bundle):
    client, (search, excerpt) = bundle["client"], bundle["grants"]
    first = quote(bundle, (search, excerpt)).json()["capability_bundle"]
    assert quote(bundle, (excerpt, search)).json()["capability_bundle"] == first
    assert first["model_call_limit"] == 4
    expected = admission(bundle, (search, excerpt))
    start = bundle["path"] + "/start"
    assert client.post(start, json={**expected, "tool_grant_ids": [search, search]}).status_code == 422
    assert client.post(start, json={**expected, "expected_capability_sha256": "0" * 64}).status_code == 409
    assert client.post(start, json={**expected, "expected_native_quote_sha256": "0" * 64}).status_code == 409
    project, _ = enroll(client, f"/api/workspaces/{bundle['wid']}", "Different project")
    other_agent = client.post(f"/api/workspaces/{bundle['wid']}/organization/agents",
                              json={"name": "Other profile", "role": "Research"}).json()["id"]
    foreign_grant = bundle["issue"]("knowledge.artifact_excerpt", base=bundle["grant_path"].replace(
        bundle["agent"], other_agent))
    for bad in (bundle["issue"]("knowledge.search"), foreign_grant,
                bundle["issue"]("knowledge.artifact_excerpt", project=project),
                bundle["issue"]("knowledge.artifact_excerpt", scoped=False), str(uuid4())):
        rejected = quote(bundle, (search, bad)).json()
        assert not rejected["ready"] and "capability_bundle" not in rejected
    assert client.post(bundle["grant_path"] + f"/{excerpt}/revoke",
                       json={"expected_version": 1}).status_code == 200
    assert client.post(start, json=expected).status_code == 409


def test_worker_binds_both_results_to_the_exact_continuation_payload(bundle):
    run = queue(bundle, bundle["grants"])
    sent = []
    first_key = str(uuid5(NAMESPACE_URL, f"{run}:catalog-search"))
    args = {"query": "catalog", "limit": 3}

    def check_proposal(session, request_key, values, tool_key="knowledge.search"):
        return invoke_workspace_read(session, bundle["wid"], run, bundle["grants"][0],
                                     request_key, tool_key, values)

    def send(_url, _key, payload, **_kwargs):
        sent.append(deepcopy(payload))
        if len(sent) == 1:
            with bundle["factory"]() as session, pytest.raises(ToolInvocationError, match="CALL_FENCE_REQUIRED"):
                check_proposal(session, first_key, args)
            return proposal(bundle)
        if len(sent) == 2:
            with bundle["factory"]() as session:
                for key, values, tool, error in (
                    (str(uuid4()), args, "knowledge.search", "CALL_FENCE_REQUIRED"),
                    (first_key, {**args, "limit": 2}, "knowledge.search", "PROPOSAL_INVALID"),
                    (first_key, {"source_id": bundle["allowed"]}, "knowledge.artifact_excerpt", "PROPOSAL_INVALID"),
                ):
                    with pytest.raises(ToolInvocationError, match=error):
                        check_proposal(session, key, values, tool)
                replay = check_proposal(session, first_key, args)
                assert bundle["allowed"] in str(replay)
                assert session.query(ToolInvocationRow).filter_by(run_id=run).count() == 1
                assert session.get(ToolGrantRow, bundle["grants"][0]).used_calls == 1
            return proposal(bundle, key="knowledge_artifact_excerpt", call_id="catalog-excerpt")
        return answer(bundle["model"])

    assert dispatch(bundle, run, send).state == "completed"
    assert len(sent) == 3 and dispatch(bundle, run, send).state == "not_claimed"
    view = bundle["client"].get(bundle["path"] + "/run").json()
    assert view["state"] == "completed" and view["reservation"]["state"] == "settled"
    calls = view["context_manifest"]["calls"]
    assert [call["sequence"] for call in calls] == [1, 2, 3]
    for index, (payload, call) in enumerate(zip(sent, calls, strict=True)):
        assert call["availability"] == "current", call
        assert call["payload_sha256"] == sha256(canonical_bytes(payload)).hexdigest()
        assert call["messages_sha256"] == sha256(canonical_bytes(payload["messages"])).hexdigest()
        assert len(call["tool_inputs"]) == index
        assert payload["messages"][:len(sent[0]["messages"])] == sent[0]["messages"]
    assert [item["tool_key"] for item in calls[-1]["tool_inputs"]] == ["knowledge.search", "knowledge.artifact_excerpt"]
    for item in sent[-1]["messages"][-4::2]:
        assert item["role"] == "assistant"
    for item in sent[-1]["messages"][-3::2]:
        assert item["role"] == "tool" and bundle["allowed"] in item["content"] and bundle["excluded"] not in item["content"]
    with bundle["factory"]() as session:
        root = session.get(ModelRunRow, run)
        current = session.scalar(select(ModelRunCallRow).filter_by(run_id=run, sequence=3))
        stored = current.context_manifest_json, current.context_manifest_sha256
        assert capture_call_context(session, root, 3, sent[-1], calls[-1]["kind"]) == stored
        base = sent[-1]["messages"]
        variants = [
            [*base[:-4], *base[-2:], *base[-4:-2]],
            [*base[:-1], base[-3]],
            base[:-1],
            [*base, base[-1]],
            [{**base[0], "content": "Different admitted prefix"}, *base[1:]],
            [*base[:-1], {**base[-1], "tool_call_id": "different-call"}],
        ]
        for messages in variants:
            with pytest.raises(ValueError):
                capture_call_context(session, root, 3, {**sent[-1], "messages": messages}, calls[-1]["kind"])
        for field, altered in (("name", "knowledge_search"), ("arguments", '{}')):
            altered_send = deepcopy(sent[-1])
            altered_send["messages"][-2]["tool_calls"][0]["function"][field] = altered
            with pytest.raises(ValueError):
                capture_call_context(session, root, 3, altered_send, calls[-1]["kind"])
        assert (current.context_manifest_json, current.context_manifest_sha256) == stored
        assert session.query(ToolInvocationRow).filter_by(run_id=run).count() == 2
        budget = session.get(ModelBudgetRow, bundle["wid"])
        assert budget.reserved_microusd == 0 and budget.spent_microusd > 0


@pytest.mark.parametrize("before_next_send", [False, True], ids=["proven-unsent", "after-completed-read"])
@pytest.mark.parametrize(("remaining", "currency"), [
    ("both", "usd"), ("second", "usd"), ("text-only", "usd"), ("second", "codex_credit"),
])
def test_resume_preserves_tool_receipt_and_historical_parent(bundle, monkeypatch, before_next_send, remaining, currency):
    if currency == "codex_credit":
        client = bundle["client"]
        base = f"/api/workspaces/{bundle['wid']}/model-connections"
        provider = client.get(base).json()[0]["id"]
        pricing = client.put(f"{base}/{provider}/models/{bundle['model_record']}/pricing", json={
            "expected_revision": 1, "expected_connection_version": 1, "expected_model_version": 1,
            "input_microcredits_per_million": 5_000_000, "output_microcredits_per_million": 30_000_000})
        assert pricing.status_code == 200, pricing.text
        budget = client.put(base + "/budget-policy/current", json={
            "expected_version": 1, "limit_microcredits": 400_000})
        assert budget.status_code == 200, budget.text
    amount_field = "budget_microcredits" if currency == "codex_credit" else "budget_microusd"
    reserved_field = "reserved_microcredits" if currency == "codex_credit" else "reserved_microusd"
    if remaining != "both":
        search = bundle["issue"]("knowledge.search", calls=1)
        bundle["grants"] = (search, bundle["grants"][1]) if remaining == "second" else (search,)
    parent = queue(bundle, bundle["grants"])
    old_sent, new_sent = [], []
    path = bundle["path"] + "/run"

    def pause():
        paused = bundle["client"].post(path + "/pause")
        assert paused.status_code == 200, paused.text

    if before_next_send:
        record = chat_dispatch.record_model_tool_invocation

        def pause_at_committed_receipt(session, *args, **kwargs):
            result = record(session, *args, **kwargs)
            event.listen(session, "after_commit", lambda _session: pause(), once=True)
            return result

        monkeypatch.setattr(chat_dispatch, "record_model_tool_invocation", pause_at_committed_receipt)

    def stop_after_read(_url, _key, payload, **_kwargs):
        old_sent.append(deepcopy(payload))
        if len(old_sent) == 1:
            return proposal(bundle)
        assert old_sent[1]["messages"][-1]["role"] == "tool"
        assert not before_next_send
        pause()
        raise ProviderEgressError("PROVIDER_NOT_SENT", outcome_unknown=False)

    dispatch(bundle, parent, stop_after_read)
    if before_next_send:
        monkeypatch.setattr(chat_dispatch, "record_model_tool_invocation", record)
    with bundle["factory"]() as session:
        root = session.get(ModelRunRow, parent)
        assert root.state == "paused", (root.state, root.stop_reason)
        old_calls = list(session.scalars(select(ModelRunCallRow).filter_by(run_id=parent)
                                        .order_by(ModelRunCallRow.sequence)))
        expected_states = ["recorded"] if before_next_send else ["recorded", "not_sent"]
        assert [row.state for row in old_calls] == expected_states
        preserved = [(row.context_manifest_json, row.context_manifest_sha256) for row in old_calls]
        assert session.get(ToolGrantRow, bundle["grants"][0]).used_calls == 1
        parent_manifest = checked_native_work_policy(root).manifest
        remaining_sends = run_call_limit(root) - 1
        per_send = (root.input_token_bound // run_call_limit(root), root.output_token_bound // run_call_limit(root))
        parent_budget = getattr(root, amount_field)
        parent_sends = run_call_limit(root)
    path_start = bundle["path"] + "/start"
    body = admission(bundle, bundle["grants"])
    def start_child():
        return bundle["client"].post(path_start, json=body)

    created, replay = parallel(start_child, start_child)
    assert created.status_code == replay.status_code == 202, (created.text, replay.text)
    child = created.json()["run_id"]
    assert child != parent and replay.json()["run_id"] == child
    changed = bundle["client"].post(path_start, json={**body, "expected_native_quote_sha256": "0" * 64})
    assert changed.status_code == 409, changed.text
    with bundle["factory"]() as session:
        queued = session.get(ModelRunRow, child)
        child_manifest = checked_native_work_policy(queued).manifest
        expected = {"knowledge.search": 1 if remaining == "both" else 0}
        if remaining != "text-only":
            expected["knowledge.artifact_excerpt"] = 2
        assert {pin.tool_key: pin.remaining_calls for pin in child_manifest.capabilities} == expected
        assert [pin.grant_id for pin in child_manifest.capabilities] == [pin.grant_id for pin in parent_manifest.capabilities]
        assert child_manifest.resume_checkpoint_sha256 == queued.resume_checkpoint_sha256
        assert child_manifest.model_call_limit == min(remaining_sends, 1 + sum(expected.values()))
        amount = getattr(queued, amount_field)
        expected_amount = parent_budget // parent_sends * child_manifest.model_call_limit
        assert amount == max(1, expected_amount)
        assert session.query(ModelRunRow).filter_by(resume_from_run_id=parent).count() == 1
        assert getattr(session.get(ModelBudgetRow, bundle["wid"]), reserved_field) == amount

    def finish(_url, _key, payload, **_kwargs):
        new_sent.append(deepcopy(payload))
        return answer(bundle["model"])

    assert dispatch(bundle, parent, finish).state == "not_claimed"
    assert dispatch(bundle, child, finish).state == "completed"
    assert len(old_sent) == len(expected_states) and len(new_sent) == 1
    assert any("Verified native continuation checkpoint." in item["content"] for item in new_sent[0]["messages"])
    offered = {schema["function"]["name"] for schema in new_sent[0].get("tools", [])}
    assert offered == {"both": {"knowledge_search", "knowledge_artifact_excerpt"},
                       "second": {"knowledge_artifact_excerpt"}, "text-only": set()}[remaining]
    with bundle["factory"]() as session:
        root = session.get(ModelRunRow, parent)
        resumed = session.get(ModelRunRow, child)
        assert resumed.resume_from_run_id == parent and resumed.resume_checkpoint_sha256
        child_call = session.get(ModelRunCallRow, (child, 1))
        assert child_call and child_call.state == "recorded"
        manifest = checked_call_context(resumed, child_call)
        assert str(manifest.resume_from_run_id) == parent
        assert manifest.resume_checkpoint_sha256 == resumed.resume_checkpoint_sha256
        assert manifest.payload_sha256 == sha256(canonical_bytes(new_sent[0])).hexdigest()
        assert resumed.agent_id == root.agent_id
        assert (resumed.input_token_bound, resumed.output_token_bound) == tuple(
            bound * run_call_limit(resumed) for bound in per_send)
        assert getattr(session.get(ModelBudgetRow, bundle["wid"]), reserved_field) == 0
        assert session.query(ToolInvocationRow).filter_by(run_id=parent).count() == 1
        assert session.query(ToolInvocationRow).filter_by(run_id=child).count() == 0
        assert session.get(ToolGrantRow, bundle["grants"][0]).used_calls == 1
        old_calls = list(session.scalars(select(ModelRunCallRow).filter_by(run_id=parent)
                                        .order_by(ModelRunCallRow.sequence)))
        assert [(row.context_manifest_json, row.context_manifest_sha256) for row in old_calls] == preserved
    lineage = bundle["client"].get(path + "/history")
    assert lineage.status_code == 200, lineage.text
    assert parent in lineage.text and child in lineage.text


def test_parallel_bundle_runs_cannot_double_spend_the_remaining_grant(bundle):
    client = bundle["client"]
    search = bundle["issue"]("knowledge.search", calls=1)
    ids = (search, bundle["grants"][1])
    with bundle["factory"]() as session:
        baseline_version = session.get(ModelBudgetRow, bundle["wid"]).version
    first = queue(bundle, ids)
    conversation, turns, turn, _ = prepared_turn(client, bundle["wid"], bundle["agent"])
    other = {**bundle, "turn": turn["id"], "path": f"{turns}/{turn['id']}",
             "readiness": f"/api/workspaces/{bundle['wid']}/conversations/{conversation['id']}/readiness"}
    second = queue(other, ids)
    transport = Barrier(2)

    def send(_url, _key, payload, **_kwargs):
        if not any(item["role"] == "tool" for item in payload["messages"]):
            # Both claims and send fences have committed before either read starts.
            transport.wait(timeout=15)
            return proposal(bundle)
        return answer(bundle["model"])

    outcomes = parallel(lambda: dispatch(bundle, first, send), lambda: dispatch(other, second, send))
    assert sorted(outcome.state for outcome in outcomes) == ["blocked", "completed"]
    with bundle["factory"]() as session:
        assert session.get(ToolGrantRow, search).used_calls == 1
        assert session.query(ToolInvocationRow).filter_by(grant_id=search).count() == 1
        reservations = session.scalars(select(ModelBudgetReservationRow).filter_by(
            workspace_id=bundle["wid"])).all()
        assert {row.run_id for row in reservations} == {first, second}
        assert all(row.state == "settled" for row in reservations)
        # Each of the three known calls charges one microdollar per token direction
        # under the fixture's rate and per-direction rounding rule.
        assert sorted(row.actual_microusd for row in reservations) == [2, 4]
        budget = session.get(ModelBudgetRow, bundle["wid"])
        assert (budget.spent_microusd, budget.reserved_microusd, budget.version) == (6, 0, baseline_version + 4)
        for outcome, fixture in zip(outcomes, (bundle, other), strict=True):
            assert session.get(ModelRunRow, outcome.run_id).state == "completed"
            turn = session.get(ConversationTurnRow, fixture["turn"])
            assert turn.state == "completed"
            assert bool(turn.response_text) == (outcome.state == "completed")



@pytest.mark.parametrize("failure", ["revoked", "unknown"])
def test_resume_denies_revoked_or_indeterminate_parent(bundle, failure):
    parent = queue(bundle, bundle["grants"])
    sent = []

    def interrupted(_url, _key, payload, **_kwargs):
        sent.append(deepcopy(payload))
        if len(sent) == 1:
            return proposal(bundle)
        paused = bundle["client"].post(bundle["path"] + "/run/pause")
        assert paused.status_code == 200, paused.text
        if failure == "unknown":
            raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)
        raise ProviderEgressError("PROVIDER_NOT_SENT", outcome_unknown=False)

    dispatch(bundle, parent, interrupted)
    original = quote(bundle, bundle["grants"]).json()
    if failure == "revoked":
        assert original["ready"]
        body = admission(bundle, bundle["grants"])
        response = bundle["client"].post(bundle["grant_path"] + f"/{bundle['grants'][0]}/revoke",
                                         json={"expected_version": 1})
        assert response.status_code == 200
        assert bundle["client"].post(bundle["path"] + "/start", json=body).status_code == 409
    else:
        assert not original["ready"]
    assert not quote(bundle, bundle["grants"]).json()["ready"]
    with bundle["factory"]() as session:
        root = session.get(ModelRunRow, parent)
        assert root.state == ("unknown" if failure == "unknown" else "paused")
        assert session.query(ModelRunRow).filter_by(resume_from_run_id=parent).count() == 0
        assert session.query(ToolInvocationRow).filter_by(run_id=parent).count() == 1
    assert len(sent) == 2 and dispatch(bundle, parent, interrupted).state == "not_claimed"


def test_resume_counts_a_pending_proposal_without_charging_a_read(bundle, monkeypatch):
    parent = queue(bundle, bundle["grants"])
    record = chat_dispatch.record_model_tool_proposal

    def pause_after_proposal(session, *args, **kwargs):
        result = record(session, *args, **kwargs)

        def pause(_session):
            response = bundle["client"].post(bundle["path"] + "/run/pause")
            assert response.status_code == 200, response.text

        event.listen(session, "after_commit", pause, once=True)
        return result

    with monkeypatch.context() as paused:
        paused.setattr(chat_dispatch, "record_model_tool_proposal", pause_after_proposal)
        dispatch(bundle, parent, lambda *_args, **_kwargs: proposal(bundle))

    with bundle["factory"]() as session:
        root = session.get(ModelRunRow, parent)
        assert root.state == "paused"
        call = session.get(ModelRunCallRow, (parent, 1))
        assert call.state == "recorded" and call.tool_call_id and call.tool_invocation_id is None
        assert session.query(ToolInvocationRow).filter_by(run_id=parent).count() == 0
        assert session.get(ToolGrantRow, bundle["grants"][0]).used_calls == 0
        parent_manifest = checked_native_work_policy(root).manifest

    child = queue(bundle, bundle["grants"])
    with bundle["factory"]() as session:
        child_manifest = checked_native_work_policy(session.get(ModelRunRow, child)).manifest
        assert child_manifest.model_call_limit == parent_manifest.model_call_limit - 1
        assert child_manifest.capabilities == parent_manifest.capabilities

    observed = []

    def finish(_url, _key, payload, **_kwargs):
        observed.append(payload)
        return answer(bundle["model"])

    assert dispatch(bundle, child, finish).state == "completed"
    assert len(observed) == 1
    assert all(item["role"] != "tool" for item in observed[0]["messages"])
    with bundle["factory"]() as session:
        assert session.query(ToolInvocationRow).filter(ToolInvocationRow.run_id.in_([parent, child])).count() == 0
        assert session.get(ModelBudgetRow, bundle["wid"]).reserved_microusd == 0
