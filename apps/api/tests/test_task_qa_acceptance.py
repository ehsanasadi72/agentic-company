"""Opt-in actual Docker and PostgreSQL acceptance for the shared QA path."""
import os
import secrets
from hashlib import sha256
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import ProgrammingError

from agentic_company.db import GitWorktreeRow, MissionRow, RepositoryCheckoutRow, RepositorySourceRow, make_session_factory
from agentic_company.git_workspace import worktree_location
from agentic_company.mission_executor import process_one as execute_one
from agentic_company.mission_graph import PlanDraft
from agentic_company.patch_model_worker import process_one as model_one
from agentic_company.patch_snapshot_worker import process_one as snapshot_one
from agentic_company.qa_worker import process_one as static_one
from agentic_company.task_delivery_worker import process_one as deliver_one
from test_security import grant, secured_client, signing_key, workspace  # noqa: F401


@pytest.mark.skipif(not (os.getenv("AGENTIC_COMPANY_TEST_QA_OWNER_URL") and os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")),
                    reason="Requires disposable migrated PostgreSQL and the local QA Docker image")
@pytest.mark.parametrize(("domain", "expression", "expected", "passes"), [
    ("marketplace", "subtotal + units * 125", 2250, True),
    ("arcade", "subtotal + units * 75", 2200, False),
])
def test_shared_runner_qa_in_two_domains(tmp_path, monkeypatch, signing_key, domain, expression, expected, passes):
    scripts = Path(__file__).resolve().parents[3] / "scripts"
    monkeypatch.syspath_prepend(str(scripts))
    from task_qa_operator import pin_recipe, run_one

    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    monkeypatch.setenv("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA", "true")
    monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    owner, factory = make_session_factory(os.environ["AGENTIC_COMPANY_TEST_QA_OWNER_URL"])
    root = tmp_path / "worktrees"
    branch = "agentic_company/qa-fixture"
    initial = "def calculate(subtotal, units):\n    return subtotal\n"
    replacement = f"def calculate(subtotal, units):\n    return {expression}\n"
    require_gvisor = os.getenv("AGENTIC_COMPANY_TEST_QA_GVISOR") == "1"
    harness = f'''import os
import socket

from {domain} import calculate

def test_rule():
    assert calculate(2000, 2) == {expected}

def test_sandbox_boundary():
    assert os.geteuid() == 65534
    if {require_gvisor!r}:
        assert os.uname().release.endswith("-gvisor")
    assert {{name for _, name in socket.if_nameindex()}} == {{"lo"}}
    assert not os.access("/src/{domain}.py", os.W_OK)
    assert not os.path.exists("/src/outside_manifest.py")
    assert not os.path.exists("/var/run/docker.sock")
    assert "AGENTIC_COMPANY_QA_SIGNING_KEY_HEX" not in os.environ
    assert "DATABASE_URL" not in os.environ
    with socket.socket() as connection:
        connection.settimeout(1)
        assert connection.connect_ex(("192.0.2.1", 443)) != 0
'''
    try:
        with secured_client(os.environ["AGENTIC_COMPANY_TEST_DB_API_URL"], signing_key) as (client, app, token, _):
            def auth(subject):
                return {"Authorization": "Bearer " + token(subject)}

            wid = workspace(client, token, domain)
            foreign = workspace(client, token, domain + " separately scoped")
            for subject, role in (("author", "editor"), ("approver", "reviewer"),
                                  ("quality", "reviewer"), ("observer", "viewer")):
                grant(client, token, wid, subject, role)
            grant(client, token, foreign, "outsider", "reviewer")
            base = f"/api/workspaces/{wid}/missions"
            response = client.post(base, json={"objective": f"Verify the {domain} calculation"}, headers=auth("author"))
            assert response.status_code == 201, response.text
            mid = response.json()["id"]
            mission = f"{base}/{mid}"
            with factory.begin() as session:
                row = session.get(MissionRow, mid)
                row.state = "proposed"
                row.proposal_json = PlanDraft(
                    summary=f"Verify the {domain} rule in the approved Python file.",
                    steps=[f"Update {domain}.py"], acceptance_criteria=["Pass independent offline validation"],
                ).model_dump_json()
                source = RepositorySourceRow(workspace_id=wid, url="https://example.invalid/fixture.git", name=domain)
                session.add(source)
                session.flush()
                checkout = RepositoryCheckoutRow(workspace_id=wid, source_id=source.id, state="ready", revision_sha="a" * 40)
                session.add(checkout)
                session.flush()
                tree = GitWorktreeRow(workspace_id=wid, checkout_id=checkout.id, task_label="qa",
                                      state="ready", branch=branch, revision_sha="a" * 40)
                session.add(tree)
                session.flush()
                tree_id = tree.id
                location = worktree_location(root, wid, source.id, tree_id)
            location.mkdir(parents=True)
            path = f"{domain}.py"
            test_path = f"tests/test_{domain}.py"
            (location / path).write_text(initial)
            (location / "outside_manifest.py").write_text("unselected = True\n")
            (location / "tests").mkdir()
            (location / test_path).write_text(harness)
            assert client.post(mission + "/approve", headers=auth("approver")).status_code == 200
            response = client.post(f"/api/workspaces/{wid}/organization/agents", headers=auth("admin"), json={
                "name": "Development", "role": "Developer", "capabilities": ["coding"],
            })
            assert response.status_code == 201, response.text
            response = client.post(mission + "/tasks", json={
                "task_key": "verify-code", "title": f"Change the {domain} formula",
                "expected_result": "One bounded change with independent functional QA",
                "owner_agent_id": response.json()["id"],
            }, headers=auth("author"))
            assert response.status_code == 201, response.text
            task = response.json()
            task_url = mission + "/tasks/" + task["id"]
            started = client.post(task_url + "/start", headers=auth("author"), json={"expected_version": task["version"]})
            assert started.status_code == 200, started.text
            version = started.json()["version"]
            develop = client.post(task_url + "/develop", headers=auth("author"), json={
                "expected_version": version, "worktree_id": tree_id, "file_path": path,
                "instruction": "Update the bounded calculation using the approved rule",
                "consent_send_source_to_model": True, "confirm": True,
            })
            assert develop.status_code == 202, develop.text
            assert snapshot_one(factory, root)
            assert model_one(factory, "unused", suggest=lambda _row, _state: {
                "replacement": replacement, "rationale": "Exercise the exact approved QA fixture",
                "suggested_tests": ["Run the separately pinned pytest file"],
            })
            assert deliver_one(factory)
            proposal = client.get(mission + "/patch-draft", headers=auth("approver")).json()
            approved = client.post(mission + "/patch-draft/accept", headers=auth("approver"), json={
                "proposal_id": proposal["id"], "expected_proposal_sha256": proposal["proposed_sha256"], "confirm": True,
            })
            assert approved.status_code == 202, approved.text
            assert deliver_one(factory) and execute_one(factory, root) and deliver_one(factory)
            assert static_one(factory, root) and deliver_one(factory)
            execution_id = approved.json()["execution_id"]
            manifest = {"workspace_id": wid, "mission_id": mid, "execution_id": execution_id,
                        "artifact": path, "recipe": "pytest", "files": [
                            {"path": f, "sha256": sha256((location / f).read_bytes()).hexdigest()} for f in (path, test_path)
                        ]}
            pin = dict(wid=wid, mid=mid, tid=task["id"], manifest=manifest, image="agentic-company-qa-python:local")
            assert pin_recipe(factory, root, **pin)["state"] == "pinned"
            assert pin_recipe(factory, root, **pin)["state"] == "already_pinned"
            url = task_url + "/functional-qa"
            queued = client.post(url, headers=auth("author"), json={"confirm": True, "expected_version": version})
            assert queued.status_code == 202, queued.text
            done = run_one(factory, root, key_id="fixture-qa-key", key=secrets.token_bytes(32),
                           runner_id="qa-fixture-runner", require_gvisor=require_gvisor)
            assert done and done["functional_tests"] == ("passed" if passes else "failed"), done
            details = client.get(url, headers=auth("quality"), params={"execution_id": execution_id}).json()
            assert details["artifact"]["storage"] == "archived"
            assert details["artifact"]["files"] == manifest["files"]
            assert "artifact_archive" not in details["artifact"]
            assert details["result"]["tests_collected"] == 2
            assert details["result"]["tests_passed"] == (2 if passes else 1)
            assert details["result"]["tests_failed"] == (0 if passes else 1)
            assert client.get(url, headers=auth("outsider")).status_code == 403
            assert client.get(url.replace(wid, foreign), headers=auth("outsider")).status_code == 404

            inbox = f"/api/workspaces/{wid}/work-inbox"
            decisions = f"/api/workspaces/{wid}/reviews"
            def qa_decisions():
                response = client.get(decisions, headers=auth("quality"))
                assert response.status_code == 200, response.text
                return [item for item in response.json()["items"] if item["kind"] == "functional_qa"]
            [decision] = qa_decisions()
            assert (decision["mission_id"], decision["task_id"], decision["review_id"], decision["receipt_id"],
                    decision["evidence_sha256"], decision["qa_version"]) == (
                mid, task["id"], details["job_id"], details["evidence_run_id"], details["source_sha256"], details["version"])
            attention = client.get(inbox, params={"attention": True}, headers=auth("quality")).json()
            entry = next(row for row in attention["items"] if row["id"] == task["id"])
            assert entry["state"] == "active" and entry["functional_qa"]["state"] == details["state"]
            review = {"job_id": details["job_id"], "evidence_run_id": details["evidence_run_id"],
                      "expected_version": details["version"], "verdict": "accepted", "confirm": True,
                      "note": "Reviewed the pinned source, tests and signed results."}
            review_url = url + "/review"
            assert client.post(review_url, json=review).status_code == 401
            for subject in ("author", "approver", "observer", "outsider"):
                assert client.post(review_url, headers=auth(subject), json=review).status_code == 403
            assert client.post(review_url, headers=auth("quality"), json={**review, "expected_version": 1}).status_code == 409
            assert client.post(review_url, headers=auth("quality"), json={**review, "evidence_run_id": "another-qa-run"}).status_code == 409
            if not passes:
                denied = client.post(review_url, headers=auth("quality"), json=review)
                assert denied.json()["detail"] == "QA_FAILED_TESTS_CANNOT_BE_ACCEPTED"
                review["verdict"] = "changes_required"
            accepted = client.post(review_url, headers=auth("quality"), json=review)
            assert accepted.status_code == 200, accepted.text
            evidence = accepted.json()
            assert evidence["state"] == ("review_accepted" if passes else "rework_required")
            assert evidence["review"]["verdict"] == review["verdict"]
            assert evidence["review"]["reviewer_is_current_user"] is True
            observed = client.get(url, headers=auth("observer")).json()["review"]
            assert observed["reviewer_is_current_user"] is False
            assert observed["reviewer_ref"] == evidence["review"]["reviewer_ref"]
            assert not qa_decisions()
            queue = client.get(inbox, headers=auth("quality")).json()
            entry = next(row for row in queue["items"] if row["id"] == task["id"])
            assert entry["state"] == "active"
            assert entry["functional_qa"] == {"state": evidence["state"], "verdict": review["verdict"],
                                               "revision": details["source_sha256"], "job_id": evidence["job_id"],
                                               "receipt_id": evidence["evidence_run_id"], "version": evidence["version"]}
            assert evidence["task_done"] is False and evidence["release_ready"] is False
            assert client.post(review_url, headers=auth("quality"), json=review).json()["version"] == evidence["version"]
            task_view = client.get(task_url, headers=auth("quality")).json()
            assert task_view["state"] == "active" and task_view["functional_qa"] == entry["functional_qa"]
            from agentic_company.mission_coordination import repair_summary
            with factory() as session:
                summary = repair_summary(session, wid, mid, actor=None, may_prepare=False)
                assert summary["progress"]["qa"] == {"task_id": task["id"], **entry["functional_qa"]}

            api_factory = app.state.security.factory
            for forbidden in ("SELECT artifact_archive FROM task_qa_recipe_pins",
                              "UPDATE task_qa_trusted_receipts SET signer_key_id = 'changed'",
                              "DELETE FROM task_qa_reviews"):
                with api_factory() as session, pytest.raises(ProgrammingError):
                    session.execute(text(forbidden))
    finally:
        owner.dispose()
