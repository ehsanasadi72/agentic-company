"""CI smoke: true advisory worker reports blocked without model credentials, not fake advice."""
import json
import os
import time
from urllib.request import Request, urlopen

API = os.getenv("AGENTIC_COMPANY_API_URL", "http://127.0.0.1:8000")


def call(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = Request(API + path, data=data,
                      headers={"Content-Type": "application/json"} if data else {},
                      method="POST" if payload is not None else "GET")
    with urlopen(request, timeout=10) as response:
        return json.loads(response.read().decode())


def main():
    wid = call("/api/workspaces", {
        "name": "Advisory Smoke Workspace", "blueprint_id": "collaborative-team"
    })["id"]
    base = f"/api/workspaces/{wid}/organization"
    sender = call(base + "/agents", {"name": "Developer", "role": "Developer"})["id"]
    receiver = call(base + "/agents", {"name": "Researcher", "role": "Researcher"})["id"]
    collaboration = call(base + "/collaborations", {
        "request_key": "advisory-smoke-once", "kind": "consult",
        "from_agent_id": sender, "to_agent_id": receiver,
        "purpose": "Investigate the reason a staging API request fails",
        "expected_result": "Suggest a diagnostic step based on verified context",
    })
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        result = call(base + f"/collaborations/{collaboration['id']}/run")
        if result["state"] == "blocked":
            assert result["error_code"] == "MODEL_NOT_CONFIGURED", result
            message = call(base + "/collaborations")[0]
            assert message["response"] is None and message["state"] == "blocked", message
            print("Independent consultation worker PASS: no key -> blocked; no fake answer")
            return
        if result["state"] in {"failed", "completed"}:
            raise AssertionError(f"Unexpected result: {result}")
        time.sleep(2)
    raise AssertionError("Consultation did not leave the queue")


if __name__ == "__main__":
    main()
