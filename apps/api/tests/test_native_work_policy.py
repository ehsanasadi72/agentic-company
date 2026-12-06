"""Exercise the finite native policy through readiness, admission and dispatch."""

from uuid import uuid4

import pytest

from agentic_company.db import (
    ConversationTurnRow, ModelBudgetReservationRow, ModelBudgetRow, ModelRunCallRow, ModelRunRow,
)
from agentic_company.native_work_policy import checked_native_work_policy
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_project_execution import enroll, thread
from test_run_capabilities import admission, bundle, dispatch, proposal, queue  # noqa: F401
from test_workspace_invitations import parallel


def test_confirmed_policy_authorizes_continuation_and_exact_replay(bundle):
    client, route, grants = bundle["client"], bundle["path"], bundle["grants"]
    body = admission(bundle, grants)

    def start():
        return client.post(route + "/start", json=body)

    first, concurrent = parallel(start, start)
    assert {first.status_code, concurrent.status_code} <= {202, 409}, (first.text, concurrent.text)
    accepted = {response.json()["run_id"] for response in (first, concurrent) if response.status_code == 202}
    assert len(accepted) == 1
    run_id, = accepted
    replay = start()
    assert replay.status_code == 202 and replay.json()["run_id"] == run_id, replay.text
    with bundle["factory"]() as session:
        run = session.get(ModelRunRow, run_id)
        assert session.get(ConversationTurnRow, bundle["turn"]).run_id == run_id
        assert session.query(ModelRunRow).filter_by(workspace_id=bundle["wid"], request_key=run.request_key).count() == 1
        assert session.query(ModelBudgetReservationRow).filter_by(run_id=run_id).count() == 1
        policy = checked_native_work_policy(run)
        assert policy is not None
        assert policy.quote_sha256 == body["expected_native_quote_sha256"]
        assert policy.reservation_amount == body["confirm_max_reservation_microusd"]
        assert policy.model_call_limit == 4 and policy.max_tool_calls == 3
        assert policy.max_delegations == 0 and policy.max_concurrent_calls == 1
        assert policy.effect == "read"
        original_digest = policy.sha256

    sent = []

    def send(_url, _key, payload, **_kwargs):
        sent.append(payload)
        if len(sent) == 1:
            return proposal(bundle)
        assert payload["messages"][-1]["role"] == "tool"
        return answer(bundle["model"])

    assert dispatch(bundle, run_id, send).state == "completed"
    assert len(sent) == 2
    with bundle["factory"]() as session:
        assert checked_native_work_policy(session.get(ModelRunRow, run_id)).sha256 == original_digest
        budget = session.get(ModelBudgetRow, bundle["wid"])
        assert budget.spent_microusd > 0 and budget.reserved_microusd == 0


@pytest.mark.parametrize("field", ["expected_price_revision", "expected_capacity_revision"])
def test_first_start_replay_rejects_mismatched_reviewed_revision(bundle, field):
    client, route = bundle["client"], bundle["path"] + "/start"
    body = admission(bundle, bundle["grants"])
    accepted = client.post(route, json=body)
    assert accepted.status_code == 202, accepted.text
    run_id = accepted.json()["run_id"]
    try:
        rejected = client.post(route, json={**body, field: body[field] + 1})
        assert rejected.status_code == 409, rejected.text
        assert client.post(route, json=body).json()["run_id"] == run_id
        with bundle["factory"]() as session:
            assert session.get(ConversationTurnRow, bundle["turn"]).run_id == run_id
            assert session.query(ModelBudgetReservationRow).filter_by(run_id=run_id).count() == 1
            assert session.get(ModelRunCallRow, (run_id, 1)) is None
    finally:
        assert client.post(bundle["path"] + "/run/cancel").status_code == 200


def test_project_revocation_blocks_queued_bundle_before_transport(bundle):
    client, wid = bundle["client"], bundle["wid"]
    root = f"/api/workspaces/{wid}"
    project, execution = enroll(client, root, "Authorized policy project")
    conv, turn, _ = thread(client, root, bundle["agent"], project)
    scoped = {**bundle, "turn": turn, "path": f"{conv}/turns/{turn}", "readiness": f"{conv}/readiness"}
    grants = (bundle["issue"]("knowledge.search", project=project),)
    run_id = queue(scoped, grants)
    revoked = client.put(execution + "/executors/local-operator",
                         json={"expected_version": 1, "enabled": False})
    assert revoked.status_code == 200, revoked.text

    def unexpected_send(*_args, **_kwargs):
        pytest.fail("A revoked Project must block its queued provider send")

    assert dispatch(scoped, run_id, unexpected_send).state == "blocked"
    with bundle["factory"]() as session:
        assert session.get(ModelRunCallRow, (run_id, 1)) is None
        budget = session.get(ModelBudgetRow, wid)
        assert budget.spent_microusd == budget.reserved_microusd == 0


def test_reviewed_quote_is_stale_after_price_increase(bundle):
    client, wid, route = bundle["client"], bundle["wid"], bundle["path"]
    confirmed = admission(bundle, bundle["grants"])
    connections = f"/api/workspaces/{wid}/model-connections"
    provider = client.get(connections).json()[0]["id"]
    model = f"{connections}/{provider}/models/{bundle['model_record']}"
    updated = client.put(model + "/pricing", json={
        "expected_revision": 1, "expected_connection_version": 1, "expected_model_version": 1,
        "input_microusd_per_million": 2_000, "output_microusd_per_million": 2_000,
    })
    assert updated.status_code == 200, updated.text
    stale = client.post(route + "/start", json=confirmed)
    assert stale.status_code == 409, stale.text
    refreshed = admission(bundle, bundle["grants"])
    assert refreshed["expected_native_quote_sha256"] != confirmed["expected_native_quote_sha256"]
    assert refreshed["confirm_max_reservation_microusd"] > confirmed["confirm_max_reservation_microusd"]
    with bundle["factory"]() as session:
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
    assert client.post(route + "/start", json=refreshed).status_code == 202
    assert client.post(route + "/run/cancel").status_code == 200


def test_finite_policy_rejects_unreviewed_target_and_delegation_options(bundle):
    client, path = bundle["client"], bundle["path"] + "/start"
    grants = bundle["grants"]
    approved = admission(bundle, grants)
    alternate = bundle["issue"]("knowledge.search")
    assert client.post(path, json={**approved, "tool_grant_ids": [alternate, grants[1]]}).status_code == 409
    assert client.post(path, json={**approved, "target_workspace_id": str(uuid4())}).status_code == 422
    assert client.post(path, json={**approved, "max_delegations": 1}).status_code == 422
    with bundle["factory"]() as session:
        assert session.get(ModelBudgetRow, bundle["wid"]).reserved_microusd == 0
