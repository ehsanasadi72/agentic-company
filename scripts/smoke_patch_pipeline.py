"""Compose E2E: bounded source snapshot -> model missing -> BLOCKED.

This CI fixture creates a tiny .md file in a managed public Git worktree,
seeds a test-only approved plan in PostgreSQL, then requests a REAL patch job.
No model token is provided. The snapshot must succeed and the model worker
must block, never invent a code patch or modify the file.
"""
import json
import subprocess
import time
from pathlib import Path
from urllib.request import Request, urlopen

API = "http://127.0.0.1:8000"


def call(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(API + path, method="POST" if data is not None else "GET",
                      data=data, headers={"Content-Type": "application/json"} if data else {})
    with urlopen(request, timeout=8) as response:
        return response.status, json.load(response)


def in_container(service: str, source: str):
    result = subprocess.run(
        ["docker", "compose", "exec", "-T", service, "python", "-c", source],
        capture_output=True, text=True, check=False, timeout=25,
    )
    if result.returncode:
        raise AssertionError(f"CI test-only container fixture failed in {service}: {result.returncode}")
    return result.stdout.strip()


def main():
    fixture = json.loads(Path("artifacts/public-worktree.json").read_text())
    wid, source_id, tree_id = (fixture[k] for k in ("workspace_id", "source_id", "worktree_id"))
    file_name = "agentic-company-smoke.md"
    before = "Before: a reproducible documentation bug\n"

    create = (
        "from pathlib import Path\n"
        "from agentic_company.git_workspace import worktree_location\n"
        "tree = worktree_location(Path('/var/lib/agentic_company'), "
        + repr(wid) + ", " + repr(source_id) + ", " + repr(tree_id) + ")\n"
        "assert tree.is_dir()\n"
        + "(tree / " + repr(file_name) + ").write_text(" + repr(before) + ", encoding='utf-8')\n"
    )
    in_container("worker", create)
    missions = f"/api/workspaces/{wid}/missions"
    status, mission = call(missions, {"objective": "Improve the documentation example while preserving context"})
    assert status == 201
    mid = mission["id"]

    # Seed a deliberately controlled Plan fixture ONLY in CI, never via HTTP.
    seed = (
        "import os\n"
        "from agentic_company.db import make_session_factory, MissionRow\n"
        "from agentic_company.mission_graph import PlanDraft\n"
        "engine, factory = make_session_factory(os.environ['DATABASE_URL'])\n"
        "with factory.begin() as session:\n"
        "    row = session.get(MissionRow, " + repr(mid) + ")\n"
        "    assert row is not None\n"
        "    row.state = 'proposed'\n"
        "    row.proposal_json = PlanDraft("
        "summary='Improve example with bounded human approval', "
        "steps=['Propose the exact one-file update'], "
        "acceptance_criteria=['No automatic file changes or false QA'])"
        ".model_dump_json()\n"
        "engine.dispose()\n"
    )
    in_container("api", seed)
    status, approved = call(f"{missions}/{mid}/approve", {})
    assert status == 200 and len(approved["plan_sha256"]) == 64
    endpoint = f"{missions}/{mid}/patch-draft"
    status, patch = call(endpoint, {
        "worktree_id": tree_id, "file_path": file_name,
        "instruction": "Correct the documentation example while preserving unrelated content.",
        "consent_send_source_to_model": True,
    })
    assert status == 202 and patch["state"] == "queued"
    deadline = time.monotonic() + 105
    while time.monotonic() < deadline:
        _, state = call(endpoint)
        if state["state"] in {"blocked", "failed", "invalid", "proposed"}:
            break
        time.sleep(2)
    else:
        raise AssertionError("Patch worker pipeline did not finish")
    assert state["state"] == "blocked", state
    assert state["error_code"] == "MODEL_NOT_CONFIGURED", state
    assert state["preimage_sha256"] is not None
    assert state["replacement"] is None
    check = create.replace(
        "(tree / " + repr(file_name) + ").write_text(" + repr(before) + ", encoding='utf-8')",
        "assert (tree / " + repr(file_name) + ").read_text(encoding='utf-8') == " + repr(before),
    )
    in_container("worker", check)
    print("Patch pipeline PASS: bounded file snapshot, separate model worker BLOCKED, no fake patch or file change")


if __name__ == "__main__":
    main()
