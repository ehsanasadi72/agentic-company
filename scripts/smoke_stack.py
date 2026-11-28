"""Black-box smoke test for the local Compose stack.

Run `create` before restarting the API and `verify` after restart. This checks
that workspaces survive an API restart in PostgreSQL; it does not assert that
agents, container resilience or browser interactions have been tested.
"""

import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API = os.environ.get("AGENTIC_COMPANY_API_URL", "http://127.0.0.1:8000")
WEB = os.environ.get("AGENTIC_COMPANY_WEB_URL", "http://127.0.0.1:5173")
MARKER = Path(os.environ.get("AGENTIC_COMPANY_SMOKE_MARKER", "/tmp/agentic-company-smoke-id"))


def fetch(url: str, *, method: str = "GET", payload: dict | None = None, timeout: int = 5):
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(
        url, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    with urlopen(request, timeout=timeout) as response:
        return response.status, response.read().decode()


def wait_for(url: str, attempts: int = 40):
    for _ in range(attempts):
        try:
            status, content = fetch(url)
            if status == 200:
                return content
        except (HTTPError, URLError, TimeoutError, ConnectionError):
            pass
        time.sleep(2)
    raise AssertionError(f"Service not ready at {url} after {attempts} attempts")


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in {"create", "verify"}:
        raise SystemExit("Usage: python scripts/smoke_stack.py create|verify")
    mode = sys.argv[1]
    health = json.loads(wait_for(f"{API}/api/health"))
    assert health["status"] == "ok"
    html = wait_for(WEB)
    assert "Agentic Company" in html
    blueprints = json.loads(fetch(f"{API}/api/blueprints")[1])
    assert any(b["operating_model"] == "company" for b in blueprints)
    assert any(b["operating_model"] == "project" for b in blueprints)

    if mode == "create":
        assert not MARKER.exists(), "Smoke marker already exists; clean it first"
        status, body = fetch(
            f"{API}/api/workspaces", method="POST",
            payload={"name": "Full Stack Smoke", "description": "Persistent PostgreSQL workspace", "blueprint_id": "autonomous-company"},
            # A fresh migrated PostgreSQL stack may need longer for its first write.
            timeout=30,
        )
        assert status == 201
        record = json.loads(body)
        assert record["name"] == "Full Stack Smoke"
        MARKER.write_text(record["id"])
        print("Created workspace through the live API and checked web response")
    else:
        workspace_id = MARKER.read_text().strip()
        record = json.loads(fetch(f"{API}/api/workspaces/{workspace_id}")[1])
        assert record["id"] == workspace_id
        records = json.loads(fetch(f"{API}/api/workspaces")[1])
        assert any(item["id"] == workspace_id for item in records)
        print("Workspace persisted after API restart and was read back from PostgreSQL")


if __name__ == "__main__":
    main()
