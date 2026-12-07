"""Canonical Task/Execution/Static QA -> durable Functional QA acceptance."""
import json

from agentic_company.db import MissionRow, QAAuditRow
from agentic_company.mission_coordination import repair_progress, repair_tasks
from agentic_company.mission_executor import process_one as execute_one
from agentic_company.patch_model_worker import process_one as model_one
from agentic_company.patch_snapshot_worker import process_one as snapshot_one
from agentic_company.qa_worker import process_one as static_qa_one
from agentic_company.task_delivery_worker import process_one as delivery_one
from agentic_company.task_qa_registry import TaskQARecipeRow
from test_task_delivery import setup_task, new_active_task, develop_body


def setup_static_ready(tmp_path, *, plan=None, participant_post=None):
    client, engine, factory, root, base, mid, tree_id, location, tasks, agent = setup_task(tmp_path)
    if plan is not None:
        with factory.begin() as session:
            session.get(MissionRow, mid).proposal_json = plan.model_dump_json()
    task = new_active_task(client, base, mid, tasks, agent)
    endpoint = tasks + "/" + task["id"]
    participant_post = participant_post or client.post
    queued = participant_post(endpoint + "/develop", json=develop_body(task, tree_id))
    assert queued.status_code == 202, queued.text
    assert snapshot_one(factory, root)
    assert model_one(factory, "sqlite:///unused", suggest=lambda _draft, _state: {
        "replacement": "After: tested\n",
        "rationale": "Change only the approved bounded file with exact evidence",
        "suggested_tests": ["Run trusted offline tests"],
    })
    assert delivery_one(factory)
    proposed = client.get(base + "/" + mid + "/patch-draft").json()
    assert proposed["state"] == "proposed"
    accepted = participant_post(base + "/" + mid + "/patch-draft/accept", json={
        "proposal_id": proposed["id"],
        "expected_proposal_sha256": proposed["proposed_sha256"],
        "confirm": True,
    })
    assert accepted.status_code == 202, accepted.text
    assert delivery_one(factory)
    assert execute_one(factory, root)
    assert delivery_one(factory)
    assert static_qa_one(factory, root)
    assert delivery_one(factory)
    delivery = client.get(endpoint + "/develop").json()
    assert delivery["state"] == "functional_qa_required"
    assert delivery["static_qa_state"] == "blocked"
    assert delivery["functional_tests"] == "not_run"
    return client, engine, factory, base, mid, task, endpoint, delivery


def pin_operator_recipe(factory, task, execution_id):
    with factory.begin() as session:
        session.add(TaskQARecipeRow(
            task_id=task["id"], execution_id=execution_id,
            test_revision_sha256="a" * 64, recipe_sha256="b" * 64,
            snapshot_sha256="c" * 64, sandbox_image_id="sha256:" + "d" * 64,
        ))


def test_task_qa_requires_explicit_opt_in_trusted_pin_and_human_review(tmp_path, monkeypatch):
    client, engine, factory, base, mid, task, endpoint, delivery = setup_static_ready(tmp_path)
    try:
        url = endpoint + "/functional-qa"
        body = {"confirm": True, "expected_version": task["version"]}
        assert client.get(url).json() is None
        assert client.post(url, json=body).status_code == 503
        monkeypatch.setenv("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA", "true")
        assert client.post(url, json={**body, "confirm": False}).status_code == 422
        assert client.post(url, json={**body, "expected_version": task["version"] + 1}).status_code == 409
        assert client.post(url, json=body).status_code == 409
        pin_operator_recipe(factory, task, delivery["execution_id"])
        queued = client.post(url, json=body)
        assert queued.status_code == 202, queued.text
        job = queued.json()
        assert job["state"] == "queued"
        assert job["task_done"] is False
        assert job["release_ready"] is False
        assert job["functional_tests"] == "not_run"
        assert client.post(url, json=body).json()["job_id"] == job["job_id"]
        assert client.get(url).json()["job_id"] == job["job_id"]
        assert client.get(url).json()["artifact"] is None
        with factory() as session:
            mission = session.get(MissionRow, mid)
            rows = repair_tasks(session, mission.workspace_id, mid)
            progress = repair_progress(session, mission, None, rows, [], False)
            assert progress["qa"]["task_id"] == task["id"]
            assert progress["qa"]["state"] == "queued"
            assert progress["qa"]["verdict"] is None
            mission.proposal_json += " "
            earlier = repair_progress(session, mission, None, rows, [], False)
            assert earlier["execution_state"] is None and earlier["qa"] is None
        assert client.get(url, params={"execution_id": job["execution_id"]}).json()["job_id"] == job["job_id"]
        assert client.post(url + "/review", json={
            "job_id": job["job_id"], "evidence_run_id": "qa-fixture-0001", "expected_version": job["version"],
            "verdict": "accepted", "note": "Reviewed exact evidence", "confirm": True,
        }).status_code == 403
        status = client.get(endpoint + "/develop").json()
        assert status["functional_qa"]["job_id"] == job["job_id"]
        assert status["functional_tests"] == "not_run"
        assert status["release_ready"] is False
        assert client.get(endpoint).json()["state"] == "active"
        with factory.begin() as session:
            session.get(MissionRow, mid).proposal_json += " "
        assert client.get(url).status_code == 409
        assert client.get(url, params={"execution_id": job["execution_id"]}).json()["job_id"] == job["job_id"]
        assert client.get(endpoint).json()["functional_qa"] is None
        assert client.get(endpoint + "/develop").json()["functional_qa"] is None
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_tampered_static_evidence_and_authority_cannot_queue(tmp_path, monkeypatch):
    client, engine, factory, base, mid, task, endpoint, delivery = setup_static_ready(tmp_path)
    monkeypatch.setenv("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA", "true")
    try:
        pin_operator_recipe(factory, task, delivery["execution_id"])
        url = endpoint + "/functional-qa"
        body = {"confirm": True, "expected_version": task["version"]}
        with factory.begin() as session:
            row = session.get(QAAuditRow, delivery["execution_id"])
            report = json.loads(row.report_json)
            report["evidence_sha256"] = "0" * 64
            row.report_json = json.dumps(report)
        failed = client.post(url, json=body)
        assert failed.status_code == 409, failed.text
        assert client.get(url).json() is None
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_static_failure_cannot_be_mislabeled_as_functional_qa(tmp_path, monkeypatch):
    client, engine, factory, base, mid, task, endpoint, delivery = setup_static_ready(tmp_path)
    monkeypatch.setenv("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA", "true")
    try:
        pin_operator_recipe(factory, task, delivery["execution_id"])
        with factory.begin() as session:
            row = session.get(QAAuditRow, delivery["execution_id"])
            row.state = "failed"
        denied = client.post(endpoint + "/functional-qa", json={
            "confirm": True, "expected_version": task["version"],
        })
        assert denied.status_code == 409
        assert client.get(endpoint + "/functional-qa").json() is None
    finally:
        client.__exit__(None, None, None)
        engine.dispose()
