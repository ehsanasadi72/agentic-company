"""Static QA integration: canonical execution, isolated worker, no false QA PASS."""
import json
from datetime import timedelta

from agentic_company.db import MissionExecutionRow, QAAuditRow
from agentic_company.mission_delivery import digest
from agentic_company.mission_executor import process_one as execute_edit
from agentic_company.qa_worker import claim, finish, process_one as run_qa, recover_expired, utcnow
from test_delivery import queue_payload, setup_execution


def prepare(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path)
    endpoint = f"{base}/{mid}"
    assert client.post(endpoint + "/approve").status_code == 200
    queued = client.post(endpoint + "/execution", json=queue_payload(tree_id))
    assert queued.status_code == 202
    assert execute_edit(factory, root)
    assert client.get(endpoint + "/execution").json()["state"] == "review_ready"
    return client, engine, factory, root, endpoint, mid, location, queued.json()["id"]


def close(client, engine):
    client.__exit__(None, None, None)
    engine.dispose()


def test_qa_is_not_available_before_a_real_execution(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path)
    try:
        response = client.post(f"{base}/{mid}/execution/qa")
        assert response.status_code == 409
    finally:
        close(client, engine)


def test_canonical_qa_runs_once_and_remains_blocked_without_functional_tests(tmp_path):
    client, engine, factory, root, endpoint, mid, location, execution_id = prepare(tmp_path)
    try:
        qa = endpoint + "/execution/qa"
        created = client.post(qa)
        assert created.status_code == 202
        assert created.json()["state"] == "queued"
        assert created.json()["execution_id"] == execution_id
        assert client.post(qa).json()["execution_id"] == execution_id
        assert run_qa(factory, root)
        assert not run_qa(factory, root)
        record = client.get(qa).json()
        assert record["state"] == "blocked"  # byte integrity != functional QA
        assert record["report"]["functional_tests"] == "not_run"
        assert record["report"]["release_ready"] is False
        assert record["report"]["status"] == "blocked"
        assert record["report"]["artifact"]["execution_id"] == execution_id
        assert record["report"]["checks"][0]["code"] == "ARTIFACT_BYTES_MATCH"
        assert record["report"]["checks"][1]["status"] == "not_run"  # Markdown parser unavailable
        assert client.get(endpoint).json()["state"] == "review_ready"  # QA does not complete mission
        assert client.post(qa).json()["state"] == "blocked"
    finally:
        close(client, engine)


def test_qa_detects_file_changed_after_executor_and_preserves_history(tmp_path):
    client, engine, factory, root, endpoint, mid, location, execution_id = prepare(tmp_path)
    try:
        qa = endpoint + "/execution/qa"
        assert client.post(qa).status_code == 202
        (location / "README.md").write_text("After: DIFFERENT but valid text\n")
        assert run_qa(factory, root)
        report = client.get(qa).json()["report"]
        assert report["status"] == "failed"
        assert report["checks"][0]["code"] == "ARTIFACT_CHANGED"
        assert client.post(qa).json()["report"]["evidence_sha256"] == report["evidence_sha256"]
        assert client.post(qa + "/retry").status_code == 409
    finally:
        close(client, engine)


def test_qa_rejects_symlink_to_outside_workspace(tmp_path):
    client, engine, factory, root, endpoint, mid, location, execution_id = prepare(tmp_path)
    try:
        qa = endpoint + "/execution/qa"
        outside = tmp_path / "private.md"
        outside.write_text("private key would be here", encoding="utf-8")
        file = location / "README.md"
        file.unlink()
        file.symlink_to(outside)
        assert client.post(qa).status_code == 202
        assert run_qa(factory, root)
        record = client.get(qa).json()
        assert record["state"] == "failed"
        assert record["report"]["checks"][0]["code"] == "ARTIFACT_UNAVAILABLE_OR_UNSAFE"
        assert outside.read_text() == "private key would be here"
    finally:
        close(client, engine)


def test_qa_rejects_tampered_canonical_evidence(tmp_path):
    client, engine, factory, root, endpoint, mid, location, execution_id = prepare(tmp_path)
    try:
        with factory.begin() as session:
            execution = session.get(MissionExecutionRow, execution_id)
            data = json.loads(execution.evidence_json)
            data["after_sha256"] = "0" * 64
            execution.evidence_json = json.dumps(data)
        assert client.post(endpoint + "/execution/qa").status_code == 409
        with factory() as session:
            assert session.get(QAAuditRow, execution_id) is None
    finally:
        close(client, engine)


def test_qa_crash_is_fenced_requires_explicit_retry(tmp_path):
    client, engine, factory, root, endpoint, mid, location, execution_id = prepare(tmp_path)
    try:
        qa = endpoint + "/execution/qa"
        assert client.post(qa).status_code == 202
        current = utcnow()
        job = claim(factory, current=current)
        assert job is not None
        assert claim(factory, current=current) is None
        assert recover_expired(factory, current=current + timedelta(seconds=92)) == 1
        assert not finish(factory, execution_id, job[1], report=None, error="STALE_WORKER",
                          current=current + timedelta(seconds=92))
        assert client.get(qa).json()["state"] == "interrupted"
        assert client.post(qa + "/retry").status_code == 202
        assert run_qa(factory, root)
        assert client.get(qa).json()["state"] == "blocked"
        assert client.get(qa).json()["attempts"] == 2
        assert client.post(qa + "/retry").status_code == 409
    finally:
        close(client, engine)


def test_qa_source_scoping_prevents_other_workspaces(tmp_path):
    client, engine, factory, root, endpoint, mid, location, execution_id = prepare(tmp_path)
    try:
        foreign = client.post("/api/workspaces", json={
            "name": "Unrelated project", "blueprint_id": "blank"
        }).json()["id"]
        assert client.post(f"/api/workspaces/{foreign}/missions/{mid}/execution/qa").status_code == 404
        assert client.get(f"/api/workspaces/{foreign}/missions/{mid}/execution/qa").status_code == 404
        assert client.get(endpoint + "/execution/qa").json() is None
    finally:
        close(client, engine)


def test_model_patch_evidence_cannot_be_mislabeled_manual_qa(tmp_path):
    client, engine, factory, root, endpoint, mid, location, execution_id = prepare(tmp_path)
    try:
        with factory.begin() as session:
            execution = session.get(MissionExecutionRow, execution_id)
            evidence = json.loads(execution.evidence_json)
            evidence["provenance"] = "exact_patch_acceptance"
            evidence["proposal_id"] = "specific-model-patch"
            evidence["proposal_sha256"] = execution.replacement_sha256
            execution.evidence_json = json.dumps(evidence)
        response = client.post(endpoint + "/execution/qa")
        assert response.status_code == 409
        assert "proposal-bound" in response.json()["detail"]
        with factory() as session:
            assert session.get(QAAuditRow, execution_id) is None
    finally:
        close(client, engine)
