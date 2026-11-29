"""End-to-end Compose smoke: worker clones a tiny PUBLIC test repository.

Never use private repos in CI. No credentials, shell execution in repo, or
mutation of the upstream Git repository is performed.
"""

import json
import os
import time
from pathlib import Path
from urllib.request import Request, urlopen

API = os.getenv("AGENTIC_COMPANY_API_URL", "http://127.0.0.1:8000")


def request(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    with urlopen(Request(API + path, data=data, headers={"Content-Type": "application/json"} if data else {},
                         method="POST" if payload is not None else "GET"), timeout=7) as r:
        return json.loads(r.read().decode())


def until(path, target="ready", seconds=180):
    deadline = time.monotonic() + seconds
    result = None
    while time.monotonic() < deadline:
        result = request(path)
        if result["state"] == target:
            return result
        if result["state"] == "failed":
            raise AssertionError(f"Managed Git job failed: {result.get('error_code')}")
        time.sleep(2)
    raise AssertionError(f"Git operation did not finish: {result}")


def main():
    workspace = request("/api/workspaces", {"name": "Managed Git Smoke", "blueprint_id": "software-studio"})
    wid = workspace["id"]
    source = request(f"/api/workspaces/{wid}/sources", {"url": "https://github.com/octocat/Hello-World.git"})
    checkout = request(f"/api/workspaces/{wid}/sources/{source['id']}/checkout", {})
    checkout = until(f"/api/workspaces/{wid}/checkouts/{checkout['id']}")
    assert len(checkout["revision_sha"]) == 40
    assert checkout["stack"]["method"] == "static_file_inspection"
    worktree = request(f"/api/workspaces/{wid}/checkouts/{checkout['id']}/worktrees", {"task_label": "smoke-change"})
    path = f"/api/workspaces/{wid}/checkouts/{checkout['id']}/worktrees"
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        worktrees = request(path)
        item = next((x for x in worktrees if x["id"] == worktree["id"]), None)
        if item and item["state"] == "ready":
            assert item["revision_sha"] == checkout["revision_sha"]
            assert item["branch"].startswith("agentic_company/work-")
            Path("artifacts").mkdir(exist_ok=True)
            Path("artifacts/public-worktree.json").write_text(json.dumps({
                "workspace_id": wid, "source_id": source["id"],
                "checkout_id": checkout["id"], "worktree_id": worktree["id"],
            }), encoding="utf-8")
            print("Managed public Git checkout and isolated task worktree: PASS")
            return
        if item and item["state"] == "failed":
            raise AssertionError(f"Worktree failed: {item['error_code']}")
        time.sleep(2)
    raise AssertionError("Task worktree did not become ready")


if __name__ == "__main__":
    main()
