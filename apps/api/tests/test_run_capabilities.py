"""Exercise the native bundle through quote, admission, worker and inspection."""
from copy import deepcopy
from hashlib import sha256
import os
from uuid import NAMESPACE_URL, uuid4, uuid5

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import event, select

from agentic_company import chat_dispatch
from agentic_company.call_context import capture_call_context
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.db import ModelBudgetRow, ModelRunCallRow, ModelRunRow, make_session_factory
from agentic_company.main import create_app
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
                   "turn": turn["id"], "readiness": f"{root}/conversations/{conv['id']}/readiness",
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
    return {**start_body(ready), "tool_grant_ids": ids, "confirm_workspace_read": True,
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
def test_resume_preserves_tool_receipt_and_historical_parent(bundle, monkeypatch, before_next_send):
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
    path_start = bundle["path"] + "/start"
    body = admission(bundle, bundle["grants"])
    created = bundle["client"].post(path_start, json=body)
    assert created.status_code == 202, created.text
    child = created.json()["run_id"]
    replay = bundle["client"].post(path_start, json=body)
    assert replay.status_code == 202 and replay.json()["run_id"] == child, replay.text
    assert child != parent

    def finish(_url, _key, payload, **_kwargs):
        new_sent.append(deepcopy(payload))
        return answer(bundle["model"])

    assert dispatch(bundle, parent, finish).state == "not_claimed"
    assert dispatch(bundle, child, finish).state == "completed"
    assert len(old_sent) == len(expected_states) and len(new_sent) == 1
    assert any("Verified native continuation checkpoint." in item["content"] for item in new_sent[0]["messages"])
    with bundle["factory"]() as session:
        root = session.get(ModelRunRow, parent)
        resumed = session.get(ModelRunRow, child)
        assert resumed.resume_from_run_id == parent and resumed.resume_checkpoint_sha256
        child_call = session.get(ModelRunCallRow, (child, 1))
        assert child_call and child_call.state == "recorded"
        from agentic_company.call_context import checked_call_context
        manifest = checked_call_context(resumed, child_call)
        assert str(manifest.resume_from_run_id) == parent
        assert manifest.resume_checkpoint_sha256 == resumed.resume_checkpoint_sha256
        assert manifest.payload_sha256 == sha256(canonical_bytes(new_sent[0])).hexdigest()
        assert (resumed.agent_id, resumed.input_token_bound, resumed.output_token_bound) == (
            root.agent_id, root.input_token_bound, root.output_token_bound)
        assert session.query(ToolInvocationRow).filter_by(run_id=parent).count() == 1
        assert session.query(ToolInvocationRow).filter_by(run_id=child).count() == 0
        assert session.get(ToolGrantRow, bundle["grants"][0]).used_calls == 1
        old_calls = list(session.scalars(select(ModelRunCallRow).filter_by(run_id=parent)
                                        .order_by(ModelRunCallRow.sequence)))
        assert [(row.context_manifest_json, row.context_manifest_sha256) for row in old_calls] == preserved
    lineage = bundle["client"].get(path + "/history")
    assert lineage.status_code == 200, lineage.text
    assert parent in lineage.text and child in lineage.text



@pytest.mark.skipif(not os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL"), reason="Restricted PostgreSQL allowance race")
def test_parallel_bundle_runs_cannot_double_spend_the_remaining_grant(bundle):
    from test_workspace_invitations import parallel

    client = bundle["client"]
    search = bundle["issue"]("knowledge.search", calls=1)
    ids = (search, bundle["grants"][1])
    first = queue(bundle, ids)
    conversation, turns, turn, _ = prepared_turn(client, bundle["wid"], bundle["agent"])
    other = {**bundle, "turn": turn["id"], "path": f"{turns}/{turn['id']}",
             "readiness": f"/api/workspaces/{bundle['wid']}/conversations/{conversation['id']}/readiness"}
    second = queue(other, ids)

    def send(_url, _key, payload, **_kwargs):
        if not any(item["role"] == "tool" for item in payload["messages"]):
            return proposal(bundle)
        return answer(bundle["model"])

    outcomes = parallel(lambda: dispatch(bundle, first, send), lambda: dispatch(other, second, send))
    assert any(outcome.state == "completed" for outcome in outcomes), [outcome.state for outcome in outcomes]
    with bundle["factory"]() as session:
        assert session.get(ToolGrantRow, search).used_calls == 1
        assert session.query(ToolInvocationRow).filter_by(grant_id=search).count() == 1
