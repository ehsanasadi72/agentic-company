"""Consume a reviewed functional receipt through a declared dependency and fence revision drift."""
from hashlib import sha256
import json
from contextlib import ExitStack

from test_security import grant, secured_client, signing_key  # noqa: F401

from agentic_company.mission_graph import PlanDependencyEvidence, PlanDraft, PlanTask
from agentic_company.task_qa_bridge import trusted_task_inputs
from agentic_company.task_qa_flow import claim_task_qa, queue_task_qa, submit_task_qa_receipt
from agentic_company.task_qa_registry import TaskQARecipeRow, _pin_expected
from test_mission_tasks import new
from test_task_qa_bridge import pin_operator_recipe, setup_static_ready
from test_task_qa_flow import SIGNING_KEYS
from test_task_qa_gate import receipt


def test_dependency_requires_accepted_receipt_for_current_revision(tmp_path, signing_key, request, monkeypatch):
    plan = PlanDraft(summary="Verify independent review of a bounded documentation change.",
        steps=["Repair the example", "Consume its reviewed test result"],
        acceptance_criteria=["Only an exact reviewed functional receipt satisfies the consumer"],
        tasks=[PlanTask(key="code-task", title="Repair example", deliverable="Repair the documentation example."),
               PlanTask(key="consumer", title="Review evidence", deliverable="Consume the exact artifact evidence.",
                        depends_on=["code-task"], dependency_evidence=[
                            PlanDependencyEvidence(prerequisite_key="code-task", kind="functional_qa")])])
    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    monkeypatch.setenv("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA", "true")
    stack = ExitStack()
    request.addfinalizer(stack.close)
    secured, _, token, _ = stack.enter_context(secured_client(f"sqlite:///{tmp_path / 'execution.db'}", signing_key, bootstrap=True))
    def participant_post(url, **kwargs):
        wid = url.split("/")[3]
        subject, role = ("developer", "editor") if url.endswith("/develop") else ("approver", "reviewer")
        grant(secured, token, wid, subject, role)
        return secured.post(url, headers={"Authorization": "Bearer " + token(subject)}, **kwargs)
    client, engine, factory, _, mid, task, endpoint, delivery = setup_static_ready(
        tmp_path, plan=plan, participant_post=participant_post)
    try:
        tasks = endpoint.rsplit("/", 1)[0]
        consumer = new(client, tasks, "consumer", deps=[task["id"]])
        url = f"{tasks}/{consumer['id']}"
        def blockers():
            result = client.get(url)
            assert result.status_code == 200, result.text
            return result.json()["dependency_blockers"]

        assert blockers()[0]["kind"] == "functional_qa"
        pin_operator_recipe(factory, task, delivery["execution_id"])
        with factory.begin() as session:
            authority = trusted_task_inputs(session, task["workspace_id"], mid, task["id"])
            recipe = session.get(TaskQARecipeRow, (task["id"], delivery["execution_id"]))
            manifest = {"workspace_id": task["workspace_id"], "mission_id": mid,
                        "execution_id": delivery["execution_id"], "artifact": authority.artifact_path,
                        "files": [{"path": authority.artifact_path, "sha256": authority.expected.source_sha256}]}
            recipe.manifest_json = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
            recipe.recipe_sha256 = sha256(recipe.manifest_json.encode()).hexdigest()
            session.flush()
            job = queue_task_qa(session, authority=authority)
            lease = claim_task_qa(session, runner_id="trusted-runner-1")
            pins = _pin_expected(session, authority.expected)
            submit_task_qa_receipt(session, job_id=job.job_id, runner_id=lease.runner_id, lease_token=lease.lease_token,
                                   authority=authority, receipt=receipt(**pins), signing_keys=SIGNING_KEYS)
            job_id, version = job.job_id, job.version
        assert blockers()[0]["kind"] == "functional_qa"
        grant(secured, token, task["workspace_id"], "independent-reviewer", "reviewer")
        body = {"job_id": job_id, "expected_version": version, "evidence_run_id": "sandbox-job-12345",
                "verdict": "accepted", "note": "Reviewed the exact signed fixture receipt and artifact.", "confirm": True}
        for subject, expected_status in (("approver", 403), ("independent-reviewer", 200)):
            decision = secured.post(endpoint + "/functional-qa/review", json=body,
                                    headers={"Authorization": "Bearer " + token(subject)})
            assert decision.status_code == expected_status, decision.text
        assert blockers() == []
        with factory.begin() as session:
            recipe = session.get(TaskQARecipeRow, (task["id"], delivery["execution_id"]))
            recipe.test_revision_sha256 = "9" * 64
        assert [row["code"] for row in blockers()] == ["QA_ARTIFACT_STALE"]
    finally:
        client.__exit__(None, None, None)
        engine.dispose()
