"""Offline E2E: actual Docker pytest -> trusted signed receipt -> durable DB job.

The fixture identities are synthetic. Production Task identity is additionally
verified by test_task_qa_bridge.py against canonical Task/Execution/Static QA.
This smoke never approves a real Task or a release.
"""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from agentic_company.db import Base
from agentic_company.migration_check import verify_schema
from agentic_company.task_qa_flow import (
    TrustedQAInputs, claim_task_qa, job_summary, queue_task_qa, submit_task_qa_receipt,
)
from agentic_company.task_qa_registry import TaskQAExpected, TaskQARecipeRow
from functional_qa_sandbox import run, snapshot
from task_qa_operator import _attested_receipt

KEY_ID = "ci-synthetic-qa-runner"
KEY = b"ci-only-not-a-production-credential-" * 2


def main():
    repo = Path(__file__).resolve().parents[1]
    root = repo / "examples" / "qa-python"
    manifest = json.loads((repo / "examples" / "qa-python-manifest.json").read_text())
    result = run(manifest, root, capture_counts=True)
    assert result["status"] == "passed", result.get("error_code")
    assert result["tests_collected"] > 0
    assert result["tests_passed"] == result["tests_collected"]
    assert len(result["result_sha256"]) == 64

    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp) / "staging"
        stage.mkdir()
        pinned_snapshot = snapshot(root, manifest, stage)

    artifact_sha = next(x["sha256"] for x in manifest["files"] if x["path"] == manifest["artifact"])
    expected = TaskQAExpected(
        workspace_id=manifest["workspace_id"], mission_id=manifest["mission_id"],
        task_id="ci-task-0001", execution_id=manifest["execution_id"],
        worktree_id="ci-worktree-0001", plan_sha256="1" * 64,
        source_sha256=artifact_sha, static_qa_evidence_sha256="2" * 64,
        owner_agent_id="ci-agent-0001", owner_profile_version=1,
    )
    authority = TrustedQAInputs(expected=expected, execution_state="review_ready",
                                static_qa_state="integrity_verified", task_state="active")
    engine = create_engine("sqlite+pysqlite:///:memory:")
    try:
        Base.metadata.create_all(engine)
        verify_schema(engine)
        with Session(engine, expire_on_commit=False) as session:
            with session.begin():
                session.add(TaskQARecipeRow(
                    task_id=expected.task_id, execution_id=expected.execution_id,
                    test_revision_sha256="3" * 64, recipe_sha256="4" * 64,
                    snapshot_sha256=pinned_snapshot,
                    sandbox_image_id=result["sandbox_image_id"],
                    manifest_json=json.dumps(manifest),
                ))
            with session.begin():
                job = queue_task_qa(session, authority=authority)
            with session.begin():
                lease = claim_task_qa(session, runner_id="ci-synthetic-runner-0001")
            assert lease is not None and lease.job_id == job.job_id
            receipt = _attested_receipt(job, result, key_id=KEY_ID, key=KEY)
            with session.begin():
                done = submit_task_qa_receipt(
                    session, job_id=job.job_id, runner_id=lease.runner_id,
                    lease_token=lease.lease_token, authority=authority,
                    receipt=receipt, signing_keys={KEY_ID: KEY},
                )
            summary = job_summary(done)
            assert summary["functional_tests"] == "passed"
            assert summary["state"] == "functional_qa_ready_for_independent_review"
            assert summary["task_done"] is False
            assert summary["release_ready"] is False
            assert summary["evidence_run_id"] == receipt["run_id"]
            print("Task Functional QA E2E PASS: real offline Docker test, signed receipt, persisted DB state, no DONE")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
