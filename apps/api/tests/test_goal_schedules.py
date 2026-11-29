"""Check-ins materialize once, survive worker restarts and preserve Goal review."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from agentic_company import goal_schedules, goal_schedule_worker
from agentic_company.db import make_session_factory
from agentic_company.goal_schedule_worker import process_scheduled_goal
from agentic_company.main import create_app
from test_goals import goal_payload
from test_knowledge_sources import source
from test_security import grant, secured, signing_key, workspace  # noqa: F401

FIRST = datetime(2027, 3, 13, 14, 30, tzinfo=timezone.utc)


def create_goal(client, *, headers=None, workspace_id=None, horizon="2027-03-15"):
    if not workspace_id:
        response = client.post("/api/workspaces", json={"name": "Check-in company", "blueprint_id": "blank"})
        assert response.status_code == 201, response.text
        workspace_id = response.json()["id"]
    root = f"/api/workspaces/{workspace_id}"
    result = client.post(root + "/goals", headers=headers, json=goal_payload(horizon_on=horizon))
    assert result.status_code == 201, result.text
    return root, root + "/goals/" + result.json()["id"]


def schedule_body(**changes):
    return {"expected_version":0, "every_days":1, "starts_at":"2027-03-13T09:30:00-05:00",
            "enabled":True, **changes}


def check_ins(client, route, **kwargs):
    response = client.get(route + "/schedule/check-ins", **kwargs)
    assert response.status_code == 200, response.text
    return response.json()


def test_restart_recovers_each_utc_slot_exactly_once_with_role_boundaries(tmp_path, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    coordinator_url = os.getenv("AGENTIC_COMPANY_TEST_DB_TASK_COORDINATOR_URL")
    assert bool(api_url) == bool(coordinator_url)
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    url = api_url or f"sqlite:///{tmp_path / 'durable.db'}"
    role = "agentic_company_task_coordinator" if coordinator_url else None
    monkeypatch.setattr(goal_schedules, "utcnow", lambda: FIRST)
    with TestClient(create_app(url)) as client:
        root, goal = create_goal(client)
        schedule = goal + "/schedule"
        assert client.get(schedule).json() is None
        assert client.put(schedule, json=schedule_body(starts_at="2027-03-13T14:30:00")).status_code == 422
        saved = client.put(schedule, json=schedule_body())
        assert saved.status_code == 200, saved.text
        assert datetime.fromisoformat(saved.json()["next_due_at"]) == FIRST
        assert client.put(schedule, json=schedule_body()).json() == saved.json()
        assert client.put(schedule, json=schedule_body(every_days=2)).status_code == 409
        first_engine, factory = make_session_factory(coordinator_url or url, expected_role=role)
        try:
            assert not process_scheduled_goal(factory, secured=False, now=lambda: FIRST - timedelta(seconds=1))
            if coordinator_url:
                with ThreadPoolExecutor(max_workers=6) as pool:
                    def tick(_index):
                        return process_scheduled_goal(factory, secured=False, now=lambda: FIRST)
                    assert sum(pool.map(tick, range(6))) == 1
            else:
                assert process_scheduled_goal(factory, secured=False, now=lambda: FIRST)
                assert not process_scheduled_goal(factory, secured=False, now=lambda: FIRST)
        finally:
            first_engine.dispose()
        engine, factory = make_session_factory(coordinator_url or url, expected_role=role)
        try:
            after_outage = lambda: FIRST + timedelta(days=5)
            assert process_scheduled_goal(factory, secured=False, now=after_outage)
            assert process_scheduled_goal(factory, secured=False, now=after_outage)
            assert not process_scheduled_goal(factory, secured=False, now=after_outage)
            assert client.get(schedule).json()["next_due_at"] is None
            assert client.put(schedule, json=schedule_body()).json()["next_due_at"] is None
            page = check_ins(client, goal, params={"limit":2})
            older = check_ins(client, goal, params={"after":page["next_cursor"]})
            rows = page["items"] + older["items"]
            assert len({row["task_id"] for row in rows}) == len(rows) == 3
            assert [row["scheduled_for"][5:16] for row in rows] == ["03-15T14:30", "03-14T14:30", "03-13T14:30"]
            for row in rows:
                task = client.get(root + "/manual-tasks/" + row["task_id"]).json()
                assert task["owner_is_current_user"] and task["state"] == "pending"
                assert task["due_on"] == row["scheduled_for"][:10]
            linked = client.get(root + "/manual-tasks", params={"goal_id":goal.rsplit("/",1)[1]}).json()["items"]
            assert {item["id"] for item in linked} == {row["task_id"] for row in rows}
            assert client.get(goal+"/progress").json()["review_state"] == "no_observation"
            if coordinator_url:
                for sql in ("UPDATE goal_schedules SET enabled=false",
                            "UPDATE goal_check_ins SET observation_id=NULL",
                            "SELECT id FROM goal_observations"):
                    with engine.connect() as connection, pytest.raises(ProgrammingError):
                        connection.execute(text(sql))
        finally:
            engine.dispose()


def test_rollback_pause_and_goal_archive_prevent_duplicate_or_unauthorized_work(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'recovery.db'}"
    app = create_app(url)
    factory = app.state.security.factory
    monkeypatch.setattr(goal_schedules, "utcnow", lambda: FIRST)
    with TestClient(app) as client:
        root, goal = create_goal(client, horizon="2027-03-31")
        path = goal + "/schedule"
        assert client.put(path, json=schedule_body()).status_code == 200
        insert_event = goal_schedule_worker.event

        def fail(*_args):
            raise RuntimeError("interrupted before committing scheduled work")

        with monkeypatch.context() as patch:
            patch.setattr(goal_schedule_worker, "event", fail)
            with pytest.raises(RuntimeError, match="interrupted"):
                process_scheduled_goal(factory, secured=False, now=lambda: FIRST)
        assert check_ins(client, goal)["items"] == []
        assert client.get(root + "/manual-tasks").json()["items"] == []
        assert goal_schedule_worker.event is insert_event
        assert process_scheduled_goal(factory, secured=False, now=lambda: FIRST)
        assert client.put(path, json=schedule_body(enabled=False, expected_version=1)).status_code == 200
        resumed = FIRST + timedelta(days=3)
        monkeypatch.setattr(goal_schedules, "utcnow", lambda: resumed)
        assert not process_scheduled_goal(factory, secured=False, now=lambda: resumed)
        assert client.put(path, json=schedule_body(expected_version=2)).status_code == 200
        assert client.put(goal+"/status", json={"expected_version":1,"status":"archived"}).status_code == 200
        assert not process_scheduled_goal(factory, secured=False, now=lambda: resumed)
        assert client.put(goal+"/status", json={"expected_version":2,"status":"active"}).status_code == 200
        assert process_scheduled_goal(factory, secured=False, now=lambda: resumed)
        assert not process_scheduled_goal(factory, secured=False, now=lambda: resumed)
        assert [item["scheduled_for"][:10] for item in check_ins(client, goal)["items"]] == ["2027-03-16","2027-03-13"]


def test_scheduled_report_uses_independent_review_and_current_citation(secured, monkeypatch):
    client, app, token, _ = secured
    wid = workspace(client, token)
    reporter = {"Authorization":"Bearer " + token("owner")}
    peer = {"Authorization":"Bearer " + token("peer")}
    reviewer = {"Authorization":"Bearer " + token("reviewer")}
    admin = {"Authorization":"Bearer " + token()}
    grant(client, token, wid, "owner", "editor")
    grant(client, token, wid, "peer", "editor")
    grant(client, token, wid, "reviewer", "reviewer")
    factory = app.state.security.factory
    monkeypatch.setattr(goal_schedules, "utcnow", lambda: FIRST)
    root, goal = create_goal(client, headers=reporter, workspace_id=wid)
    schedule = goal + "/schedule"
    assert client.put(schedule, headers=peer, json=schedule_body()).status_code == 403
    assert client.put(schedule, headers=reporter, json=schedule_body()).status_code == 200
    grant(client, token, wid, "owner", "viewer")
    assert not process_scheduled_goal(factory, secured=True, now=lambda: FIRST)
    grant(client, token, wid, "owner", "editor")
    assert process_scheduled_goal(factory, secured=True, now=lambda: FIRST)
    check_id = check_ins(client, goal, headers=reporter)["items"][0]["id"]
    report_path = schedule + f"/check-ins/{check_id}/report"
    body = {"request_id":str(uuid4()), "measured_value":"10.875", "evidence_note":"Return count from the verified sample."}
    assert client.post(report_path, headers=peer, json=body).status_code == 403
    result = client.post(report_path, headers=reporter, json=body)
    assert result.status_code == 201, result.text
    oid = result.json()["id"]
    assert result.json()["verification"] == "unverified"
    assert client.post(report_path, headers=reporter, json=body).json()["id"] == oid
    assert client.get(goal+f"/observations/{oid}", headers=reviewer).json()["id"] == oid
    assert client.post(report_path, headers=reporter, json={**body, "measured_value":"11"}).status_code == 409
    assert client.post(goal+"/observations", headers=reporter, json=body).status_code == 409
    assert check_ins(client, goal, headers=reporter)["items"][0]["observation_id"] == oid
    pending = client.get(goal+"/progress", headers=reporter).json()
    assert pending["observation_id"] == oid and pending["review_state"] == "awaiting_review"
    assert pending["progress_percent"] is None
    other_root, foreign_goal = create_goal(client, headers=reporter, workspace_id=wid)
    assert other_root == root
    assert client.post(report_path.replace(goal, foreign_goal), headers=reporter, json=body).status_code == 404
    assert client.get(foreign_goal+f"/observations/{oid}", headers=reviewer).status_code == 404
    knowledge = root + "/knowledge/sources"
    created = client.post(knowledge, headers=admin, json=source(
        "Return count", "Measured returns 10.875 percent.", "workspace"))
    assert created.status_code == 201, created.text
    hit = client.get(root+"/knowledge/search", headers=reviewer, params={"q":"Measured returns"}).json()["items"][0]
    citation = {key:hit[key] for key in ("source_id","revision","content_sha256","start","end","quote")}
    review = client.post(goal+f"/observations/{oid}/reviews", headers=reviewer, json={
        "request_id":str(uuid4()), "expected_review_version":0, "verdict":"accepted",
        "reason":"Verified the recorded measure against the shared sample.", "citation":citation})
    assert review.status_code == 201, review.text
    assert client.get(goal+"/progress", headers=reporter).json()["progress_percent"] == "50.00"
