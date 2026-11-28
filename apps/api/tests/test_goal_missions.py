"""Goal work remains scoped and has the original Mission and Task lifecycle."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, ProgrammingError

from agentic_company.collaboration_worker import process_one as run_adviser
from agentic_company.db import GoalMissionLinkRow, MissionRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.mission_task_worker import process_one as reconcile_advice
from agentic_company.mission_worker import process_one
from test_mission_tasks import agent, new, start
from test_missions import proposal
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def goal_body(name="Verified inventory coverage"):
    return {
        "request_id": str(uuid4()), "title": name, "description": "Review the fictional inventory sample.",
        "metric_name": "Items verified", "metric_unit": "items", "baseline_value": "0",
        "target_value": "10", "direction": "increase", "horizon_on": str(date.today() + timedelta(days=30)),
    }


def create_workspace(client):
    response = client.post("/api/workspaces", json={"name": "Goal work", "blueprint_id": "blank"})
    assert response.status_code == 201, response.text
    return f'/api/workspaces/{response.json()["id"]}'


def create_goal(client, root, name="Verified inventory coverage"):
    response = client.post(root + "/goals", json=goal_body(name))
    assert response.status_code == 201, response.text
    return root + "/goals/" + response.json()["id"]


def test_goal_missions_create_link_page_and_preserve_on_archive(tmp_path):
    url = f"sqlite:///{tmp_path / 'goal-missions.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        root, foreign = create_workspace(client), create_workspace(client)
        goal, second, other = create_goal(client, root), create_goal(client, root, "Other"), create_goal(client, foreign)
        target = goal + "/missions"
        request = {"request_id": str(uuid4()), "objective": "Inventory an approved synthetic fixture"}
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = [pool.submit(client.post, target, json=request) for _ in range(2)]
            one, two = [future.result() for future in responses]
        assert one.status_code == two.status_code == 201
        assert one.json() == two.json()
        draft = one.json()
        assert draft["state"] == "draft"
        assert draft["goal_id"] == goal.rsplit("/", 1)[-1]
        assert client.post(target, json={**request, "objective": "A different inventory check"}).status_code == 409
        assert client.post(second + "/missions", json=request).status_code == 409

        existing = client.post(root + "/missions", json={"objective": "Review previously started work"}).json()
        foreign_mission = client.post(foreign + "/missions", json={"objective": "Review unrelated inventory"}).json()
        assert existing["goal_id"] is None
        assert client.put(target + "/" + foreign_mission["id"]).status_code == 404
        assert client.put(other + "/missions/" + existing["id"]).status_code == 404
        assert client.put(target + "/" + existing["id"]).status_code == 200
        assert client.put(target + "/" + existing["id"]).status_code == 200
        assert client.put(second + "/missions/" + existing["id"]).status_code == 409

        first = client.get(target, params={"limit": 1}).json()
        assert first["items"][0]["id"] == existing["id"]
        after = first["next_cursor"]
        assert client.get(second + "/missions", params={"after": after}).status_code == 422
        page = client.get(target, params={"limit": 1, "after": after}).json()
        assert page["items"][0]["id"] == draft["id"] and page["next_cursor"] is None
        assert {row["goal_id"] for row in client.get(root + "/missions").json()} == {draft["goal_id"]}

        archived = client.put(goal + "/status", json={"expected_version": 1, "status": "archived"})
        assert archived.status_code == 200
        assert client.post(target, json=request).status_code == 201
        assert client.put(target + "/" + existing["id"]).status_code == 200
        assert client.post(target, json={**request, "request_id": str(uuid4())}).status_code == 409
        remaining = client.post(root + "/missions", json={"objective": "Draft for a later Goal"}).json()
        assert client.put(target + "/" + remaining["id"]).status_code == 409
        assert len(client.get(target).json()["items"]) == 2

        with factory() as session:
            session.connection().exec_driver_sql("PRAGMA foreign_keys=ON")
            assert len(session.scalars(select(MissionRow).where(
                MissionRow.workspace_id == draft["workspace_id"])).all()) == 3
            session.add(GoalMissionLinkRow(workspace_id=draft["workspace_id"],
                goal_id=other.rsplit("/", 1)[-1], mission_id=remaining["id"], linked_by_principal_id="fixture"))
            with pytest.raises(IntegrityError):
                session.commit()
    engine.dispose()


def test_goal_shows_only_reviewed_work_with_evidence_and_keeps_measurement(tmp_path):
    url = f"sqlite:///{tmp_path / 'goal-evidence.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        root = create_workspace(client)
        goal = create_goal(client, root)
        target = goal + "/missions"
        created = client.post(target, json={"request_id": str(uuid4()), "objective": "Verify sample inventory counts"})
        assert created.status_code == 201, created.text
        mission = created.json()
        path = root + "/missions/" + mission["id"]
        prior_progress = client.get(goal + "/progress").json()
        queued = client.post(path + "/plan").json()
        assert queued["goal_id"] == mission["goal_id"]
        assert process_one(factory, url, runner=lambda *_: proposal().model_dump())
        proposed = client.get(path).json()
        assert proposed["goal_id"] == mission["goal_id"]
        assert client.post(path + "/approve", json={"expected_plan_sha256": proposed["plan_sha256"]}).status_code == 200

        org = root + "/organization"
        owner, specialist = agent(client, org, "Owner"), agent(client, org, "Independent specialist")
        tasks = path + "/tasks"
        task = start(client, tasks, new(client, tasks, "check-sample", owner=owner)).json()
        task_url = tasks + "/" + task["id"]
        queued = client.post(task_url + "/consult", json={
            "request_key": "goal-evidence-test-001", "expected_version": task["version"], "to_agent_id": specialist,
            "purpose": "Count the sample items", "expected_result": "Document the verified sample count",
        })
        assert queued.status_code == 202, queued.text
        assert run_adviser(factory, url, adviser=lambda *_: {"answer": "The synthetic inventory contains 7 items."})
        assert reconcile_advice(factory)
        unreviewed = client.get(task_url).json()
        assert unreviewed["state"] == "review_ready"
        assert client.get(target).json()["items"][0]["latest_reviewed_task"] is None
        reviewed = client.post(task_url + "/review", json={
            "expected_version": unreviewed["version"], "decision": "accepted", "note": "Checked against fixture counts",
        })
        assert reviewed.status_code == 200, reviewed.text
        result = client.get(target).json()["items"][0]["latest_reviewed_task"]
        assert result["id"] == task["id"] and result["evidence_sha256"] == reviewed.json()["evidence_sha256"]
        assert result["review_level"] == "advisory_only"
        assert client.get(goal + "/progress").json() == prior_progress
    engine.dispose()


def test_goal_missions_permissions(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, "viewer", "viewer")
    admin = {"Authorization": "Bearer " + token()}
    viewer = {"Authorization": "Bearer " + token("viewer")}
    root = f"/api/workspaces/{wid}"
    goal = client.post(root + "/goals", json=goal_body(), headers=admin).json()
    path = root + "/goals/" + goal["id"] + "/missions"
    assert client.get(path, headers=viewer).json()["items"] == []
    assert client.post(path, headers=viewer, json={
        "request_id": str(uuid4()), "objective": "A user without editing access",
    }).status_code == 403
    assert client.put(path + "/" + str(uuid4()), headers=viewer).status_code == 403


@pytest.mark.skipif(not all(os.getenv(f"AGENTIC_COMPANY_TEST_DB_{role}_URL") for role in ("API", "PLANNER")),
                    reason="Disposable API and Planner PostgreSQL roles are required")
def test_goal_missions_are_api_managed_under_postgres_roles(monkeypatch):
    api_url = os.environ["AGENTIC_COMPANY_TEST_DB_API_URL"]
    planner_url = os.environ["AGENTIC_COMPANY_TEST_DB_PLANNER_URL"]
    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with TestClient(create_app(api_url)) as client:
        root = create_workspace(client)
        goal = create_goal(client, root)
        created = client.post(goal + "/missions", json={
            "request_id": str(uuid4()), "objective": "Audit the sample without external changes",
        })
        assert created.status_code == 201, created.text
        mission = created.json()
        assert client.get(goal + "/missions").json()["items"][0]["id"] == mission["id"]
        assert client.get(root + "/missions/" + mission["id"]).json()["goal_id"] == mission["goal_id"]

    engine, factory = make_session_factory(planner_url, expected_role="agentic_company_planner_worker")
    try:
        with factory() as session:
            assert session.scalar(text("SELECT count(*) FROM missions")) >= 1
            with pytest.raises(ProgrammingError):
                session.execute(text("SELECT mission_id FROM goal_mission_links"))
    finally:
        engine.dispose()
