"""Trusted parent attests actual runner status; never a release signal."""
import importlib.util
import hashlib
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "task_qa_operator", Path(__file__).resolve().parents[1] / "task_qa_operator.py"
)
operator = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(operator)

from agentic_company.task_qa_gate import verify_task_qa_receipt, UntrustedQAReceipt
from agentic_company.task_qa_flow import TaskQAJobRow
from agentic_company.task_qa_registry import TaskQARecipeRow


def job():
    return TaskQAJobRow(
        job_id="test-job-id", workspace_id="workspace-0001",
        mission_id="mission-0001", task_id="task-0001",
        execution_id="execution-0001", worktree_id="worktree-0001",
        plan_sha256="a" * 64, source_sha256="b" * 64,
        static_qa_evidence_sha256="c" * 64, owner_agent_id="agent-0001",
        owner_profile_version=1, test_revision_sha256="d" * 64,
        recipe_sha256="e" * 64, snapshot_sha256="f" * 64,
        sandbox_image_id="sha256:" + "0" * 64,
    )


def expected(row):
    return {k: getattr(row, k) for k in (
        "workspace_id", "mission_id", "task_id", "execution_id", "worktree_id",
        "plan_sha256", "source_sha256", "static_qa_evidence_sha256",
        "test_revision_sha256", "recipe_sha256", "snapshot_sha256",
        "sandbox_image_id", "owner_agent_id", "owner_profile_version",
    )}


def test_parent_attests_real_counts_never_release():
    row = job()
    key = b"q" * 32
    receipt = operator._attested_receipt(row, {
        "status": "passed", "exit_code": 0,
        "tests_collected": 3, "tests_passed": 3,
        "tests_failed": 0, "tests_skipped": 0,
        "result_sha256": "1" * 64,
    }, key_id="trusted-test-runner", key=key)
    verdict = verify_task_qa_receipt(expected(row), receipt, {"trusted-test-runner": key})
    assert verdict.functional_tests == "passed"
    assert verdict.state == "functional_qa_ready_for_independent_review"
    assert verdict.release_ready is False
    assert verdict.task_done is False
    receipt["tests_collected"] = 100
    with pytest.raises(UntrustedQAReceipt):
        verify_task_qa_receipt(expected(row), receipt, {"trusted-test-runner": key})


def test_runner_blocked_is_not_a_failed_assertion():
    row = job()
    key = b"q" * 32
    receipt = operator._attested_receipt(row, {
        "status": "blocked", "error_code": "SANDBOX_IMAGE_UNAVAILABLE",
        "functional_tests": "not_run", "release_ready": False,
    }, key_id="trusted-test-runner", key=key)
    verdict = verify_task_qa_receipt(expected(row), receipt, {"trusted-test-runner": key})
    assert verdict.state == "functional_qa_blocked"
    assert verdict.functional_tests == "not_run"
    assert receipt["tests_collected"] == 0
    assert receipt["exit_code"] == 125


def test_operator_refuses_mismatched_source_digest():
    from agentic_company.task_qa_registry import TaskQAExpected
    row = job()
    e = TaskQAExpected(**{k: getattr(row, k) for k in TaskQAExpected.__dataclass_fields__})
    manifest = {
        "workspace_id": "workspace-0001",
        "mission_id": "mission-0001",
        "execution_id": "execution-0001",
        "artifact": "src/calc.py",
        "files": [{"path": "src/calc.py", "sha256": "9" * 64}],
        "recipe": "pytest",
    }
    with pytest.raises(operator.OperatorBlocked, match="QA_MANIFEST_SOURCE_CHANGED"):
        operator._validated_manifest(manifest, e)
    with pytest.raises(operator.OperatorBlocked, match="QA_MANIFEST_SOURCE_PATH_CHANGED"):
        operator._validated_manifest(manifest, e, artifact_path="src/approved.py")


def test_archive_restores_exact_bytes_and_rejects_corruption(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    files = {"calc.py": b"answer = 42\n", "tests/test_calc.py": b"assert True\n"}
    for path, data in files.items():
        target = source / path
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(data)
    manifest = {
        "workspace_id": "workspace-0001", "mission_id": "mission-0001", "execution_id": "execution-0001",
        "artifact": "calc.py", "recipe": "pytest",
        "files": [{"path": path, "sha256": hashlib.sha256(data).hexdigest()} for path, data in files.items()],
    }
    snapshot, size, archive = operator._archive_snapshot(source, manifest)
    assert size == sum(map(len, files.values()))
    (source / "calc.py").write_bytes(b"answer = 0\n")
    pin = TaskQARecipeRow(artifact_size_bytes=size, artifact_archive=archive)
    restored = tmp_path / "restored"
    restored.mkdir()
    operator._restore_snapshot(pin, manifest, restored)
    assert operator._snapshot_hash(restored, manifest) == snapshot

    pin.artifact_archive = b'{"calc.py":"YQ==","tests/test_calc.py":"YQ=="}'
    corrupt = tmp_path / "corrupt"
    corrupt.mkdir()
    with pytest.raises(operator.OperatorBlocked, match="QA_ARCHIVE_INVALID"):
        operator._restore_snapshot(pin, manifest, corrupt)
