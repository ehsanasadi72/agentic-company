"""Restrict native model reservations by Workspace, Agent and Project."""
import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from agentic_company.db import ConversationTurnRow, ModelBudgetReservationRow, ModelRunRow
from agentic_company.main import create_app
from agentic_company.model_runs import (
    cancel_unstarted_model_run, claim_model_dispatch, mark_model_outcome_unknown, prepare_model_run,
)
from test_mission_tasks import agent
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup as configure_model
from test_project_execution import enroll, start, thread
from test_workspace_invitations import parallel


@pytest.fixture
def quota_workspace(tmp_path, monkeypatch, master_key):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    app = create_app(api_url or f"sqlite:///{tmp_path / 'quota.db'}")
    with TestClient(app) as client:
        wid, first, connections, provider, model = configure_model(client)
        root = f"/api/workspaces/{wid}"
        agents = [first]
        for position in range(4):
            current = agent(client, root + "/organization", f"Quota fixture {position}")
            bound = client.put(f"{connections}/agent-bindings/{current}", json={"expected_version": 0,
                "model_id": model["id"], "expected_model_version": 1, "expected_connection_version": 1})
            assert bound.status_code == 200, bound.text
            agents.append(current)
        model_route = f"{connections}/{provider['id']}/models/{model['id']}"
        pins = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
        capacity = client.put(model_route + "/capacity", json={**pins, "context_tokens": 4096,
            "output_tokens": 128, "source_kind": "operator_contract"})
        assert capacity.status_code == 200, capacity.text
        yield client, app.state.security.factory, wid, root, agents, connections, model_route, pins


@pytest.mark.parametrize(("scope", "limit"), [("workspace", 64), ("agent", 16), ("project", 32)])
@pytest.mark.parametrize("unit", ["USD", "codex_credit"])
def test_scoped_limit_serializes_chat_admission_and_preserves_a_replay(quota_workspace, scope, limit, unit):
    client, factory, wid, root, agents, connections, model_route, pins = quota_workspace
    credit = unit == "codex_credit"
    rates = "microcredits" if credit else "microusd"
    model_price = client.put(model_route + "/pricing", json={**pins, f"input_{rates}_per_million": 1000,
        f"output_{rates}_per_million": 1000})
    assert model_price.status_code == 200, model_price.text
    budget_path = connections + "/budget-policy/current"
    budget = client.put(budget_path, json={"expected_version": 1, f"limit_{rates}": 10_000})
    assert budget.status_code == 200, budget.text

    project_id = None
    if scope == "project":
        project_id, execution = enroll(client, root, "Limited project", limit=10_000)
        if credit:
            funded = client.put(execution + "/budget", json={"expected_version": 1, "limit_microcredits": 10_000})
            assert funded.status_code == 200, funded.text
    other = client.post("/api/workspaces", json={"name": "Unrelated quota fixture", "blueprint_id": "blank"})
    assert other.status_code == 201, other.text
    other_id = other.json()["id"]

    selected = agents[:1] if scope == "agent" else agents
    candidates = [thread(client, root, current, project_id) for current in (selected[0], selected[-1])]
    quotes = [client.get(path + "/readiness").json() for path, _, _ in candidates]
    assert all(quote["ready"] for quote in quotes), quotes
    bodies = [{"expected_capacity_revision": quote["capacity_revision"], "expected_price_revision": quote["price_revision"],
               f"confirm_max_reservation_{rates}": quote[f"max_reservation_{rates}"]} for quote in quotes]

    pending = []
    try:
        # Fill through the common real admission path before exercising the last slot via HTTP.
        for index in range(limit - 1):
            current = selected[index % len(selected)]
            project = ({"advisory_project_binding": (project_id, 1)} if project_id else {})
            with factory.begin() as session:
                pending.append(prepare_model_run(session, wid, str(uuid4()), current, 1, unit=unit, **project).id)

        with factory.begin() as session:
            assert claim_model_dispatch(session, wid, pending[0])
        with factory.begin() as session:
            assert mark_model_outcome_unknown(session, wid, pending[0])
        original = set(pending)
        first, second = parallel(
            lambda: start(client, *candidates[0][:2], body=bodies[0])[0],
            lambda: start(client, *candidates[1][:2], body=bodies[1])[0],
        )
        assert sorted((first.status_code, second.status_code)) == [202, 409], (first.text, second.text)
        winner = 0 if first.status_code == 202 else 1
        loser = 1 - winner
        run_id = (first, second)[winner].json()["run_id"]
        pending.append(run_id)
        blocker = f"{scope.upper()}_MODEL_QUOTA_EXCEEDED"
        loser_path, loser_turn, _ = candidates[loser]
        denied = client.get(loser_path + "/readiness").json()
        assert denied["ready"] is False and denied["setup_blocker"] == blocker, denied
        replayed, _ = start(client, *candidates[winner][:2], body=bodies[winner])
        assert replayed.status_code == 202 and replayed.json()["run_id"] == run_id, replayed.text

        with factory() as session:
            remaining = session.query(ModelBudgetReservationRow).filter_by(workspace_id=wid, state="reserved").all()
            assert {row.run_id for row in remaining} == original | {run_id}
            assert session.query(ModelRunRow).filter_by(workspace_id=wid).count() == limit
            assert session.get(ConversationTurnRow, loser_turn).run_id is None
            assert session.get(ModelRunRow, pending[0]).state == "unknown"
            if credit:
                assert all(row.reserved_microcredits > 0 and row.reserved_microusd == 0 for row in remaining)
            else:
                assert all(row.reserved_microusd > 0 and row.reserved_microcredits is None for row in remaining)

        operations = client.get(root + "/operations")
        assert operations.status_code == 200, operations.text
        summary = operations.json()["native_model_quota"]
        assert summary["outstanding_reservations"] == limit
        assert summary["agents"]["peak_outstanding"] <= 16
        assert summary["projects"]["peak_outstanding"] == (limit if scope == "project" else 0)
        assert not any(current in operations.text for current in agents)
        if project_id:
            assert project_id not in operations.text
            other_project, execution = enroll(client, root, "Unaffected project", limit=10_000)
            if credit:
                funded = client.put(execution + "/budget", json={"expected_version": 1, "limit_microcredits": 10_000})
                assert funded.status_code == 200, funded.text
            isolated, _, _ = thread(client, root, agents[0], other_project)
            assert client.get(isolated + "/readiness").json()["ready"] is True
        other_ops = client.get(f"/api/workspaces/{other_id}/operations").json()
        assert other_ops["native_model_quota"]["outstanding_reservations"] == 0

        with factory.begin() as session:
            assert not cancel_unstarted_model_run(session, wid, pending[0])
        released = pending.pop(1)
        for _ in range(2):
            with factory.begin() as session:
                cancel_unstarted_model_run(session, wid, released)
        freed = client.get(root + "/operations").json()["native_model_quota"]
        assert freed["outstanding_reservations"] == limit - 1
        admitted, _ = start(client, loser_path, loser_turn, body=bodies[loser])
        assert admitted.status_code == 202, admitted.text
        pending.append(admitted.json()["run_id"])
    finally:
        for run in pending:
            with factory.begin() as session:
                cancel_unstarted_model_run(session, wid, run)
