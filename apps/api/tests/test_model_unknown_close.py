"""An admin can conservatively close an ambiguous reservation without inventing success."""
import json
from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.db import ModelBudgetReservationRow, ModelBudgetRow, ModelRunRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.model_run_calls import start_model_call
from agentic_company.model_runs import claim_model_dispatch, mark_model_outcome_unknown, prepare_model_run, prepare_priced_model_run
from agentic_company.model_unknown_close import ModelUnknownCloseRow
from agentic_company.run_events import ModelRunStateEventRow
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_admin_full_charge_is_idempotent_and_run_remains_unknown(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'unknown-close.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, _, _ = setup(client)
        engine, factory = make_session_factory(url)
        try:
            with factory.begin() as session:
                run_id = prepare_model_run(session, wid, str(uuid4()), agent, 40).id
            with factory.begin() as session:
                assert claim_model_dispatch(session, wid, run_id, track_calls=True)
            with factory.begin() as session:
                start_model_call(session, wid, run_id, 1)
            with factory.begin() as session:
                assert mark_model_outcome_unknown(session, wid, run_id)
                run = session.get(ModelRunRow, run_id)
                run.config_snapshot_json = json.dumps({
                    **json.loads(run.config_snapshot_json), "api_key": "fixture-private-value",
                })
            path = f"/api/workspaces/{wid}/model-runs/{run_id}/close-unknown"
            listing = f"/api/workspaces/{wid}/model-runs/unknown"
            before = client.get(listing)
            assert before.status_code == 200 and len(before.json()["items"]) == 1
            item = before.json()["items"][0]
            assert item["run_id"] == run_id and item["run_version"] == 3
            assert item["reservation_state"] == "reserved"
            assert item["model"] == {"provider_kind": "nine_router", "model_id": "cx/example-model"}
            assert len(item["model_calls"]) == 1
            call, = item["model_calls"]
            assert (call["sequence"], call["state"]) == (1, "unknown")
            assert call["started_at"] and call["finished_at"] is None
            assert call["input_tokens"] is None and call["output_tokens"] is None
            assert "fixture-private-value" not in before.text
            assert {key: item[key] for key in ("reserved_microusd", "charge_source", "first_usage_recorded")} == {
                "reserved_microusd": 40, "charge_source": None,
                "first_usage_recorded": False}
            body = {"request_id": str(uuid4()), "expected_run_version": 3,
                    "confirm_charge_full_reservation": True}
            assert client.post(path, json={**body,
                "confirm_charge_full_reservation": False}).status_code == 422
            assert client.post(path, json={**body,
                "expected_run_version": 2}).status_code == 409
            closed = client.post(path, json=body)
            assert closed.status_code == 200, closed.text
            assert closed.json()["state"] == "unknown"
            assert closed.json()["source"] == "conservative_declared_max"
            assert closed.json()["charged_microusd"] == 40
            assert client.post(path, json=body).json() == closed.json()
            assert client.post(path, json={**body,
                "request_id": str(uuid4())}).status_code == 409
            after = client.get(listing).json()["items"][0]
            assert after["reservation_state"] == "settled"
            assert after["charge_source"] == "conservative_declared_max"
            with factory() as session:
                run = session.get(ModelRunRow, run_id)
                budget = session.get(ModelBudgetRow, wid)
                reservation = session.query(ModelBudgetReservationRow).filter_by(run_id=run_id).one()
                assert run.state == "unknown" and run.version == 4
                assert budget.reserved_microusd == 0 and budget.spent_microusd == 40
                assert reservation.state == "settled" and reservation.actual_microusd == 40
                assert session.get(ModelUnknownCloseRow, run_id).charged_microusd == 40
                assert session.query(ModelRunStateEventRow).filter_by(run_id=run_id).count() == 4
        finally:
            engine.dispose()


def test_unknown_close_is_admin_only_and_workspace_scoped(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, "Other")
    owner = {"Authorization": "Bearer " + token()}
    editor = {"Authorization": "Bearer " + token("editor")}
    grant(client, token, wid, "editor", "editor")
    run_id = str(uuid4())
    agent = client.post(f"/api/workspaces/{wid}/organization/agents", headers=owner,
        json={"name": "Reader", "role": "Tester"}).json()["id"]
    with app.state.security.factory.begin() as session:
        session.add(ModelBudgetRow(workspace_id=wid, limit_microusd=100,
            reserved_microusd=40, spent_microusd=0, version=1))
        session.add(ModelRunRow(id=run_id, workspace_id=wid, request_key=str(uuid4()),
            agent_id=agent, budget_microusd=40, config_snapshot_json="{}",
            state="unknown", version=3))
        session.add(ModelBudgetReservationRow(workspace_id=wid, run_id=run_id,
            reserved_microusd=40, state="reserved"))
    body = {"request_id": str(uuid4()), "expected_run_version": 3,
            "confirm_charge_full_reservation": True}
    path = f"/api/workspaces/{wid}/model-runs/{run_id}/close-unknown"
    listing = f"/api/workspaces/{wid}/model-runs/unknown"
    assert client.get(listing, headers=editor).status_code == 403
    item = client.get(listing, headers=owner).json()["items"][0]
    assert item["run_id"] == run_id and item["model"] is None and item["model_calls"] == []
    assert client.get(listing.replace(wid, other), headers=owner).json()["items"] == []
    assert client.post(path, headers=editor, json=body).status_code == 403
    assert client.post(path.replace(wid, other), headers=owner, json=body).status_code == 404
    assert client.post(path, json=body).status_code == 401
    reconcile = path.replace("close-unknown", "reconcile-unknown")
    receipt = {"request_id": str(uuid4()), "expected_run_version": 3, "currency": "USD",
               "confirm_reviewed_receipt": True, "evidence_sha256": "a" * 64,
               "calls": [{"sequence": 1, "input_tokens": 0, "output_tokens": 0}]}
    assert client.post(reconcile, headers=editor, json=receipt).status_code == 403
    assert client.post(reconcile.replace(wid, other), headers=owner, json=receipt).status_code == 404
    assert client.post(reconcile, json=receipt).status_code == 401
    assert client.post(reconcile, headers=owner, json=receipt).status_code == 409
    assert client.post(path, headers=owner, json=body).status_code == 200


def test_reviewed_usage_prices_all_calls_without_completing_the_run(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'reviewed-usage.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, connections, provider, model = setup(client)
        pricing = f"{connections}/{provider['id']}/models/{model['id']}/pricing"
        rate = {"input_microusd_per_million": 1_000_000, "output_microusd_per_million": 2_000_000,
                "expected_revision": 0, "expected_model_version": 1, "expected_connection_version": 1}
        assert client.put(pricing, json=rate).is_success
        engine, factory = make_session_factory(url)
        try:
            with factory.begin() as session:
                run = prepare_priced_model_run(session, wid, str(uuid4()), agent, 10, 10)
                run_id = run.id
            with factory.begin() as session:
                assert claim_model_dispatch(session, wid, run_id, track_calls=True)
            with factory.begin() as session:
                start_model_call(session, wid, run_id, 1)
            with factory.begin() as session:
                assert mark_model_outcome_unknown(session, wid, run_id)
            assert client.put(pricing, json={**rate, "expected_revision": 1,
                "input_microusd_per_million": 10_000_000}).is_success

            path = f"/api/workspaces/{wid}/model-runs/{run_id}/reconcile-unknown"
            body = {"request_id": str(uuid4()), "expected_run_version": 3, "currency": "USD",
                    "confirm_reviewed_receipt": True, "evidence_sha256": "a" * 64,
                    "calls": [{"sequence": 1, "input_tokens": 11, "output_tokens": 3}]}
            call = body["calls"][0]
            assert client.post(path, json={**body, "calls": [{**call, "sequence": 2}]}).status_code == 409
            assert client.post(path, json={**body, "currency": "codex_credit"}).status_code == 409
            assert client.post(path, json={**body, "confirm_reviewed_receipt": False}).status_code == 422
            assert client.post(path, json={**body, "expected_run_version": 2}).status_code == 409
            result = client.post(path, json=body)
            assert result.is_success, result.text
            assert result.json()["charged_microusd"] == 17
            assert result.json()["state"] == "unknown"
            assert result.json()["source"] == "operator_reviewed_usage"
            assert client.post(path, json=body).json() == result.json()
            assert client.post(path, json={**body, "evidence_sha256": "b" * 64}).status_code == 409
            assert client.post(path, json={**body, "request_id": str(uuid4())}).status_code == 409
            item, = client.get(f"/api/workspaces/{wid}/model-runs/unknown").json()["items"]
            assert item["reviewed_receipt"]["calls"] == body["calls"]
            assert item["model_calls"][0]["state"] == "unknown"
            with factory() as session:
                run = session.get(ModelRunRow, run_id)
                budget = session.get(ModelBudgetRow, wid)
                assert run.state == "unknown" and run.input_tokens_used is None
                assert budget.reserved_microusd == 0 and budget.spent_microusd == 17
        finally:
            engine.dispose()
