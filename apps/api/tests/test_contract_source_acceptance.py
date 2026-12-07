"""Approve an exact source inventory and reject an invalid successor atomically."""
from hashlib import sha256
import os
from uuid import uuid4

import pytest

from agentic_company.db import MissionRow
from test_knowledge_sources import source
from test_managed_artifacts import upload
from test_mission_tasks import approve, close, new, setup
from test_task_native_execution import native_task  # noqa: F401
from test_model_connections import master_key  # noqa: F401
from test_skills import activate, evaluate, propose


@pytest.mark.parametrize("damage", ["digest", "revision", "foreign", "replaced", "repository", "decision", "backing-revoked", "inactive-skill"])
def test_invalid_successor_preserves_approved_contract_and_task(tmp_path, monkeypatch, damage):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, factory, wid, mid, tasks, _ = setup(tmp_path, database_url=api_url)
    try:
        approve(client, tasks)
        task = new(client, tasks, "source-review")
        task_url = f"{tasks}/{task['id']}"
        contracts = tasks.removesuffix("/tasks") + "/contracts"
        with factory() as session:
            mission = session.get(MissionRow, mid)
            objective = mission.objective
            plan_hash = sha256(mission.proposal_json.encode()).hexdigest()
        content = "Inventory guidance"
        digest = sha256(content.encode()).hexdigest()
        base = f"/api/workspaces/{wid}"
        artifact = upload(client, wid, content.encode(), visibility="workspace")
        assert artifact.status_code == 201, artifact.text
        artifact_id = artifact.json()["id"]
        knowledge = base + "/knowledge/sources"
        text = client.post(knowledge, json=source(content=content, visibility="workspace"))
        assert text.status_code == 201, text.text
        imported = client.post(knowledge + "/from-artifact", json={
            "request_id": str(uuid4()), "artifact_id": artifact_id, "title": "Imported inventory"})
        assert imported.status_code == 201, imported.text
        skills = base + "/skills"
        revision = propose(client, skills).json()
        assert evaluate(client, skills, revision).status_code == 200
        assert activate(client, skills, revision).status_code == 200
        refs = [{"kind": kind, "object_id": ident, "revision": "1", "sha256": digest}
                for kind, ident in [("artifact", artifact_id), ("knowledge", text.json()["id"]),
                                    ("knowledge", imported.json()["id"])]]
        refs.append({"kind": "skill", "object_id": revision["slug"], "revision": revision["id"],
                     "sha256": revision["content_sha256"]})
        contract = {"original_request": objective, "objective": objective,
                    "requirements": [{"id": "REQ-A", "statement": "Verify source eligibility."}],
                    "criteria": [{"id": "CRIT-A", "requirement_id": "REQ-A", "check_id": "CHECK-A",
                                  "description": "Review the exact source.", "evidence_class": "artifact"}]}
        items = [{"target_kind": kind, "target_id": target, "task_ids": [task["id"]], "check_ids": ["CHECK-A"]}
                 for kind, target in [("requirement", "REQ-A"), ("criterion", "CRIT-A")]]
        for number in (1, 2):
            request = {"request_id": str(uuid4()), "expected_revision": number - 1, "source_plan_sha256": plan_hash,
                       "change_summary": "Review declared sources.", "contract": {**contract, "source_refs": refs}}
            if number == 2:
                request["parent_revision"] = 1
            draft = client.post(contracts, json=request)
            assert draft.status_code == 201, draft.text
            pin = {"expected_contract_sha256": draft.json()["contract_sha256"]}
            url = f"{contracts}/{number}"
            covered = client.post(url + "/coverage", json={**pin, "items": items})
            assert covered.status_code == 200, covered.text
            verdict = client.post(url + "/approve", json=pin)
            if number == 2:
                assert verdict.status_code == 409, verdict.text
                assert client.get(task_url).json() == bound_task
                states = {c["revision"]: c["state"] for c in client.get(contracts).json()["items"]}
                assert states == {1: "approved", 2: "draft"}
                break
            assert verdict.status_code == 200, verdict.text
            bound_task = client.get(task_url).json()
            assert bound_task["contract_revision"] == 1
            if damage == "digest":
                refs[0]["sha256"] = "0" * 64
            elif damage == "revision":
                refs[0]["revision"] = "2"
            elif damage == "foreign":
                other = client.post("/api/workspaces", json={"name": "Other", "blueprint_id": "blank"}).json()["id"]
                refs[0]["object_id"] = upload(client, other, content.encode(), visibility="workspace").json()["id"]
            elif damage == "replaced":
                changed = client.post(f"{knowledge}/{text.json()['id']}/revisions", json={
                    "request_id": str(uuid4()), "expected_version": 1, "content": "Replacement"})
                assert changed.status_code == 201, changed.text
            elif damage == "backing-revoked":
                refs = [refs[2]]
                removed = client.delete(f"{base}/artifacts/{artifact_id}")
                assert removed.status_code in {200, 204}, removed.text
            elif damage == "inactive-skill":
                refs[-1]["revision"] = str(uuid4())
            else:
                refs[0]["kind"] = damage
    finally:
        close(client, engine)

@pytest.mark.parametrize("native_task", ["declared-input"], indirect=True)
def test_revoked_contract_input_prevents_native_quote_without_spending(native_task):
    from agentic_company.db import ModelBudgetReservationRow, ModelRunRow

    client, factory, _, wid, task_url, task, _, _ = native_task
    contracts = task_url.rsplit("/tasks/", 1)[0] + "/contracts"
    contract = client.get(contracts).json()["items"][0]
    assert contract["state"] == "approved"
    quote_url = task_url + "/native-run/quote"
    params = {"expected_task_version": task["version"], "output_tokens": 128}
    assert client.post(quote_url, json=params).status_code == 200
    artifact = contract["contract"]["source_refs"][0]["object_id"]
    removed = client.delete(f"/api/workspaces/{wid}/artifacts/{artifact}")
    assert removed.status_code in {200, 204}, removed.text
    rejected = client.post(quote_url, json=params)
    assert rejected.status_code == 409, rejected.text
    with factory() as session:
        for record in (ModelRunRow, ModelBudgetReservationRow):
            assert session.query(record).filter_by(workspace_id=wid).count() == 0
