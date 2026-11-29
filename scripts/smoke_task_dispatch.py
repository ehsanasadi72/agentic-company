"""Real Compose smoke: opt-in Task dispatch -> separate LangGraph advisory -> blocked no key."""
import json
import os
import subprocess
import time
from urllib.request import Request, urlopen

API = os.environ.get("AGENTIC_COMPANY_API_URL", "http://127.0.0.1:8000")


def call(path, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(
        API + path, data=body, method="POST" if body is not None else "GET",
        headers={"Content-Type": "application/json"} if body is not None else {},
    ), timeout=10) as result:
        return json.loads(result.read())


def main():
    wid = call("/api/workspaces", {
        "name": "Dispatcher Compose Acceptance", "blueprint_id": "collaborative-team",
    })["id"]
    org = "/api/workspaces/" + wid + "/organization"
    owner = call(org + "/agents", {
        "name": "Developer", "role": "Developer", "capabilities": ["coding"],
    })["id"]
    researcher = call(org + "/agents", {
        "name": "Researcher", "role": "Researcher", "capabilities": ["research"],
    })["id"]
    missions = "/api/workspaces/" + wid + "/missions"
    mid = call(missions, {
        "objective": "Diagnose an API regression with bounded developer and specialist roles"
    })["id"]

    seed = (
        "import os\n"
        "from agentic_company.db import make_session_factory, MissionRow\n"
        "from agentic_company.mission_graph import PlanDraft\n"
        "engine,factory=make_session_factory(os.environ['DATABASE_URL'])\n"
        "with factory.begin() as session:\n"
        f"    row=session.get(MissionRow,{mid!r})\n"
        "    assert row is not None\n"
        "    row.state='proposed'\n"
        "    row.proposal_json=PlanDraft("
        "summary='Diagnose the regression',steps=['Investigate backend API behavior'],"
        "acceptance_criteria=['Grounded advisory evidence']).model_dump_json()\n"
        "engine.dispose()\n"
    )
    subprocess.run(["docker", "compose", "exec", "-T", "api", "python", "-c", seed],
                   check=True, timeout=30, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
    call(missions + "/" + mid + "/approve", {})
    base = missions + "/" + mid + "/tasks"
    task = call(base, {
        "task_key": "diagnose-api", "title": "Diagnose a failing API regression",
        "expected_result": "Report an evidence-driven analysis, without untrusted code execution",
    })
    dispatch = call(base + "/" + task["id"] + "/dispatch", {
        "expected_version": task["version"], "confirm": True,
        "owner_capabilities": ["coding"], "specialist_capabilities": ["research"],
    })
    assert dispatch["state"] == "queued"
    deadline = time.monotonic() + 100
    while time.monotonic() < deadline:
        status = call(base + "/" + task["id"] + "/dispatch")
        if status["consultation_run_state"] == "blocked":
            assert status["state"] == "dispatched"
            break
        assert status["state"] not in {"invalid", "failed", "blocked"}, status
        time.sleep(2)
    else:
        raise AssertionError("Dispatcher/advisory worker did not process the request")
    task = call(base + "/" + task["id"])
    assert task["owner_agent_id"] == owner
    assert task["state"] == "active" and task["review_level"] is None
    assert task["evidence_sha256"] is None
    assert task["consultation_id"] == status["consultation_id"]
    assert researcher != owner
    # A typed Delegate request must return a child Task only after recipient acceptance.
    call(org + "/relations", {
        "source_id": owner, "target_id": researcher, "kind": "delegates_to",
    })
    root = base + "/" + task["id"]
    delegation = call(root + "/interactions", {
        "expected_version": task["version"], "to_agent_id": researcher,
        "kind": "delegate", "request_key": "case0008",
        "purpose": "Investigate API regression as delegated specialist work",
        "expected_result": "Return bounded analysis with reviewed, auditable evidence",
    })
    assert delegation["state"] == "waiting"
    call(org + "/collaborations/" + delegation["collaboration_id"] + "/respond", {
        "actor_agent_id": researcher, "accepted": True,
        "result": "I accept the delegated investigation without assuming the parent ownership",
    })
    deadline = time.monotonic() + 50
    while time.monotonic() < deadline:
        rows = call(root + "/interactions")
        if rows and rows[0]["state"] == "child_created":
            child = call(base + "/" + rows[0]["child_task_id"])
            assert child["owner_agent_id"] == researcher
            assert child["state"] == "pending" and child["evidence_sha256"] is None
            break
        time.sleep(2)
    else:
        raise AssertionError("Recipient acceptance did not reconcile to delegated child Task")
    parent_status = call(root)
    assert child["id"] in parent_status["waiting_for_delegated_child_ids"]
    child_route = base + "/" + child["id"]
    child_dispatch = call(child_route + "/dispatch", {
        "expected_version": child["version"], "confirm": True,
        "owner_capabilities": ["research"], "specialist_capabilities": ["coding"],
    })
    assert child_dispatch["state"] == "queued"
    deadline = time.monotonic() + 85
    while time.monotonic() < deadline:
        child_dispatch = call(child_route + "/dispatch")
        if child_dispatch["consultation_run_state"] == "blocked":
            assert child_dispatch["state"] == "dispatched"
            break
        time.sleep(2)
    else:
        raise AssertionError("Delegated Child runtime did not report its real blocked model state")
    assert call(root)["waiting_for_delegated_child_ids"] == [child["id"]]
    pending_return = call(root + "/interactions")[0]
    assert pending_return["child_return"] is None and pending_return["state"] == "child_created"
    assert call(root)["owner_agent_id"] == owner
    print("Task collaboration PASS: accepted delegate created a child without parent DONE")
    print("Task Dispatcher PASS: real DB dispatch and blocked LLM, no invented QA/DONE")


if __name__ == "__main__":
    main()
