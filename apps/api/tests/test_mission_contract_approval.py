"""A reviewed, covered contract can be approved and bind its current Task."""

from hashlib import sha256
import os
from uuid import uuid4

from agentic_company.db import MissionRow
from test_mission_tasks import approve, close, new, setup


def test_approved_contract_binds_exact_current_task(tmp_path, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, factory, wid, mid, tasks, _ = setup(tmp_path, database_url=api_url)
    try:
        approve(client, tasks)
        task = new(client, tasks, "scope-validation")
        with factory() as session:
            mission = session.get(MissionRow, mid)
            original = mission.objective
            plan_hash = sha256(mission.proposal_json.encode()).hexdigest()

        contracts = f"/api/workspaces/{wid}/missions/{mid}/contracts"
        created = client.post(contracts, json={
            "request_id": str(uuid4()), "expected_revision": 0, "source_plan_sha256": plan_hash,
            "change_summary": "Review the evidence of the planned work.",
            "contract": {
                "original_request": original, "objective": original,
                "requirements": [{"id": "REQ-SOURCE", "statement": "Verify the referenced file."}],
                "criteria": [{"id": "CRIT-SOURCE", "requirement_id": "REQ-SOURCE",
                              "check_id": "CHECK-SOURCE", "description": "Check the actual artifact provenance.",
                              "evidence_class": "artifact"}],
            },
        })
        assert created.status_code == 201, created.text
        digest = created.json()["contract_sha256"]
        items = [{**entry, "task_ids": [task["id"]], "check_ids": ["CHECK-SOURCE"]} for entry in (
            {"target_kind": "requirement", "target_id": "REQ-SOURCE"},
            {"target_kind": "criterion", "target_id": "CRIT-SOURCE"},
        )]
        before = client.get(f"{tasks}/{task['id']}").json()
        for invalid in (
            items[:1],
            items + [items[0]],
            [{**items[0], "target_id": "REQ-INVENTED"}, items[1]],
            [items[0], {**items[1], "task_ids": [str(uuid4())]}],
            [items[0], {**items[1], "check_ids": ["CHECK-INVENTED"]}],
        ):
            rejected = client.post(contracts + "/1/coverage", json={"expected_contract_sha256": digest, "items": invalid})
            assert rejected.status_code in {404, 409, 422}, rejected.text
            assert client.post(contracts + "/1/approve", json={"expected_contract_sha256": digest}).status_code == 409
            assert client.get(f"{tasks}/{task['id']}").json() == before
            assert client.get(contracts).json()["items"][0]["coverage"] is None
        coverage = client.post(contracts + "/1/coverage", json={"expected_contract_sha256": digest, "items": items})
        assert coverage.status_code == 200, coverage.text
        decided = client.post(contracts + "/1/approve", json={"expected_contract_sha256": digest})
        assert decided.status_code == 200 and decided.json()["state"] == "approved", decided.text
        recorded = client.get(contracts).json()["items"][0]
        assert recorded["contract"]["original_request"] == original
        assert recorded["contract_sha256"] == digest
        bound = client.get(f"{tasks}/{task['id']}").json()
        assert bound["contract_revision"] == 1 and bound["contract_sha256"] == digest
    finally:
        close(client, engine)
