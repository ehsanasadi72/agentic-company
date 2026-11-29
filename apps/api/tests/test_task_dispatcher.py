"""Opt-in Task Dispatcher: real persisted LangGraph advisory lifecycle, no fake QA."""
from agentic_company.collaboration_worker import process_one as run_adviser
from agentic_company.task_dispatcher import process_one as dispatch_one
from agentic_company.mission_task_worker import process_one as reconcile_task
from test_mission_tasks import approve, close, new, setup


def create_agent(client, org, name, capabilities):
    response = client.post(org + "/agents", json={
        "name": name, "role": name, "capabilities": capabilities,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def dispatch_payload(version, owner=None, specialist=None):
    return {
        "expected_version": version,
        "confirm": True,
        "owner_capabilities": owner or ["coding"],
        "specialist_capabilities": specialist or ["research"],
    }


def test_opt_in_dispatch_runs_real_advisory_and_requires_review(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev = create_agent(client, org, "Developer", ["coding"])
        specialist = create_agent(client, org, "Researcher", ["research"])
        first = new(client, url, "queued-advisory")
        later = new(client, url, "followup-advisory", deps=[first["id"]])
        endpoint = url + "/" + first["id"] + "/dispatch"
        payload = dispatch_payload(first["version"])
        assert client.get(endpoint).json() is None
        assert client.post(endpoint, json={**payload, "confirm": False}).status_code == 422
        queued = client.post(endpoint, json=payload)
        assert queued.status_code == 202, queued.text
        assert queued.json()["state"] == "queued"
        assert client.post(endpoint, json=payload).json()["state"] == "queued"
        assert client.post(endpoint, json={**payload, "owner_capabilities": ["other"]}).status_code == 409

        assert dispatch_one(factory)
        assert not dispatch_one(factory)
        job = client.get(endpoint).json()
        assert job["state"] == "dispatched"
        assert job["consultation_run_state"] == "queued"
        task = client.get(url + "/" + first["id"]).json()
        assert task["owner_agent_id"] == dev and task["state"] == "active"
        assert task["attempts"] == 1
        assert client.get(url + "/" + later["id"]).json()["readiness"] == "waiting_for_dependencies"

        assert run_adviser(factory, "sqlite:///unused", adviser=lambda _rid, context: {
            "answer": "The API contract must be checked against actual response metadata.",
            "uncertainty": "No source files or external endpoints were inspected.",
        })
        assert reconcile_task(factory)
        task = client.get(url + "/" + first["id"]).json()
        assert task["state"] == "review_ready"
        assert task["owner_agent_id"] == dev
        assert task["review_level"] is None  # No auto QA/approval.
        assert task["consultation_id"] == job["consultation_id"]
        assert client.get(url + "/" + later["id"]).json()["readiness"] == "waiting_for_dependencies"
        outcome = client.post(url + "/" + first["id"] + "/review", json={
            "expected_version": task["version"], "decision": "accepted",
            "note": "Reviewed exact specialist advice; not a functional code test.",
        })
        assert outcome.status_code == 200, outcome.text
        assert outcome.json()["review_level"] == "advisory_only"
        assert client.get(url + "/" + later["id"]).json()["readiness"] == "owner_required"
    finally:
        close(client, engine)


def test_missing_capability_blocks_without_started_task(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        item = new(client, url, "missing-owner")
        endpoint = url + "/" + item["id"] + "/dispatch"
        assert client.post(endpoint, json=dispatch_payload(item["version"])).status_code == 202
        assert dispatch_one(factory)
        record = client.get(endpoint).json()
        assert record["state"] == "blocked" and record["error_code"] == "NO_CAPABLE_OWNER"
        unchanged = client.get(url + "/" + item["id"]).json()
        assert unchanged["state"] == "pending" and unchanged["owner_agent_id"] is None
        assert unchanged["evidence_sha256"] is None
    finally:
        close(client, engine)


def test_dispatch_refuses_unapproved_stale_or_dependency_blocked_tasks(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        # No Task can exist before its Plan is approved.
        assert client.post(url, json={
            "task_key": "too-early", "title": "Unapproved task",
            "expected_result": "Do not dispatch without a human approved Plan",
        }).status_code == 409
        approve(client, url)
        first = new(client, url, "prerequisite")
        blocked = new(client, url, "dependent", deps=[first["id"]])
        endpoint = url + "/" + blocked["id"] + "/dispatch"
        assert client.post(endpoint, json=dispatch_payload(blocked["version"])).status_code == 409
        eligible = url + "/" + first["id"] + "/dispatch"
        assert client.post(eligible, json={
            **dispatch_payload(first["version"]),
            "specialist_capabilities": ["research", "research"],
        }).status_code == 422
        assert client.post(eligible, json=dispatch_payload(first["version"] + 1)).status_code == 409
    finally:
        close(client, engine)


def test_dispatch_missing_model_does_not_forge_review(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        create_agent(client, org, "Developer", ["coding"])
        create_agent(client, org, "Researcher", ["research"])
        item = new(client, url, "model-not-set")
        endpoint = url + "/" + item["id"] + "/dispatch"
        assert client.post(endpoint, json=dispatch_payload(item["version"])).status_code == 202
        assert dispatch_one(factory)
        assert run_adviser(factory, "sqlite:///unused",
            adviser=lambda *_: (_ for _ in ()).throw(RuntimeError("MODEL_NOT_CONFIGURED")))
        record = client.get(endpoint).json()
        assert record["consultation_run_state"] == "blocked"
        assert not reconcile_task(factory)
        task = client.get(url + "/" + item["id"]).json()
        assert task["state"] == "active" and task["evidence_sha256"] is None
    finally:
        close(client, engine)
