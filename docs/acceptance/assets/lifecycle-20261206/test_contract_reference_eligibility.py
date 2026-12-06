"""Contract approval must verify a declared input exists in the current scope."""
from hashlib import sha256
import os
from uuid import uuid4

from agentic_company.db import MissionRow
from test_mission_tasks import approve, close, new, setup


def test_contract_approval_rejects_unavailable_declared_input(tmp_path, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, factory, wid, mid, tasks, _ = setup(tmp_path, database_url=api_url)
    try:
        approve(client, tasks)
        task = new(client, tasks, "source-eligibility")
        base = f"/api/workspaces/{wid}/missions/{mid}/contracts"
        with factory() as session:
            mission = session.get(MissionRow, mid)
            original = mission.objective
            plan_hash = sha256(mission.proposal_json.encode()).hexdigest()
        draft = client.post(base, json={
            "request_id": str(uuid4()), "expected_revision": 0, "source_plan_sha256": plan_hash,
            "change_summary": "Verify source eligibility.",
            "contract": {
                "original_request": original, "objective": original,
                "requirements": [{"id": "REQ-SOURCE", "statement": "Verify the referenced file."}],
                "criteria": [{"id": "CRIT-SOURCE", "requirement_id": "REQ-SOURCE", "check_id": "CHECK-SOURCE",
                              "description": "Check the actual artifact provenance.", "evidence_class": "artifact"}],
                "source_refs": [{"kind": "artifact", "object_id": str(uuid4()), "revision": "1", "sha256": "0" * 64}],
            },
        })
        if draft.status_code == 409:
            return
        assert draft.status_code == 201, draft.text
        pin = {"expected_contract_sha256": draft.json()["contract_sha256"]}
        items = [{"target_kind": kind, "target_id": target, "task_ids": [task["id"]], "check_ids": ["CHECK-SOURCE"]}
                 for kind, target in [("requirement", "REQ-SOURCE"), ("criterion", "CRIT-SOURCE")]]
        assert client.post(base + "/1/coverage", json={**pin, "items": items}).status_code == 200
        response = client.post(base + "/1/approve", json=pin)
        assert response.status_code in {404, 409}, response.text
        assert client.get(base).json()["items"][0]["state"] == "draft"
        assert client.get(f"{tasks}/{task['id']}").json()["contract_revision"] is None
    finally:
        close(client, engine)
