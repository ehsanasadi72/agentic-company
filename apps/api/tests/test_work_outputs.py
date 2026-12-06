"""Verify the stored work through the public output and download endpoints."""
import json
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import GitWorktreeRow, ManagedArtifactRow, MissionExecutionRow, MissionPatchDraftRow, QAAuditRow
from agentic_company.main import create_app
from agentic_company.mission_delivery import digest
from agentic_company.mission_executor import process_one as execute_one
from agentic_company.patch_model_worker import process_one as model_one
from agentic_company.patch_snapshot_worker import process_one as snapshot_one
from agentic_company.qa_worker import process_one as qa_one
from agentic_company.task_delivery_worker import process_one as delivery_one
from agentic_company.task_qa_bridge import trusted_task_inputs
from agentic_company.task_qa_flow import claim_task_qa, submit_task_qa_receipt
from agentic_company.task_qa_registry import TaskQARecipeRow
from test_chat_dispatch import result
from test_chat_execution_path import start_body
from test_mission_tasks import approve, close, new, setup
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_native_run_projection import private_run  # noqa: F401
from test_project_execution import enroll, thread
from test_run_references import configured, selection
from test_security import grant, secured, secured_client, signing_key, workspace  # noqa: F401
from test_task_delivery import develop_body, new_active_task, setup_task
from test_task_qa_bridge import setup_static_ready
from test_task_qa_gate import KEY, receipt
from test_task_work_reports import upload, work_report


def outputs(client, endpoint, **params):
    response = client.get(endpoint, params=params)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def test_report_reference_paginates_and_rechecks_download_integrity(tmp_path):
    client, engine, factory, wid, mid, task_url, _ = setup(tmp_path)
    try:
        approve(client, task_url)
        task = new(client, task_url, "verify")
        endpoint = f"/api/workspaces/{wid}/deliveries"
        report_path = f"{task_url}/{task['id']}/work-reports"
        artifact = upload(client, wid)
        report = client.post(report_path, json=work_report(task, artifact))
        assert report.status_code == 201, report.text
        reference = f"task_report:{report.json()['id']}"
        first = outputs(client, endpoint, task_id=task["id"])["items"][0]
        assert first["output_ref"] == reference
        assert first["content_sha256"] == artifact["sha256"]
        assert first["links"] == {"mission_id": mid, "task_id": task["id"], "conversation_id": None}
        assert first["download"] == {"route_key": "managed_artifact_content",
                                     "params": {"artifact_id": artifact["id"]}}
        assert first["review"] is None and not first["release_ready"]
        artifact_path = f"/api/workspaces/{wid}/artifacts/{artifact['id']}"
        content_path = artifact_path + "/content"
        assert digest(client.get(content_path).text) == first["content_sha256"]
        second = client.post(report_path, json=work_report(task, upload(client, wid)))
        assert second.status_code == 201, second.text
        page = outputs(client, endpoint, mission_id=mid, limit=1)
        cursor = page["next_cursor"]
        assert page["items"][0]["source_id"] == second.json()["id"] and cursor
        assert outputs(client, endpoint, mission_id=mid, limit=1, after=cursor) == {
            "schema_version": 1, "items": [first], "next_cursor": None,
        }
        assert client.get(endpoint, params={"task_id": task["id"], "after": cursor}).status_code == 422
        assert client.get(endpoint, params={"mission_id": str(uuid4()), "task_id": task["id"]}).status_code == 404
        created = client.post("/api/workspaces", json={
            "name": "Separate output workspace", "blueprint_id": "collaborative-team"})
        assert created.status_code == 201, created.text
        other_workspace = created.json()["id"]
        assert client.get(endpoint.replace(wid, other_workspace),
                          params={"task_id": task["id"]}).status_code == 404
        assert client.get(content_path.replace(wid, other_workspace)).status_code == 404

        with factory.begin() as session:
            row = session.get(ManagedArtifactRow, artifact["id"])
            original = row.content
            row.content = b"Altered report"
        missing = outputs(client, endpoint, mission_id=mid, limit=1, after=cursor)["items"][0]
        assert missing["output_ref"] == reference and missing["availability"] == "unavailable"
        assert missing["content_sha256"] is None and missing["download"] is None
        assert client.get(content_path).status_code == 503
        with factory.begin() as session:
            session.get(ManagedArtifactRow, artifact["id"]).content = original
        assert client.delete(artifact_path).status_code == 204
        assert outputs(client, endpoint, mission_id=mid, limit=1, after=cursor)["items"] == [missing]
        assert client.get(content_path).status_code == 404
    finally:
        close(client, engine)


def test_reviewed_patch_and_static_qa_use_exact_legacy_sources(tmp_path):
    client, engine, factory, root, base, mid, tree, _, task_url, agent = setup_task(tmp_path)
    try:
        task = new_active_task(client, base, mid, task_url, agent)
        mission = f"{base}/{mid}"
        endpoint = base.removesuffix("/missions") + "/deliveries"
        assert client.post(f"{task_url}/{task['id']}/develop", json=develop_body(task, tree)).status_code == 202
        assert outputs(client, endpoint, mission_id=mid)["items"] == []
        assert snapshot_one(factory, root)
        assert model_one(factory, "sqlite:///unused", suggest=lambda _draft, _state: {
            "replacement": "After: a reproducible example\n",
            "rationale": "Document the minimum steps needed to reproduce the case.",
            "suggested_tests": ["Check the example"],
        })
        assert delivery_one(factory)
        [selected] = outputs(client, endpoint, task_id=task["id"])["items"]
        assert selected["source_kind"] == "code_proposal"
        assert selected["preview"] and selected["review"] is None
        assert selected["availability"] == "available"
        accepted = client.post(mission + "/patch-draft/accept", json={
            "proposal_id": selected["source_id"], "expected_proposal_sha256": selected["content_sha256"],
            "confirm": True,
        })
        assert accepted.status_code == 202, accepted.text
        eid = accepted.json()["execution_id"]
        [approved] = outputs(client, endpoint, task_id=task["id"])["items"]
        assert approved["review"]["content_sha256"] == selected["content_sha256"]
        assert approved["preview"] is None
        assert delivery_one(factory) and execute_one(factory, root) and delivery_one(factory)
        assert qa_one(factory, root) and delivery_one(factory)
        reviewed = client.post(mission + "/execution/review", json={
            "decision": "accepted", "note": "The stored edit matches the approved example."})
        assert reviewed.status_code == 200, reviewed.text
        rows = {item["source_kind"]: item for item in outputs(client, endpoint, mission_id=mid)["items"]}
        assert set(rows) == {"code_proposal", "applied_edit", "static_qa"}
        assert set(row["output_ref"] for row in rows.values()) == {
            row["output_ref"] for row in outputs(client, endpoint, task_id=task["id"])["items"]}
        assert rows["applied_edit"]["review"]["content_sha256"] == approved["content_sha256"]
        assert rows["static_qa"]["verification"] == "recorded_static_qa"
        assert rows["static_qa"]["state"] == "blocked"
        assert rows["static_qa"]["functional_tests"] == "not_run"
        assert all(not row["release_ready"] for row in rows.values())
        with factory.begin() as session:
            audit = session.get(QAAuditRow, eid)
            body = json.loads(audit.report_json)
            body["functional_tests"] = "passed"
            audit.report_json = json.dumps(body)
        current = {row["source_kind"]: row for row in outputs(client, endpoint, mission_id=mid)["items"]}
        assert current["static_qa"]["availability"] == "unavailable"
        assert current["applied_edit"] == rows["applied_edit"]

        with factory.begin() as session:
            draft = session.get(MissionPatchDraftRow, selected["source_id"])
            draft.replacement = "After: a different revision\n"
            draft.replacement_sha256 = digest(draft.replacement)
        altered = outputs(client, endpoint, mission_id=mid)["items"]
        assert all(row["availability"] == "unavailable" and row["review"] is None for row in altered)
        with factory.begin() as session:
            draft = session.get(MissionPatchDraftRow, selected["source_id"])
            draft.replacement = "After: a reproducible example\n"
            draft.replacement_sha256 = selected["content_sha256"]
            session.get(GitWorktreeRow, tree).state = "failed"
        revoked = outputs(client, endpoint, mission_id=mid)["items"]
        assert all(row["availability"] == "unavailable" and row["download"] is None for row in revoked)
    finally:
        close(client, engine)


@pytest.mark.parametrize("project_scoped", [False, True], ids=("workspace", "project"))
def test_cited_research_output_matches_run_and_rechecks_authority(tmp_path, master_key, project_scoped):
    url = f"sqlite:///{tmp_path / 'work-output-research.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        source_id, _, claims = selection(client, wid)
        root = f"/api/workspaces/{wid}"
        if project_scoped:
            project, project_api = enroll(client, root, "Research output Project")
            policy_path = f"{root}/organization/agents/{agent}/knowledge-policy"
            policy = {"source_ids": [source_id], "expected_revision": 0}
            assert client.put(policy_path, json=policy).status_code == 200
            assert client.put(policy_path, params={"project_id": project},
                              json={**policy, "expected_revision": 1}).status_code == 200
            conversation_path, turn_id, conversation_id = thread(client, root, agent, project)
        else:
            conversation, _, turn, _ = prepared_turn(client, wid, agent)
            conversation_id, turn_id = conversation["id"], turn["id"]
            conversation_path = f"{root}/conversations/{conversation_id}"
        prefix = f"{conversation_path}/turns/{turn_id}"
        endpoint = root + "/deliveries"
        quote = client.get(conversation_path + "/readiness").json()
        started = client.post(prefix + "/start", json={**start_body(quote),
            "selected_references": {"knowledge": claims["knowledge"]}, "confirm_reference_send": True})
        assert started.status_code == 202, started.text
        assert outputs(client, endpoint, conversation_id=conversation_id)["items"] == []

        def send(*args, **kwargs):
            reply = result(model["model_id"])
            reply["choices"][0]["message"]["content"] = json.dumps({
                "state": "answered", "answer": "The selected source reports that the warehouse is open.",
                "citations": [1]})
            return reply

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once()
            [research] = outputs(client, endpoint, conversation_id=conversation_id)["items"]
            assert research == client.get(prefix + "/run").json()["native"]["output_refs"][0]
            assert research["availability"] == "available" and research["source_id"] == turn_id
            assert research["download"] is None and research["revision"] is None
            assert research["preview"] == {
                "route_key": "conversation_research_brief",
                "params": {"conversation_id": conversation_id, "turn_id": turn_id},
            }
            export = client.get(prefix + "/research-brief")
            assert export.status_code == 200, export.text
            assert source_id in export.json()["markdown"]
            if project_scoped:
                revoked = client.put(project_api + "/executors/local-operator",
                                     json={"enabled": False, "expected_version": 1})
                assert revoked.status_code == 200, revoked.text
                assert client.get(endpoint, params={"conversation_id": conversation_id}).status_code == 404
                assert outputs(client, endpoint)["items"] == []
                assert client.get(prefix + "/run").status_code == 404
                assert client.get(prefix + "/research-brief").status_code == 404
            else:
                assert client.delete(f"{root}/knowledge/sources/{source_id}",
                                     params={"expected_version": 1}).status_code == 204
                [revoked] = outputs(client, endpoint, conversation_id=conversation_id)["items"]
                assert revoked["availability"] == "unavailable" and revoked["preview"] is None
                assert client.get(prefix + "/run").json()["native"]["output_refs"] == []
                assert client.get(prefix + "/research-brief").status_code == 409
        finally:
            worker.engine.dispose()


def test_private_conversation_scope_does_not_invent_outputs(private_run):
    fixture = private_run
    client, wid = fixture["client"], fixture["wid"]
    endpoint = f"/api/workspaces/{wid}/deliveries"
    scope = {"conversation_id": fixture["conversation"]}
    owner = client.get(endpoint, headers=fixture["owner"], params=scope)
    assert owner.status_code == 200 and owner.json()["items"] == []
    assert client.get(endpoint, headers=fixture["admin"], params=scope).status_code == 404
    other_wid = workspace(client, fixture["token"], "Separate output workspace")
    assert client.get(endpoint.replace(wid, other_wid),
                      headers=fixture["admin"], params=scope).status_code == 404


def test_functional_qa_output_rechecks_the_current_trusted_recipe(tmp_path, monkeypatch, signing_key):
    client, engine, factory, base, mid, task, task_path, delivery = setup_static_ready(tmp_path)
    try:
        monkeypatch.setenv("AGENTIC_COMPANY_ENABLE_TASK_FUNCTIONAL_QA", "true")
        root = base.removesuffix("/missions")
        wid = root.rsplit("/", 1)[-1]
        recipe = '{"artifact":"README.md","files":["README.md","tests/test_readme.py"]}'
        pins = {"test_revision_sha256": "a" * 64, "recipe_sha256": digest(recipe),
                "snapshot_sha256": "c" * 64, "sandbox_image_id": "sha256:" + "d" * 64}
        recipe_key = (task["id"], delivery["execution_id"])
        with factory.begin() as session:
            session.add(TaskQARecipeRow(task_id=recipe_key[0], execution_id=recipe_key[1],
                                       manifest_json=recipe, **pins))
        qa_path = task_path + "/functional-qa"
        queued = client.post(qa_path, json={"confirm": True, "expected_version": task["version"]})
        assert queued.status_code == 202, queued.text
        with factory.begin() as session:
            authority = trusted_task_inputs(session, wid, mid, task["id"])
            lease = claim_task_qa(session, runner_id="output-test-runner")
            verified = submit_task_qa_receipt(session, job_id=queued.json()["job_id"],
                runner_id=lease.runner_id, lease_token=lease.lease_token, authority=authority,
                receipt=receipt(**authority.expected.pins(), **pins), signing_keys={"trusted-local-runner-v1": KEY})
            assert verified.functional_tests == "passed"
        endpoint = root + "/deliveries"
        before = {item["source_kind"]: item for item in outputs(client, endpoint, task_id=task["id"])["items"]}
        qa = before["functional_qa"]
        assert qa["availability"] == "available" and qa["functional_tests"] == "passed"
        assert qa["review"] is None and not qa["release_ready"]
        assert client.get(qa_path).json()["evidence_current"] is True
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        with secured_client(str(engine.url), signing_key) as (signed, _, token, _):
            author = grant(signed, token, wid, "fixture-author", "editor")
            approver = grant(signed, token, wid, "fixture-approver", "reviewer")
            grant(signed, token, wid, "fixture-quality", "reviewer")
            # The legacy fixture prepared a patch without OIDC. Seed the
            # historical participants to exercise the real review boundary.
            with factory.begin() as session:
                draft = session.get(MissionPatchDraftRow, delivery["patch_id"])
                draft.requested_by_principal_id, draft.accepted_by_principal_id = author, approver
            details = client.get(qa_path).json()
            review_body = {"confirm": True, "job_id": details["job_id"], "expected_version": details["version"],
                           "evidence_run_id": details["evidence_run_id"], "verdict": "accepted",
                           "note": "The signed fixture matches the exact approved revision."}
            for subject, status in (("fixture-approver", 403), ("fixture-quality", 200)):
                reviewed = signed.post(qa_path + "/review", json=review_body,
                                       headers={"Authorization": "Bearer " + token(subject)})
                assert reviewed.status_code == status, reviewed.text
        checked = {item["source_kind"]: item for item in outputs(client, endpoint, task_id=task["id"])["items"]}
        assert checked["functional_qa"]["review"] == {
            "kind": "functional_qa", "decision": "accepted", "content_sha256": qa["content_sha256"],
        }
        with factory.begin() as session:
            execution = session.get(MissionExecutionRow, recipe_key[1])
            original = execution.replacement
            execution.replacement = "Changed execution bytes"
        changed = {item["source_kind"]: item for item in outputs(client, endpoint, task_id=task["id"])["items"]}
        for kind in ("applied_edit", "static_qa", "functional_qa"):
            assert changed[kind]["availability"] == "unavailable" and changed[kind]["review"] is None
        with factory.begin() as session:
            session.get(MissionExecutionRow, recipe_key[1]).replacement = original
            session.delete(session.get(TaskQARecipeRow, recipe_key))
        assert client.get(qa_path).status_code == 409
        current = client.get(qa_path, params={"execution_id": recipe_key[1]}).json()
        assert current["evidence_current"] is False and current["functional_tests"] == "not_run"
        after = {item["source_kind"]: item for item in outputs(client, endpoint, task_id=task["id"])["items"]}
        assert after["functional_qa"]["output_ref"] == qa["output_ref"]
        assert after["functional_qa"]["availability"] == "unavailable"
        assert after["functional_qa"]["review"] is None and after["functional_qa"]["content_sha256"] is None
        assert after["static_qa"] == before["static_qa"]
    finally:
        close(client, engine)
