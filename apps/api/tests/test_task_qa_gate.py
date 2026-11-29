"""No signed receipt ever authorizes release or marks a Task done."""
from __future__ import annotations

import hashlib
import hmac
from copy import deepcopy

import pytest

from agentic_company.task_qa_gate import (
    UntrustedQAReceipt, _canonical, verify_task_qa_receipt,
)

KEY = b"qa-runner-trust-root-with-at-least-32-bytes-of-entropy-for-tests"
HASH = lambda letter: letter * 64
EXPECTED = {
    "workspace_id": "workspace-123", "mission_id": "mission-123",
    "task_id": "task-123", "execution_id": "execution-123",
    "worktree_id": "worktree-123", "owner_agent_id": "agent-123",
    "owner_profile_version": 4, "plan_sha256": HASH("a"),
    "source_sha256": HASH("b"), "static_qa_evidence_sha256": HASH("c"),
    "test_revision_sha256": HASH("d"), "recipe_sha256": HASH("e"),
    "snapshot_sha256": HASH("f"), "sandbox_image_id": "sha256:" + HASH("0"),
}


def receipt(**updates):
    value = {
        "schema_version": 1, **EXPECTED,
        "run_id": "sandbox-job-12345", "runner_kind": "trusted_isolated",
        "network_policy": "none", "credential_policy": "none",
        "read_only_root": True, "status": "passed", "exit_code": 0,
        "tests_collected": 2, "tests_passed": 2, "tests_failed": 0,
        "tests_skipped": 0, "result_sha256": HASH("1"),
    }
    value.update(updates)
    value["attestation"] = {
        "key_id": "trusted-local-runner-v1",
        "signature": hmac.new(KEY, _canonical(value), hashlib.sha256).hexdigest(),
    }
    return value


def verify(record):
    return verify_task_qa_receipt(EXPECTED, record, {"trusted-local-runner-v1": KEY})


def reject(record, code):
    with pytest.raises(UntrustedQAReceipt, match=code):
        verify(record)


def test_verified_pass_is_review_ready_never_done_or_released():
    result = verify(receipt())
    assert result.functional_tests == "passed"
    assert result.state == "functional_qa_ready_for_independent_review"
    assert result.task_done is False
    assert result.release_ready is False


def test_valid_failing_tests_remain_failed_not_done():
    result = verify(receipt(status="failed", exit_code=1,
                            tests_collected=2, tests_passed=1, tests_failed=1))
    assert result.functional_tests == "failed"
    assert result.task_done is False and result.release_ready is False


@pytest.mark.parametrize("field,replacement", [
    ("task_id", "task-foreign"), ("plan_sha256", HASH("2")),
    ("source_sha256", HASH("3")), ("execution_id", "different-execution"),
    ("recipe_sha256", HASH("4")), ("test_revision_sha256", HASH("5")),
    ("sandbox_image_id", "sha256:" + HASH("6")),
    ("static_qa_evidence_sha256", HASH("7")),
    ("owner_profile_version", 5),
])
def test_signed_receipt_for_other_identity_is_rejected(field, replacement):
    reject(receipt(**{field: replacement}), "QA_ARTIFACT_IDENTITY_MISMATCH")


def test_unsigned_mutation_fails_signature_validation():
    record = receipt()
    record["tests_passed"] = 99
    reject(record, "QA_ATTESTATION_MISMATCH")


@pytest.mark.parametrize("changes,code", [
    ({"tests_collected": 0, "tests_passed": 0}, "QA_FALSE_TEST_PASS"),
    ({"tests_collected": 1, "tests_passed": 0, "tests_skipped": 1}, "QA_FALSE_TEST_PASS"),
    ({"tests_collected": 2, "tests_passed": 1, "tests_failed": 1}, "QA_FALSE_TEST_PASS"),
    ({"exit_code": 1}, "QA_FALSE_TEST_PASS"),
    ({"runner_kind": "model"}, "QA_SANDBOX_POLICY_INVALID"),
    ({"network_policy": "full"}, "QA_SANDBOX_POLICY_INVALID"),
    ({"credential_policy": "inherited"}, "QA_SANDBOX_POLICY_INVALID"),
    ({"read_only_root": False}, "QA_SANDBOX_POLICY_INVALID"),
    ({"tests_passed": True}, "QA_TEST_COUNTERS_INVALID"),
    ({"result_sha256": "not-a-hash"}, "QA_HASH_INVALID"),
    ({"status": "done"}, "QA_RESULT_UNSUPPORTED"),
])
def test_fail_closed_claims(changes, code):
    reject(receipt(**changes), code)


def test_no_unknown_properties_or_missing_fields():
    extra = receipt()
    extra["release_ready"] = True
    reject(extra, "QA_RECEIPT_SCHEMA_INVALID")
    missing = receipt()
    missing.pop("sandbox_image_id")
    reject(missing, "QA_RECEIPT_SCHEMA_INVALID")


def test_untrusted_or_missing_signing_key():
    with pytest.raises(UntrustedQAReceipt, match="QA_ATTESTATION_KEY_UNAVAILABLE"):
        verify_task_qa_receipt(EXPECTED, receipt(), {})
    bad_key = receipt()
    bad_key["attestation"]["signature"] = "f" * 64
    reject(bad_key, "QA_ATTESTATION_MISMATCH")


def test_zero_collected_test_harness_error_is_blocked_not_failed():
    result = verify(receipt(status="failed", exit_code=127, tests_collected=0,
                            tests_passed=0, tests_failed=0))
    assert result.state == "functional_qa_blocked"
    assert result.functional_tests == "not_run"
    assert result.task_done is False and result.release_ready is False


def test_failed_assertions_with_zero_exit_code_is_contradictory():
    reject(receipt(status="failed", exit_code=0, tests_collected=2,
                   tests_passed=1, tests_failed=1), "QA_CONTRADICTORY_FAILURE")


def test_unsafe_runner_id_is_rejected_even_when_signed():
    reject(receipt(run_id="run-id-with\nnewline"), "QA_RUN_ID_INVALID")
