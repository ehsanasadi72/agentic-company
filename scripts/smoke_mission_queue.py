"""Smoke-test *real* Docker planner worker with no model key.

Expected behavior is an explicit blocked mission (not a fabricated plan).
Deterministic success/failure of the graph is covered by pytest + checkpoint CI.
"""
import json
import os
import time
from urllib.request import Request, urlopen

api = os.getenv("AGENTIC_COMPANY_API_URL", "http://127.0.0.1:8000")


def request(path: str, *, payload: dict | None = None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(api + path, method="POST" if data else "GET", data=data,
                  headers={"Content-Type": "application/json"} if data else {})
    with urlopen(req, timeout=8) as response:
        return response.status, json.load(response)


status, workspace = request("/api/workspaces", payload={"name": "Worker Smoke", "blueprint_id": "blank"})
assert status == 201
base = f'/api/workspaces/{workspace["id"]}/missions'
status, mission = request(base, payload={"objective": "Investigate a controlled test planning request"})
assert status == 201
mid = mission["id"]
status, _ = request(f"{base}/{mid}/plan", payload={})
# Empty POST has no request body; endpoint accepts it without one.
assert status == 202
for _ in range(60):
    _, current = request(f"{base}/{mid}")
    if current["state"] in {"blocked", "failed", "proposed"}:
        break
    time.sleep(2)
else:
    raise AssertionError("Planner worker did not complete or block within 120 seconds")
assert current["state"] == "blocked", current
assert current["error_code"] == "MODEL_NOT_CONFIGURED", current
assert current["proposal"] is None
assert current["attempts"] == 1
print("Standalone planning worker processed queued mission, correctly blocked without credentials: PASS")
