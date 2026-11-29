"""Compose acceptance: real bounded edit -> independent static QA -> persisted evidence.

Uses a disposable public worktree and a test-only approved Plan fixture. This
is not a real-model or functional-test PASS and never authorizes release.
"""
import hashlib
import json
import subprocess
import time
from pathlib import Path
from urllib.request import Request, urlopen

API = "http://127.0.0.1:8000"


def call(url: str, payload=None):
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(API + url, data=body, method="POST" if payload is not None else "GET",
                      headers={"Content-Type": "application/json"} if body is not None else {})
    with urlopen(request, timeout=7) as response:
        return response.status, json.load(response)


def container_script(service: str, code: str):
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", service, "python", "-c", code],
        capture_output=True, text=True, check=False, timeout=35,
    )
    if result.returncode:
        raise AssertionError(f"Test fixture failed for service {service} ({result.returncode})")


def until(url: str, states: set[str], seconds: int = 80):
    deadline = time.monotonic() + seconds
    latest = None
    while time.monotonic() < deadline:
        _, latest = call(url)
        if latest and latest["state"] in states:
            return latest
        time.sleep(2)
    raise AssertionError(f"QA integration timed out: {latest and latest['state']}")


def main():
    fixture = json.loads(Path("artifacts/public-worktree.json").read_text())
    wid, source_id, worktree_id = (
        fixture["workspace_id"], fixture["source_id"], fixture["worktree_id"]
    )
    before = '{"test":"before"}\n'
    after = '{"test":"after"}\n'
    filename = "agentic-company-qa-smoke.json"

    prepare = (
        "from pathlib import Path\n"
        "from agentic_company.git_workspace import worktree_location\n"
        f"tree = worktree_location(Path('/var/lib/agentic_company'), {wid!r}, {source_id!r}, {worktree_id!r})\n"
        "assert tree.is_dir()\n"
        f"(tree / {filename!r}).write_text({before!r}, encoding='utf-8')\n"
    )
    container_script("worker", prepare)

    missions = f"/api/workspaces/{wid}/missions"
    status, mission = call(missions, {"objective": "Verify JSON change with independent static QA evidence"})
    assert status == 201
    mid = mission["id"]

    # A fixture Plan is injected locally in CI; it is NOT an LLM-made plan.
    seed = (
        "import os\n"
        "from agentic_company.db import make_session_factory, MissionRow\n"
        "from agentic_company.mission_graph import PlanDraft\n"
        "engine, factory = make_session_factory(os.environ['DATABASE_URL'])\n"
        "with factory.begin() as session:\n"
        f"    row = session.get(MissionRow, {mid!r})\n"
        "    assert row is not None\n"
        "    row.state = 'proposed'\n"
        "    row.proposal_json = PlanDraft(summary='Check one JSON update with exact binding',"
        " steps=['Apply one exact replacement'],"
        " acceptance_criteria=['Static syntax parsed and no false QA pass']).model_dump_json()\n"
        "engine.dispose()\n"
    )
    container_script("api", seed)
    status, approval = call(f"{missions}/{mid}/approve", {})
    assert status == 200 and len(approval["plan_sha256"]) == 64
    endpoint = f"{missions}/{mid}/execution"
    edit = {
        "worktree_id": worktree_id, "file_path": filename,
        "expected_sha256": hashlib.sha256(before.encode()).hexdigest(),
        "replacement": after, "confirm": True,
    }
    status, queued = call(endpoint, edit)
    assert status == 202 and queued["state"] == "queued"
    execution = until(endpoint, {"review_ready", "failed", "invalid"}, seconds=80)
    assert execution["state"] == "review_ready", execution
    assert execution["evidence"]["verification"] == "byte_integrity_only"

    qa_url = endpoint + "/qa"
    status, audit = call(qa_url, {})
    assert status == 202 and audit["state"] == "queued"
    record = until(qa_url, {"blocked", "failed", "invalid", "interrupted"}, seconds=80)
    assert record["state"] == "blocked", record
    assert record["report"]["status"] == "blocked"
    assert record["functional_tests"] == "not_run"
    assert record["release_ready"] is False
    assert record["report"]["checks"][0]["code"] == "ARTIFACT_BYTES_MATCH"
    assert record["report"]["checks"][1]["code"] == "STATIC_SYNTAX_VALID"
    assert record["report"]["artifact"]["execution_id"] == queued["id"]
    assert call(f"{missions}/{mid}")[1]["state"] == "review_ready"
    assert call(qa_url, {})[1]["report"]["evidence_sha256"] == record["report"]["evidence_sha256"]

    subprocess.run(["docker", "compose", "restart", "api"], check=True, timeout=40,
                   stdout=subprocess.DEVNULL)
    # Container restart returns before Uvicorn necessarily accepts connections.
    observed = None
    for _ in range(25):
        try:
            observed = call(qa_url)[1]
            break
        except (OSError, ConnectionError):
            time.sleep(2)
    assert observed and observed["report"]["evidence_sha256"] == record["report"]["evidence_sha256"]
    print("Independent static QA PASS: E2E evidence persisted; functional QA remains NOT RUN")


if __name__ == "__main__":
    main()
