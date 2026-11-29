"""Detect scoped recurring failures without modifying their approved plans or QA."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from hashlib import sha256
import os
from uuid import uuid4

import pytest

from agentic_company.collaboration_worker import process_one as run_adviser
from agentic_company.db import MissionRow, ProjectMissionLinkRow, make_session_factory
from agentic_company.goal_schedules import as_utc
from agentic_company.mission_task_worker import process_one as deliver_report
from agentic_company.mission_graph import PlanDraft
from agentic_company.process_evaluations import process_due_evaluation
from agentic_company.task_qa_flow import TaskQAJobRow
from agentic_company.task_qa_registry import TaskQAReceiptRow
from test_mission_tasks import agent, approve, close, new, setup, start
from test_project_execution import enroll


def record_qa(factory, wid, mid, task_id, owner, *, passed=False, at=None):
    with factory.begin() as session:
        execution_id = str(uuid4())
        run_id = str(uuid4())
        plan = session.get(MissionRow, mid).proposal_json
        qa_state = "functional_qa_ready_for_independent_review" if passed else "functional_qa_failed"
        outcome = "passed" if passed else "failed"
        row = TaskQAReceiptRow(run_id=run_id, workspace_id=wid, mission_id=mid, task_id=task_id,
            execution_id=execution_id, signer_key_id="fixture-key", receipt_sha256=sha256(run_id.encode()).hexdigest(),
            receipt_json="{}", result_state=qa_state, functional_tests=outcome)
        if at:
            row.created_at = at
        session.add(row)
        session.flush()
        session.add(TaskQAJobRow(job_id=str(uuid4()), workspace_id=wid, mission_id=mid, task_id=task_id,
            execution_id=execution_id, worktree_id=str(uuid4()), plan_sha256=sha256(plan.encode()).hexdigest(),
            source_sha256="a" * 64, static_qa_evidence_sha256="b" * 64, owner_agent_id=owner,
            owner_profile_version=1, test_revision_sha256="c" * 64, recipe_sha256="d" * 64,
            snapshot_sha256="e" * 64, sandbox_image_id="sha256:" + "f" * 64,
            state=qa_state, functional_tests=outcome, receipt_run_id=run_id))
    return run_id


@pytest.mark.parametrize("backend", ["sqlite", "postgresql"])
def test_project_review_reuses_agent_reports_and_trusted_qa_without_editing_work(tmp_path, backend):
    if backend == "postgresql":
        db = os.getenv("AGENTIC_COMPANY_TEST_PROCESS_DB_URL")
        if not db:
            pytest.skip("Provide a disposable PostgreSQL database for process evaluation concurrency")
    else:
        db = f"sqlite:///{tmp_path / 'process-review.db'}"
    client, engine, factory, wid, mid, tasks, org = setup(tmp_path, database_url=db)
    try:
        root = f"/api/workspaces/{wid}"
        pid, _ = enroll(client, root, "Fixture Project")
        other, _ = enroll(client, root, "Other Project")
        endpoint = f"{root}/projects/{pid}/process-improvements"
        owner, specialist = agent(client, org, "Owner"), agent(client, org, "QA specialist")
        approve(client, tasks)
        with factory() as session:
            original_plan = session.get(MissionRow, mid).proposal_json

        def reviewed_task(key, *, passed=False):
            task = new(client, tasks, key, owner=owner)
            task = start(client, tasks, task).json()
            queued = client.post(f"{tasks}/{task['id']}/consult", json={
                "expected_version": task["version"], "request_key": key + "-review",
                "to_agent_id": specialist, "purpose": "Inspect the reproducible QA failure.",
                "expected_result": "A report linked to the functional checks.",
            })
            assert queued.status_code == 202, queued.text
            assert run_adviser(factory, db, adviser=lambda *_: {"answer": "Observed a repeatable mismatch."})
            assert deliver_report(factory)
            receipt = record_qa(factory, wid, mid, task["id"], owner, passed=passed)
            return task["id"], receipt

        one, _ = reviewed_task("first-failure")
        record_qa(factory, wid, mid, one, owner)
        reviewed_task("successful-check", passed=True)
        two, receipt = reviewed_task("second-failure")
        assert client.get(endpoint).json()["suggestions"] == []
        with factory.begin() as session:
            session.add(ProjectMissionLinkRow(workspace_id=wid, project_id=pid, mission_id=mid))
        preview = client.get(endpoint).json()
        record, = preview["suggestions"]
        assert {case["task_id"] for case in record["evidence"]} == {one, two}
        assert any(case["receipt_run_id"] == receipt for case in record["evidence"])
        assert client.get(endpoint.replace(pid, other)).json()["suggestions"] == []
        assert client.post(endpoint, json={"evidence_sha256": "0" * 64}).status_code == 409
        payload = {"evidence_sha256": record["evidence_sha256"]}
        saved = client.post(endpoint, json=payload)
        assert saved.status_code == 201, saved.text
        assert saved.json()["state"] == "proposed" and saved.json()["version"] == 1
        assert client.post(endpoint, json=payload).json()["id"] == saved.json()["id"]
        follow_up_checks(client, factory, db, wid, mid, pid, saved.json()["id"], owner)
        with factory.begin() as session:
            assert session.get(MissionRow, mid).proposal_json == original_plan
            assert session.get(TaskQAReceiptRow, receipt).functional_tests == "failed"
            session.add(ProjectMissionLinkRow(workspace_id=wid, project_id=other, mission_id=mid))
        stale = client.get(endpoint).json()
        assert stale["suggestions"] == [] and stale["proposals"][0]["state"] == "stale"
        assert "evidence" not in stale["proposals"][0]
    finally:
        close(client, engine)


def follow_up_checks(client, factory, database_url, wid, baseline, pid, improvement, owner):
    root = f"/api/workspaces/{wid}"
    path = f"{root}/projects/{pid}/process-improvements/{improvement}/evaluation"
    assert client.get(path).json() == {"schedule": None, "checks": [], "candidates": []}
    mid = str(uuid4())
    plan = PlanDraft(summary="Run the existing checks before final review.",
                     steps=["Run the existing functional checks before final QA."],
                     acceptance_criteria=["Record the signed result and complete independent review."]).model_dump_json()
    with factory.begin() as session:
        session.add(MissionRow(id=mid, workspace_id=wid, objective="Follow up after process change",
                                state="proposed", proposal_json=plan))
        session.flush()
        session.add(ProjectMissionLinkRow(workspace_id=wid, project_id=pid, mission_id=mid))
    tasks = f"{root}/missions/{mid}/tasks"
    approve(client, tasks)
    choice, = client.get(path).json()["candidates"]
    assert choice["mission_id"] == mid and choice["plan_sha256"] == sha256(plan.encode()).hexdigest()
    bounds = {"mission_id": mid, "plan_sha256": choice["plan_sha256"], "interval_days": 1,
              "max_checks": 3, "confirm": True}
    assert client.put(path, json={**bounds, "mission_id": baseline}).status_code == 409
    assert client.put(path, json={**bounds, "max_checks": 9}).status_code == 422
    made = client.put(path, json=bounds)
    assert made.status_code == 201, made.text
    assert client.put(path, json=bounds).json() == made.json()
    first_due = as_utc(datetime.fromisoformat(made.json()["schedule"]["next_due_at"]))
    first = new(client, tasks, "first-sample", owner=owner)["id"]
    second = new(client, tasks, "second-sample", owner=owner)["id"]
    record_qa(factory, wid, mid, first, owner, passed=False, at=first_due - timedelta(hours=2))
    record_qa(factory, wid, mid, first, owner, passed=True, at=first_due - timedelta(hours=1))
    engine, restarted = make_session_factory(database_url)
    try:
        assert not process_due_evaluation(restarted, secured=False, now=first_due - timedelta(seconds=1))
        if database_url.startswith("postgresql"):
            with ThreadPoolExecutor(max_workers=4) as pool:
                claimed = list(pool.map(lambda _: process_due_evaluation(restarted, secured=False, now=first_due),
                                        range(4)))
            assert claimed.count(True) == 1
        else:
            assert process_due_evaluation(restarted, secured=False, now=first_due)
        assert not process_due_evaluation(restarted, secured=False, now=first_due)
        result, = client.get(path).json()["checks"]
        assert (result["outcome"], result["passed_tasks"], result["failed_tasks"]) == ("insufficient_evidence", 1, 0)
        record_qa(factory, wid, mid, second, owner, passed=False, at=first_due + timedelta(hours=2))
        assert process_due_evaluation(restarted, secured=False, now=first_due + timedelta(days=1))
        history = client.get(path).json()["checks"]
        assert len(history) == 2 and history[0]["outcome"] == "review_needed"
        assert history[0]["failed_tasks"] == 1
        assert client.delete(path).status_code == 204
        assert not process_due_evaluation(restarted, secured=False, now=first_due + timedelta(days=2))
    finally:
        engine.dispose()
