"""Business state and durable-queue tests with an injected deterministic planner.

No test injects a fake model into the HTTP API and runtime has no fake fallback.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import update

from agentic_company.db import MissionPlanningJobRow, MissionRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.mission_graph import PlanDraft, build_planning_graph
from agentic_company.mission_worker import claim_job, finalize_job, process_one, recover_expired


def proposal():
    return PlanDraft(
        summary="Investigate and fix the checkout regression with repeatable tests.",
        steps=["Reproduce checkout issue", "Patch only the affected files", "Run the regression suite"],
        acceptance_criteria=["Issue reproduced first", "Regression tests pass"],
        open_questions=["Is staging deployment approved?"],
    )


def workspace_and_mission(client):
    w = client.post("/api/workspaces", json={"name": "Example Team", "blueprint_id": "collaborative-team"}).json()
    base = f'/api/workspaces/{w["id"]}/missions'
    result = client.post(base, json={"objective": "Investigate a broken WooCommerce checkout"})
    assert result.status_code == 201
    return w["id"], base, result.json()["id"]


def test_langgraph_runs_graph_and_saves_checkpoint():
    saver = InMemorySaver()
    calls = []
    graph = build_planning_graph(lambda objective, name: (calls.append((objective, name)) or proposal()), saver)
    config = {"configurable": {"thread_id": "test-mission-1"}}
    result = graph.invoke({"objective": "Fix WooCommerce checkout issue", "workspace_name": "Alder Shop"}, config)
    assert result["proposal"]["summary"].startswith("Investigate")
    assert calls == [("Fix WooCommerce checkout issue", "Alder Shop")]
    assert graph.get_state(config).values["proposal"]["steps"][0] == "Reproduce checkout issue"


def test_queue_then_worker_proposes_with_exact_mission_and_idempotency(tmp_path: Path):
    url = f"sqlite:///{tmp_path / 'missions.db'}"
    engine, factory = make_session_factory(url)
    calls = []
    with TestClient(create_app(url)) as client:
        wid, base, mid = workspace_and_mission(client)
        target = f"{base}/{mid}"
        first = client.post(target + "/plan")
        assert first.status_code == 202
        assert first.json()["state"] == "queued"
        assert first.json()["attempts"] == 0
        assert client.post(target + "/plan").json()["state"] == "queued"
        assert process_one(factory, url, runner=lambda mission_id, objective, name: (
            calls.append((mission_id, objective, name)) or proposal().model_dump()
        ))
        assert not process_one(factory, url, runner=lambda *_: (_ for _ in ()).throw(AssertionError("extra model call")))
        result = client.get(target).json()
        assert result["state"] == "proposed"
        assert result["attempts"] == 1
        assert result["proposal"]["steps"] == proposal().steps
        assert client.post(target + "/plan").json()["attempts"] == 1
        assert calls == [(mid, "Investigate a broken WooCommerce checkout", "Example Team")]
        assert client.get(base).json()[0]["state"] == "proposed"
    engine.dispose()


def test_missing_model_does_not_forge_a_plan_and_has_bounded_manual_retries(tmp_path: Path):
    url = f"sqlite:///{tmp_path / 'missions.db'}"
    engine, factory = make_session_factory(url)
    def missing(*_):
        raise RuntimeError("MODEL_NOT_CONFIGURED")
    with TestClient(create_app(url)) as client:
        _wid, base, mid = workspace_and_mission(client)
        target = f"{base}/{mid}"
        for attempt in (1, 2, 3):
            assert client.post(target + "/plan").status_code == 202
            assert process_one(factory, url, runner=missing)
            result = client.get(target).json()
            assert result["state"] == "blocked"
            assert result["proposal"] is None
            assert result["error_code"] == "MODEL_NOT_CONFIGURED"
            assert result["attempts"] == attempt
        assert client.post(target + "/plan").status_code == 409
    engine.dispose()


def test_malformed_plan_stays_failed_without_completion_evidence(tmp_path: Path):
    url = f"sqlite:///{tmp_path / 'missions.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        _wid, base, mid = workspace_and_mission(client)
        assert client.post(f"{base}/{mid}/plan").status_code == 202
        assert process_one(factory, url, runner=lambda *_: {"summary": "done", "steps": [], "acceptance_criteria": []})
        result = client.get(f"{base}/{mid}").json()
        assert result["state"] == "failed"
        assert result["error_code"] == "PLANNING_FAILED"
        assert result["proposal"] is None
    engine.dispose()


def test_missions_are_strictly_workspace_scoped():
    with TestClient(create_app("sqlite:///:memory:")) as client:
        a = client.post("/api/workspaces", json={"name": "Workspace A", "blueprint_id": "blank"}).json()["id"]
        b = client.post("/api/workspaces", json={"name": "Workspace B", "blueprint_id": "blank"}).json()["id"]
        mid = client.post(f"/api/workspaces/{a}/missions", json={"objective": "Research Python test configuration"}).json()["id"]
        assert client.get(f"/api/workspaces/{b}/missions/{mid}").status_code == 404
        assert client.post(f"/api/workspaces/{b}/missions/{mid}/plan").status_code == 404
        assert client.post(f"/api/workspaces/{b}/missions", json={"objective": "too short"}).status_code == 422
        assert client.get(f"/api/workspaces/{b}/missions").json() == []


def test_worker_claim_is_exclusive_and_stale_result_is_fenced(tmp_path: Path):
    url = f"sqlite:///{tmp_path / 'missions.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        _wid, base, mid = workspace_and_mission(client)
        target = f"{base}/{mid}"
        client.post(target + "/plan")
        initial = datetime.now(timezone.utc)
        first = claim_job(factory, now=initial)
        assert first and first[0] == mid
        assert claim_job(factory, now=initial) is None
        with factory() as session:
            assert session.get(MissionRow, mid).attempts == 1
            assert session.get(MissionPlanningJobRow, mid).claim_token == first[1]
        assert recover_expired(factory, now=initial + timedelta(seconds=121)) == 1
        assert client.get(target).json()["state"] == "interrupted"
        assert not finalize_job(factory, mid, first[1], proposal=proposal())
        assert client.get(target).json()["proposal"] is None
        assert client.post(target + "/plan").status_code == 202
        assert process_one(factory, url, runner=lambda *_: proposal().model_dump())
        assert client.get(target).json()["state"] == "proposed"
        assert client.get(target).json()["attempts"] == 2
    engine.dispose()


def test_api_restart_does_not_invalidate_a_live_planning_worker(tmp_path: Path):
    url = f"sqlite:///{tmp_path / 'restart.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        _wid, base, mid = workspace_and_mission(client)
        target = f"{base}/{mid}"
        client.post(target + "/plan")
        claim = claim_job(factory)
        assert claim is not None
        assert client.get(target).json()["state"] == "planning"
    # Restarting the API does not mark a running worker interrupted.
    with TestClient(create_app(url)) as client:
        assert client.get(target).json()["state"] == "planning"
        assert finalize_job(factory, mid, claim[1], proposal=proposal())
        assert client.get(target).json()["state"] == "proposed"
    engine.dispose()


def test_planning_errors_are_sanitized(tmp_path: Path):
    url = f"sqlite:///{tmp_path / 'missions.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        _wid, base, mid = workspace_and_mission(client)
        client.post(f"{base}/{mid}/plan")
        def bad(*_):
            raise RuntimeError("api-key-secret-not-for-logs")
        assert process_one(factory, url, runner=bad)
        data = client.get(f"{base}/{mid}").json()
        assert data["error_code"] == "PLANNING_FAILED"
        assert "api-key" not in str(data)
    engine.dispose()
