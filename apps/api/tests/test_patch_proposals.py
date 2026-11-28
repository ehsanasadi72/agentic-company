"""Patch proposal acceptance: scope, snapshot isolation, crash fencing and no fake QA."""
from datetime import timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from langgraph.checkpoint.memory import MemorySaver

from agentic_company.db import MissionPatchDraftRow
from agentic_company.mission_delivery import digest
from agentic_company.mission_executor import process_one as execute_edit
from agentic_company.qa_worker import process_one as run_qa
from agentic_company.patch_model_worker import (
    CodeSuggestion, build_patch_graph, claim as model_claim,
    finish as model_finish, process_one as draft_patch,
)
from agentic_company.patch_snapshot_worker import (
    claim as snapshot_claim, finish as snapshot_finish,
    now, process_one as snapshot_file, read_scoped_file,
    recover_expired,
)
from test_delivery import setup_execution


def request_url(base, mid):
    return f"{base}/{mid}/patch-draft"


def payload(tree_id, file_path="README.md"):
    return {
        "worktree_id": tree_id, "file_path": file_path,
        "instruction": "Correct the README example while preserving existing documentation.",
        "consent_send_source_to_model": True,
    }


def valid_suggestion(_row_id, state):
    assert state["file_path"] == "README.md"
    assert state["instruction"] == "Correct the README example while preserving existing documentation."
    assert state["original"] == "Before: broken example\n"
    return CodeSuggestion(
        replacement="After: fixed example\n",
        rationale="Update the example with an accurate reproduction and expected response.",
        suggested_tests=["Inspect new README content", "Check user documentation"],
    )


def test_patch_request_requires_consent_plan_and_ready_worktree(tmp_path):
    client, engine, factory, root, base, mid, tree_id, _ = setup_execution(tmp_path)
    try:
        target = request_url(base, mid)
        assert client.post(target, json=payload(tree_id)).status_code == 409
        assert client.post(f"{base}/{mid}/approve").status_code == 200
        assert client.post(target, json={
            "worktree_id": tree_id, "file_path": "README.md",
            "instruction": "Correct the README example while preserving existing documentation.",
            "consent_send_source_to_model": False,
        }).status_code == 422
        assert client.post(target, json={**payload(tree_id), "instruction": " " * 20}).status_code == 422
        assert client.post(target, json={**payload(tree_id), "instruction": "Too short"}).status_code == 422
        assert client.post(target, json=payload(tree_id, "../escape.py")).status_code == 422
        assert client.post(target, json=payload(tree_id, ".env")).status_code == 422
        assert client.post(target, json=payload("nonexistent")).status_code == 409
        first = client.post(target, json=payload(tree_id))
        assert first.status_code == 202
        assert first.json()["state"] == "queued"
        assert client.post(target, json=payload(tree_id)).json()["id"] == first.json()["id"]
        assert client.post(target, json=payload(tree_id, "src/other.py")).status_code == 409
        assert client.get(target).json()["replacement"] is None
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_complete_proposal_is_reviewed_before_existing_executor_runs(tmp_path):
    client, engine, factory, root, base, mid, tree_id, worktree = setup_execution(tmp_path)
    try:
        assert client.post(f"{base}/{mid}/approve").status_code == 200
        target = request_url(base, mid)
        assert client.post(target, json=payload(tree_id)).status_code == 202
        assert snapshot_file(factory, root)
        after_snapshot = client.get(target).json()
        assert after_snapshot["state"] == "ready_for_model"
        assert after_snapshot["replacement"] is None
        assert (worktree / "README.md").read_text() == "Before: broken example\n"
        assert draft_patch(factory, "sqlite:///unused", suggest=valid_suggestion)
        proposed = client.get(target).json()
        assert proposed["state"] == "proposed"
        assert proposed["original"] == "Before: broken example\n"
        assert proposed["replacement"] == "After: fixed example\n"
        assert proposed["preimage_sha256"] == digest(proposed["original"])
        assert proposed["proposed_sha256"] == digest(proposed["replacement"])
        assert proposed["suggested_tests"] == [
            "Inspect new README content", "Check user documentation"
        ]
        assert (worktree / "README.md").read_text() == proposed["original"]
        # A client cannot reinterpret model text via the generic edit route.
        arbitrary = {
            "worktree_id": tree_id, "file_path": "README.md",
            "expected_sha256": proposed["preimage_sha256"],
            "replacement": "malicious different replacement", "confirm": True,
        }
        assert client.post(f"{base}/{mid}/execution", json=arbitrary).status_code == 409

        # Only an exact proposal ID and SHA, with explicit user confirmation,
        # may produce an execution. Retry of that same acceptance is idempotent.
        approval_payload = {
            "proposal_id": proposed["id"],
            "expected_proposal_sha256": proposed["proposed_sha256"],
            "confirm": True,
        }
        assert client.post(target + "/accept", json={**approval_payload, "confirm": False}).status_code == 422
        assert client.post(target + "/accept", json={**approval_payload, "proposal_id": "unknown"}).status_code == 409
        assert client.post(target + "/accept", json={
            **approval_payload, "expected_proposal_sha256": "a" * 64,
        }).status_code == 409
        assert (worktree / "README.md").read_text() == proposed["original"]
        accepted = client.post(target + "/accept", json=approval_payload)
        assert accepted.status_code == 202, accepted.text
        assert accepted.json()["proposal_id"] == proposed["id"]
        assert accepted.json()["proposal_sha256"] == proposed["proposed_sha256"]
        again = client.post(target + "/accept", json=approval_payload)
        assert again.status_code == 202
        assert again.json()["execution_id"] == accepted.json()["execution_id"]
        assert (worktree / "README.md").read_text() == proposed["original"]
        assert execute_edit(factory, root)
        evidence = client.get(f"{base}/{mid}/execution").json()
        assert evidence["state"] == "review_ready"
        assert evidence["evidence"]["functional_tests"] == "not_run"
        assert evidence["evidence"]["proposal_id"] == proposed["id"]
        assert evidence["evidence"]["proposal_sha256"] == proposed["proposed_sha256"]
        assert evidence["evidence"]["provenance"] == "exact_patch_acceptance"
        qa_url = f"{base}/{mid}/execution/qa"
        queued_qa = client.post(qa_url)
        assert queued_qa.status_code == 202, queued_qa.text
        assert run_qa(factory, root)
        qa_record = client.get(qa_url).json()
        assert qa_record["state"] == "blocked"  # static checks are not functional QA
        assert qa_record["report"]["artifact"]["source_kind"] == "model"
        assert qa_record["report"]["artifact"]["proposal_id"] == proposed["id"]
        assert qa_record["report"]["artifact"]["proposal_sha256"] == proposed["proposed_sha256"]
        assert qa_record["report"]["functional_tests"] == "not_run"
        assert qa_record["report"]["release_ready"] is False
        assert (worktree / "README.md").read_text() == proposed["replacement"]
        assert client.get(f"{base}/{mid}").json()["state"] == "review_ready"
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_patch_model_without_credentials_is_blocked_and_requires_explicit_retry(tmp_path):
    client, engine, factory, root, base, mid, tree_id, worktree = setup_execution(tmp_path)
    try:
        client.post(f"{base}/{mid}/approve")
        target = request_url(base, mid)
        client.post(target, json=payload(tree_id))
        assert snapshot_file(factory, root)

        def missing_key(*_args):
            raise RuntimeError("MODEL_NOT_CONFIGURED")

        assert draft_patch(factory, "sqlite:///unused", suggest=missing_key)
        record = client.get(target).json()
        assert record["state"] == "blocked" and record["error_code"] == "MODEL_NOT_CONFIGURED"
        assert record["replacement"] is None
        assert (worktree / "README.md").read_text() == "Before: broken example\n"
        assert client.post(target + "/retry").status_code == 202
        assert draft_patch(factory, "sqlite:///unused", suggest=valid_suggestion)
        assert client.get(target).json()["state"] == "proposed"
        assert client.post(target + "/retry").status_code == 409
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_snapshot_refuses_symlinks_and_prevents_outside_reads(tmp_path):
    client, engine, factory, root, base, mid, tree_id, worktree = setup_execution(tmp_path)
    try:
        client.post(f"{base}/{mid}/approve")
        outside = tmp_path / "outside.md"
        outside.write_text("secret outside\n", encoding="utf-8")
        (worktree / "nested").mkdir()
        (worktree / "nested" / "escape.md").symlink_to(outside)
        client.post(request_url(base, mid), json=payload(tree_id, "nested/escape.md"))
        assert snapshot_file(factory, root)
        rec = client.get(request_url(base, mid)).json()
        assert rec["state"] == "failed"
        assert rec["replacement"] is None
        assert rec["error_code"] in {"SOURCE_READ_FAILED", "UNSUPPORTED_SOURCE"}
        assert outside.read_text() == "secret outside\n"
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_expired_snapshot_claim_fences_stale_worker(tmp_path):
    client, engine, factory, root, base, mid, tree_id, worktree = setup_execution(tmp_path)
    try:
        client.post(f"{base}/{mid}/approve")
        client.post(request_url(base, mid), json=payload(tree_id))
        claimed = snapshot_claim(factory)
        assert claimed is not None
        token = claimed[1]
        expired_at = now() + timedelta(seconds=95)
        assert recover_expired(factory, current=expired_at) == 1
        assert not snapshot_finish(
            factory, mid, token, text="tampered", sha=digest("tampered"), current=expired_at
        )
        assert client.get(request_url(base, mid)).json()["state"] == "interrupted"
        assert client.post(request_url(base, mid) + "/retry").status_code == 202
        assert snapshot_file(factory, root)
        assert client.get(request_url(base, mid)).json()["state"] == "ready_for_model"
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_stale_model_claim_does_not_overwrite_newer_mission_plan(tmp_path):
    client, engine, factory, root, base, mid, tree_id, _ = setup_execution(tmp_path)
    try:
        client.post(f"{base}/{mid}/approve")
        client.post(request_url(base, mid), json=payload(tree_id))
        assert snapshot_file(factory, root)
        claimed = model_claim(factory)
        assert claimed is not None
        _, mission_id, token, context = claimed
        assert mission_id == mid
        with factory.begin() as session:
            from agentic_company.db import MissionRow
            session.get(MissionRow, mid).state = "execution_queued"
        assert model_finish(
            factory, mid, token, answer=valid_suggestion("id", context)
        )
        record = client.get(request_url(base, mid)).json()
        assert record["state"] == "invalid"
        assert record["replacement"] is None
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_patch_node_is_a_real_bounded_langgraph_node():
    graph = build_patch_graph(lambda state: CodeSuggestion(
        replacement="updated\n",
        rationale="Update this file while preserving the unrelated behaviors.",
        suggested_tests=["Run docs verification"],
    ), MemorySaver())
    result = graph.invoke({
        "mission_objective": "Fix a documented regression",
        "approved_plan": "Fix README",
        "file_path": "README.md",
        "original": "old\n",
    }, {"configurable": {"thread_id": "patch-test-1"}})
    assert result["suggestion"]["replacement"] == "updated\n"
    assert len(result["suggestion"]["suggested_tests"]) == 1


def test_static_qa_rejects_model_proposal_tampering(tmp_path):
    client, engine, factory, root, base, mid, tree_id, worktree = setup_execution(tmp_path)
    try:
        assert client.post(f"{base}/{mid}/approve").status_code == 200
        endpoint = request_url(base, mid)
        assert client.post(endpoint, json=payload(tree_id)).status_code == 202
        assert snapshot_file(factory, root)
        assert draft_patch(factory, "sqlite:///unused", suggest=valid_suggestion)
        proposal = client.get(endpoint).json()
        assert client.post(endpoint + "/accept", json={
            "proposal_id": proposal["id"],
            "expected_proposal_sha256": proposal["proposed_sha256"],
            "confirm": True,
        }).status_code == 202
        assert execute_edit(factory, root)
        # An apparently valid byte-level execution cannot authorize QA if
        # its original accepted model proposal was silently substituted.
        with factory.begin() as session:
            row = session.scalar(select(MissionPatchDraftRow).where(
                MissionPatchDraftRow.mission_id == mid
            ))
            assert row is not None
            row.replacement_sha256 = "0" * 64
        result = client.post(f"{base}/{mid}/execution/qa")
        assert result.status_code == 409
        assert "proposal" in result.json()["detail"].lower()
        assert client.get(f"{base}/{mid}/execution/qa").json() is None
        assert (worktree / "README.md").read_text() == proposal["replacement"]
    finally:
        client.__exit__(None, None, None)
        engine.dispose()
