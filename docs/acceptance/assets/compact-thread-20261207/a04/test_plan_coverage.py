"""Check unresolved requirements and cycles before a Mission contract can bind Tasks."""
from hashlib import sha256
import os
from uuid import uuid4

import pytest

from agentic_company.db import MissionRow, MissionTaskDependencyRow
from test_mission_tasks import approve, close, new, setup


@pytest.fixture
def mission(tmp_path, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, factory, wid, mid, tasks, _ = setup(tmp_path, database_url=api_url)
    try:
        approve(client, tasks)
        yield client, factory, wid, mid, tasks
    finally:
        close(client, engine)


def test_contract_approval_rechecks_cycle_and_rolls_back_all_pins(mission):
    client, factory, wid, mid, tasks = mission
    a = new(client, tasks, "prepare")
    b = new(client, tasks, "inspect", deps=[a["id"]])
    c = new(client, tasks, "deliver", deps=[b["id"]])
    url = f"{tasks}/{a['id']}"
    denied = client.post(url + "/dependencies", json={
        "expected_version": a["version"], "prerequisite_id": c["id"]})
    assert denied.status_code == 409, denied.text
    assert client.get(url).json()["prerequisite_ids"] == []

    # Simulate a historical graph that was already inconsistent before review.
    with factory.begin() as session:
        session.add(MissionTaskDependencyRow(workspace_id=wid, mission_id=mid,
            task_id=a["id"], prerequisite_id=c["id"]))
    contracts = tasks.removesuffix("/tasks") + "/contracts"
    revision = draft(mission, ["Deliver exactly one inventory document."])
    ids = [t["id"] for t in (a, b, c)]
    before = [client.get(f"{tasks}/{tid}").json() for tid in ids]
    pin = cover(client, contracts, revision, ids)
    denied = client.post(contracts + "/1/approve", json=pin)
    assert denied.status_code == 409, denied.text
    assert client.get(contracts).json()["items"][0]["state"] == "draft"
    assert [client.get(f"{tasks}/{tid}").json() for tid in ids] == before


def draft(mission, statements):
    client, factory, _, mid, tasks = mission
    with factory() as session:
        row = session.get(MissionRow, mid)
        original = row.objective
        plan_hash = sha256(row.proposal_json.encode()).hexdigest()
    contracts = tasks.removesuffix("/tasks") + "/contracts"
    requirements = [{"id": f"REQ-{i}", "statement": text, "mandatory": True}
                    for i, text in enumerate(statements)]
    criteria = [{"id": f"CRIT-{i}", "requirement_id": r["id"], "check_id": f"CHECK-{i}",
                 "description": r["statement"], "evidence_class": "artifact"} for i, r in enumerate(requirements)]
    result = client.post(contracts, json={"request_id": str(uuid4()), "expected_revision": 0,
        "source_plan_sha256": plan_hash, "change_summary": "Review the original delivery requirements.",
        "contract": {"original_request": original, "objective": original,
                     "requirements": requirements, "criteria": criteria}})
    assert result.status_code == 201, result.text
    saved = client.get(contracts).json()["items"][0]
    assert saved["contract_sha256"] == result.json()["contract_sha256"]
    return saved


def cover(client, contracts, revision, ids):
    pin = {"expected_contract_sha256": revision["contract_sha256"]}
    items = [{"target_kind": kind, "target_id": target, "check_ids": [criterion["check_id"]], "task_ids": ids}
             for criterion in revision["contract"]["criteria"]
             for kind, target in [("criterion", criterion["id"]), ("requirement", criterion["requirement_id"])]]
    result = client.post(contracts + "/1/coverage", json={**pin, "items": items})
    assert result.status_code == 200, result.text
    return pin


def test_unresolved_mutually_exclusive_requirements_cannot_bind_task(mission):
    client, _, _, _, tasks = mission
    task = new(client, tasks, "deliver")
    contracts = tasks.removesuffix("/tasks") + "/contracts"
    revision = draft(mission, [
        "The single final delivery must contain exactly one attachment.",
        "The same single final delivery must contain exactly zero attachments."])
    pin = cover(client, contracts, revision, [task["id"]])
    result = client.post(contracts + "/1/approve", json=pin)
    row = client.get(contracts).json()["items"][0]
    bound = client.get(f"{tasks}/{task['id']}").json()
    observed = (result.status_code, row["state"], bound["contract_revision"])
    assert observed == (409, "draft", None), f"Unresolved mandatory conflict: {observed}"
