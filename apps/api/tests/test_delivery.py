"""Contract tests: exact plan approval, bounded file edit, no false DONE."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import pytest

from fastapi.testclient import TestClient
from sqlalchemy import select

from agentic_company.db import (
    GitWorktreeRow, MissionExecutionRow, MissionRow,
    RepositoryCheckoutRow, RepositorySourceRow, make_session_factory,
)
from agentic_company.main import create_app
from agentic_company.mission_delivery import digest
from agentic_company.mission_executor import EditFailure, apply_claimed_edit, claim, finish, process_one, recover_expired
from agentic_company.mission_graph import PlanDraft
from agentic_company.git_workspace import worktree_location


def setup_execution(tmp_path: Path, *, database_url: str | None = None):
    url = database_url or "sqlite:///" + str(tmp_path / "execution.db")
    engine, factory = make_session_factory(url)
    client = TestClient(create_app(url))
    client.__enter__()
    workspace = client.post("/api/workspaces", json={"name": "Development Team", "blueprint_id": "collaborative-team"}).json()
    wid = workspace["id"]
    base = f"/api/workspaces/{wid}/missions"
    mission = client.post(base, json={"objective": "Update documentation for a reproducible bug"}).json()
    mid = mission["id"]
    with factory.begin() as session:
        m = session.get(MissionRow, mid)
        m.state = "proposed"
        m.proposal_json = PlanDraft(
            summary="Improve the documentation for a reproducible defect.",
            steps=["Update the reproduction details in README.md"],
            acceptance_criteria=["Document exact reproduction steps"],
        ).model_dump_json()
        src = RepositorySourceRow(workspace_id=wid, url="https://github.com/example/repo.git", name="repo")
        session.add(src)
        session.flush()
        checkout = RepositoryCheckoutRow(workspace_id=wid, source_id=src.id, state="ready", revision_sha="a" * 40)
        session.add(checkout)
        session.flush()
        worktree = GitWorktreeRow(
            workspace_id=wid, checkout_id=checkout.id, task_label="test-doc",
            branch="agentic_company/work-test", state="ready", revision_sha="a" * 40,
        )
        session.add(worktree)
        session.flush()
        source_id, tree_id = src.id, worktree.id
    root = tmp_path / "repos"
    location = worktree_location(root, wid, source_id, tree_id)
    location.mkdir(parents=True)
    (location / "README.md").write_text("Before: broken example\n", encoding="utf-8")
    return client, engine, factory, root, base, mid, tree_id, location


def queue_payload(tree_id, replacement="After: working example\n"):
    return {
        "worktree_id": tree_id, "file_path": "README.md",
        "expected_sha256": digest("Before: broken example\n"),
        "replacement": replacement, "confirm": True,
    }


def test_requires_exact_approved_plan_and_ready_worktree(tmp_path):
    client, engine, factory, root, base, mid, tree_id, _ = setup_execution(tmp_path)
    try:
        endpoint = f"{base}/{mid}"
        assert client.post(endpoint + "/execution", json=queue_payload(tree_id)).status_code == 409
        assert client.post(endpoint + "/approve").status_code == 200
        assert client.post(endpoint + "/approve").status_code == 200
        wrong = queue_payload("00000000-0000-4000-8000-000000000000")
        assert client.post(endpoint + "/execution", json=wrong).status_code == 409
        with factory.begin() as session:
            session.get(MissionRow, mid).proposal_json = "{}"
        assert client.post(endpoint + "/execution", json=queue_payload(tree_id)).status_code == 409
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_exact_file_edit_produces_integrity_evidence_but_not_done(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path)
    try:
        endpoint = f"{base}/{mid}"
        assert client.post(endpoint + "/approve").status_code == 200
        request = queue_payload(tree_id)
        first = client.post(endpoint + "/execution", json=request)
        assert first.status_code == 202
        eid = first.json()["id"]
        assert client.post(endpoint + "/execution", json=request).json()["id"] == eid
        assert client.post(endpoint + "/execution", json=queue_payload(tree_id, "Different")).status_code == 409
        assert process_one(factory, root)
        assert not process_one(factory, root)
        after = client.get(endpoint + "/execution").json()
        assert after["state"] == "review_ready"
        assert after["evidence"]["verification"] == "byte_integrity_only"
        assert after["evidence"]["functional_tests"] == "not_run"
        assert after["evidence"]["review_required"] is True
        assert after["evidence"]["after_sha256"] == digest(request["replacement"])
        assert (location / "README.md").read_text() == request["replacement"]
        assert client.get(endpoint).json()["state"] == "review_ready"
        review = client.post(endpoint + "/execution/review", json={
            "decision": "accepted", "note": "Reviewed the exact content update; tests were not run."
        })
        assert review.status_code == 200
        assert review.json()["state"] == "reviewed"
        assert client.get(endpoint).json()["state"] == "reviewed"
        assert client.post(endpoint + "/execution/review", json={
            "decision": "accepted", "note": "Trying to review a second time."
        }).status_code == 409
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_malicious_target_paths_fail_validation_before_queue(tmp_path):
    client, engine, factory, root, base, mid, tree_id, _ = setup_execution(tmp_path)
    try:
        target = f"{base}/{mid}"
        client.post(target + "/approve")
        for path in [
            "../outside.md", "sub/../../file.py", ".git/config", ".env", "secrets/secret.py",
            "/tmp/test.py", "src//test.py", "src/./test.py", "src/node_modules/a.ts",
            "notes.exe", "a\\b.ts",
        ]:
            p = queue_payload(tree_id)
            p["file_path"] = path
            assert client.post(target + "/execution", json=p).status_code == 422, path
        p = queue_payload(tree_id)
        p["confirm"] = False
        assert client.post(target + "/execution", json=p).status_code == 422
        assert client.get(target + "/execution").json() is None
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_existing_symlink_and_wrong_preimage_are_not_modified(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path)
    try:
        endpoint = f"{base}/{mid}"
        client.post(endpoint + "/approve")
        outside = tmp_path / "outside.md"
        outside.write_text("private content", encoding="utf-8")
        (location / "README.md").unlink()
        (location / "README.md").symlink_to(outside)
        result = client.post(endpoint + "/execution", json=queue_payload(tree_id))
        assert result.status_code == 202
        assert process_one(factory, root)
        assert client.get(endpoint + "/execution").json()["error_code"] == "UNSAFE_TARGET"
        assert outside.read_text() == "private content"
        assert client.post(endpoint + "/execution/retry").status_code == 202
        (location / "README.md").unlink()
        (location / "README.md").write_text("Concurrent change", encoding="utf-8")
        assert process_one(factory, root)
        assert client.get(endpoint + "/execution").json()["error_code"] == "PREIMAGE_MISMATCH"
        assert (location / "README.md").read_text() == "Concurrent change"
        assert client.post(endpoint + "/execution/retry").status_code == 409
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_crash_fencing_and_recovery_preserve_file_changes(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path)
    try:
        endpoint = f"{base}/{mid}"
        client.post(endpoint + "/approve")
        first = client.post(endpoint + "/execution", json=queue_payload(tree_id)).json()
        start = datetime.now(timezone.utc)
        lease = claim(factory, now=start)
        assert lease and lease[0] == first["id"]
        assert claim(factory, now=start) is None
        assert recover_expired(factory, now=start + timedelta(seconds=91)) == 1
        assert not finish(factory, first["id"], lease[1], evidence={"after_sha256": digest("After: working example\n")})
        assert client.get(endpoint + "/execution").json()["state"] == "interrupted"
        with pytest.raises(EditFailure, match="EXECUTION_LEASE_LOST"):
            apply_claimed_edit(factory, root, lease[0], lease[1], lease[2])
        assert (location / "README.md").read_text() == "Before: broken example\n"
        assert client.post(endpoint + "/execution/retry").status_code == 409
        (location / "README.md").write_text("After: working example\n", encoding="utf-8")
        assert process_one(factory, root)
        assert not process_one(factory, root)
        evidence = client.get(endpoint + "/execution").json()["evidence"]
        assert evidence["recovered_prior_write"] is True
        assert evidence["reconciled_after_interrupt"] is True
        assert evidence["effect_attribution"] == "unknown"
        assert evidence["functional_tests"] == "not_run"
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_interrupted_preimage_requires_readback_before_human_retry(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path)
    try:
        endpoint = f"{base}/{mid}"
        assert client.post(endpoint + "/approve").status_code == 200
        assert client.post(endpoint + "/execution", json=queue_payload(tree_id)).status_code == 202
        start = datetime.now(timezone.utc)
        assert claim(factory, now=start)
        assert recover_expired(factory, now=start + timedelta(seconds=91)) == 1
        assert client.post(endpoint + "/execution/retry").status_code == 409
        assert process_one(factory, root)
        after = client.get(endpoint + "/execution").json()
        assert after["state"] == "interrupted" and after["error_code"] == "EXECUTION_PREIMAGE_PRESENT"
        assert (location / "README.md").read_text() == "Before: broken example\n"
        assert client.post(endpoint + "/execution/retry").status_code == 202
        assert process_one(factory, root)
        assert client.get(endpoint + "/execution").json()["state"] == "review_ready"
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_interrupted_divergent_file_stays_blocked_without_rewrite(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path)
    try:
        endpoint = f"{base}/{mid}"
        assert client.post(endpoint + "/approve").status_code == 200
        assert client.post(endpoint + "/execution", json=queue_payload(tree_id)).status_code == 202
        start = datetime.now(timezone.utc)
        assert claim(factory, now=start)
        assert recover_expired(factory, now=start + timedelta(seconds=91)) == 1
        (location / "README.md").write_text("Other actor changed this file\n")
        assert process_one(factory, root)
        after = client.get(endpoint + "/execution").json()
        assert after["state"] == "interrupted" and after["error_code"] == "EXECUTION_POSTIMAGE_CONFLICT"
        assert client.post(endpoint + "/execution/retry").status_code == 409
        assert (location / "README.md").read_text() == "Other actor changed this file\n"
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_cross_workspace_approval_and_evidence_are_inaccessible(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path)
    try:
        another = client.post("/api/workspaces", json={"name": "Another Company", "blueprint_id": "autonomous-company"}).json()["id"]
        url = f"/api/workspaces/{another}/missions/{mid}"
        assert client.post(url + "/approve").status_code == 404
        assert client.get(url + "/execution").status_code == 404
        assert client.post(url + "/execution", json=queue_payload(tree_id)).status_code == 404
        assert client.post(url + "/execution/retry").status_code == 404
    finally:
        client.__exit__(None, None, None)
        engine.dispose()
