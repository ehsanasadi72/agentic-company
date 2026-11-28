"""Compose smoke: approved Plan -> Task DAG -> consultation worker -> honest BLOCKED.

CI deliberately provides no LLM key. A queued Task must never be called
completed merely because the advisory worker returned MODEL_NOT_CONFIGURED.
"""
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError
from urllib.request import Request, urlopen

API = os.environ.get("AGENTIC_COMPANY_API_URL", "http://127.0.0.1:8000")


def call(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(
        API + path, data=data, method="POST" if data is not None else "GET",
        headers={"Content-Type": "application/json"} if data is not None else {},
    ), timeout=10) as response:
        return json.loads(response.read().decode())



def concurrent_status(path, payload):
    body = json.dumps(payload).encode()
    request = Request(API + path, data=body, method="POST",
                      headers={"Content-Type": "application/json"})
    try:
        with urlopen(request, timeout=15) as response:
            response.read()
            return response.status
    except HTTPError as error:
        error.read()
        return error.code


def verify_concurrent_graph_writes(base):
    """Exercise the real PostgreSQL transaction boundary, not SQLite mocks."""
    a = call(base, {
        "task_key": "parallel-a", "title": "Parallel task A",
        "expected_result": "Verify concurrent dependency serialization",
    })
    b = call(base, {
        "task_key": "parallel-b", "title": "Parallel task B",
        "expected_result": "Verify concurrent dependency serialization",
    })
    with ThreadPoolExecutor(max_workers=2) as pool:
        left = pool.submit(concurrent_status, base + f"/{a['id']}/dependencies", {
            "expected_version": a["version"], "prerequisite_id": b["id"],
        })
        right = pool.submit(concurrent_status, base + f"/{b['id']}/dependencies", {
            "expected_version": b["version"], "prerequisite_id": a["id"],
        })
        results = sorted([left.result(), right.result()])
    assert results == [200, 409], f"Concurrent cyclic edges were not rejected: {results}"
    a_now = call(base + f"/{a['id']}")
    b_now = call(base + f"/{b['id']}")
    assert (b["id"] in a_now["prerequisite_ids"]) != (
        a["id"] in b_now["prerequisite_ids"]
    ), "Exactly one dependency edge must survive"

    def add_task(index):
        return concurrent_status(base, {
            "task_key": f"parallel-fill-{index:02d}",
            "title": f"Concurrent capacity check {index:02d}",
            "expected_result": "Maintain the thirty-two task capacity limit",
        })

    with ThreadPoolExecutor(max_workers=6) as pool:
        statuses = list(pool.map(add_task, range(40)))
    created = call(base)
    assert len(created) == 32, f"Task count exceeded bound: {len(created)}"
    assert statuses.count(201) == 28, statuses
    assert statuses.count(409) == 12, statuses
    print("Mission Task concurrent PostgreSQL guards PASS: no cycles or capacity overrun")


def main():
    wid = call("/api/workspaces", {
        "name": "Task DAG Test", "blueprint_id": "collaborative-team"
    })["id"]
    org = f"/api/workspaces/{wid}/organization"
    owner = call(org + "/agents", {"name": "Developer", "role": "Developer"})["id"]
    researcher = call(org + "/agents", {"name": "Researcher", "role": "Researcher"})["id"]
    missions = f"/api/workspaces/{wid}/missions"
    mid = call(missions, {
        "objective": "Investigate API integration and pass evidence to the next task"
    })["id"]

    # Test-only setup of a controlled approved Plan, never an LLM response.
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
        "summary='Diagnose and handoff evidence',"
        "steps=['Investigate the backend API error',"
        "'Review the diagnosis and plan next implementation'],"
        "acceptance_criteria=['Advisory review is clearly separated from QA']).model_dump_json()\n"
        "engine.dispose()\n"
    )
    cmd = ["docker", "compose", "exec", "-T", "api", "python", "-c", seed]
    subprocess.run(cmd, timeout=30, check=True, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL)
    call(f"{missions}/{mid}/approve", {})
    base = f"{missions}/{mid}/tasks"
    tasks = call(base + "/from-plan", {"confirm": True})
    assert len(tasks) == 2
    assert tasks[1]["readiness"] == "waiting_for_dependencies"
    first = tasks[0]
    first = call(base + f"/{first['id']}/assign", {
        "agent_id": owner, "expected_version": first["version"],
    })
    first = call(base + f"/{first['id']}/start", {
        "expected_version": first["version"],
    })
    assert first["state"] == "active"
    queued = call(base + f"/{first['id']}/consult", {
        "expected_version": first["version"], "request_key": "task-advisor-smoke-01",
        "to_agent_id": researcher,
        "purpose": "Investigate the reported backend API integration error",
        "expected_result": "Return a grounded possible cause with explicit uncertainty",
    })
    rid = queued["collaboration_id"]
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        advisory = call(org + f"/collaborations/{rid}/run")
        if advisory["state"] == "blocked":
            assert advisory["error_code"] == "MODEL_NOT_CONFIGURED"
            break
        if advisory["state"] in {"completed", "failed", "invalid"}:
            raise AssertionError("A missing model key must not produce advice")
        time.sleep(2)
    else:
        raise AssertionError("Advisory worker did not report missing key")

    task = call(base + f"/{first['id']}")
    assert task["state"] == "active", task
    assert task["evidence_sha256"] is None, task
    assert task["review_level"] is None, task
    dependency = call(base + f"/{tasks[1]['id']}")
    assert dependency["readiness"] == "waiting_for_dependencies", dependency
    print("Mission Task DAG PASS: advisor BLOCKED; no fake review, no dependency progression")
    verify_concurrent_graph_writes(base)


if __name__ == "__main__":
    main()
