"""Fail-closed validation of externally executed Task functional-QA evidence.

This is a pure verification boundary, not a job dispatcher or an approval API.
Only a trusted and isolated runner should hold the HMAC signing key. Signing
receipts, running untrusted tests and deciding release remain outside this module.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import re
from dataclasses import dataclass
from typing import Any, Mapping

_SHA256 = re.compile(r"^[a-f0-9]{64}$")
_FIELDS = frozenset({
    "schema_version", "workspace_id", "mission_id", "task_id", "execution_id",
    "worktree_id", "plan_sha256", "source_sha256", "static_qa_evidence_sha256",
    "test_revision_sha256", "recipe_sha256", "snapshot_sha256",
    "sandbox_image_id", "owner_agent_id", "owner_profile_version",
    "run_id", "runner_kind", "network_policy", "credential_policy",
    "read_only_root", "status", "exit_code", "tests_collected", "tests_passed",
    "tests_failed", "tests_skipped", "result_sha256", "attestation",
})
_BOUND_FIELDS = (
    "workspace_id", "mission_id", "task_id", "execution_id", "worktree_id",
    "plan_sha256", "source_sha256", "static_qa_evidence_sha256",
    "test_revision_sha256", "recipe_sha256", "snapshot_sha256",
    "sandbox_image_id", "owner_agent_id", "owner_profile_version",
)
_HASH_FIELDS = (
    "plan_sha256", "source_sha256", "static_qa_evidence_sha256",
    "test_revision_sha256", "recipe_sha256", "snapshot_sha256", "result_sha256",
)


class UntrustedQAReceipt(ValueError):
    """The receipt cannot be used to establish functional-test evidence."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class QAGateResult:
    state: str
    functional_tests: str
    release_ready: bool = False
    task_done: bool = False


def _canonical(content: Mapping[str, Any]) -> bytes:
    return json.dumps(
        content, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _valid_hash(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256.fullmatch(value))


def verify_task_qa_receipt(
    expected: Mapping[str, Any],
    receipt: Mapping[str, Any],
    trusted_signing_keys: Mapping[str, bytes],
) -> QAGateResult:
    """Verify exact artifact/test revisions and the trusted-runner signature.

    `expected` MUST come from canonical database state, never user input.
    `trusted_signing_keys` MUST be controlled by the verifying service and
    separate from any Agent, Git worker or untrusted sandbox environment.
    """
    if not isinstance(receipt, Mapping) or frozenset(receipt) != _FIELDS:
        raise UntrustedQAReceipt("QA_RECEIPT_SCHEMA_INVALID")
    if receipt["schema_version"] != 1 or type(receipt["schema_version"]) is not int:
        raise UntrustedQAReceipt("QA_RECEIPT_VERSION_UNSUPPORTED")
    signature = receipt["attestation"]
    if not isinstance(signature, dict) or frozenset(signature) != {"key_id", "signature"}:
        raise UntrustedQAReceipt("QA_ATTESTATION_INVALID")
    key_id, tag = signature["key_id"], signature["signature"]
    if not isinstance(key_id, str) or not isinstance(tag, str) or not _valid_hash(tag):
        raise UntrustedQAReceipt("QA_ATTESTATION_INVALID")
    key = trusted_signing_keys.get(key_id)
    if not isinstance(key, bytes) or len(key) < 32:
        raise UntrustedQAReceipt("QA_ATTESTATION_KEY_UNAVAILABLE")
    signed_payload = {name: receipt[name] for name in _FIELDS if name != "attestation"}
    try:
        actual_tag = hmac.new(key, _canonical(signed_payload), hashlib.sha256).hexdigest()
    except (TypeError, ValueError, OverflowError):
        raise UntrustedQAReceipt("QA_RECEIPT_SCHEMA_INVALID") from None
    if not hmac.compare_digest(actual_tag, tag):
        raise UntrustedQAReceipt("QA_ATTESTATION_MISMATCH")

    for field in _BOUND_FIELDS:
        if field not in expected or receipt[field] != expected[field]:
            raise UntrustedQAReceipt("QA_ARTIFACT_IDENTITY_MISMATCH")
    for field in _HASH_FIELDS:
        if not _valid_hash(receipt[field]):
            raise UntrustedQAReceipt("QA_HASH_INVALID")
    if not isinstance(receipt["sandbox_image_id"], str) or not re.fullmatch(
        r"sha256:[a-f0-9]{64}", receipt["sandbox_image_id"]
    ):
        raise UntrustedQAReceipt("QA_IMAGE_ID_INVALID")
    if not isinstance(receipt["run_id"], str) or not re.fullmatch(
        r"[A-Za-z0-9._:-]{8,128}", receipt["run_id"]
    ):
        raise UntrustedQAReceipt("QA_RUN_ID_INVALID")
    if type(receipt["owner_profile_version"]) is not int or receipt["owner_profile_version"] < 1:
        raise UntrustedQAReceipt("QA_AGENT_REVISION_INVALID")
    if (
        receipt["runner_kind"] != "trusted_isolated"
        or receipt["network_policy"] != "none"
        or receipt["credential_policy"] != "none"
        or receipt["read_only_root"] is not True
    ):
        raise UntrustedQAReceipt("QA_SANDBOX_POLICY_INVALID")
    for field in ("tests_collected", "tests_passed", "tests_failed", "tests_skipped"):
        if type(receipt[field]) is not int or receipt[field] < 0:
            raise UntrustedQAReceipt("QA_TEST_COUNTERS_INVALID")
    if receipt["tests_collected"] != (
        receipt["tests_passed"] + receipt["tests_failed"] + receipt["tests_skipped"]
    ):
        raise UntrustedQAReceipt("QA_TEST_COUNTERS_INVALID")
    if type(receipt["exit_code"]) is not int or receipt["exit_code"] < 0:
        raise UntrustedQAReceipt("QA_EXIT_STATUS_INVALID")
    if receipt["status"] == "failed":
        if receipt["exit_code"] == 0:
            raise UntrustedQAReceipt("QA_CONTRADICTORY_FAILURE")
        if receipt["tests_collected"] == 0 or receipt["tests_failed"] == 0:
            # A broken test harness/no actual failed assertion is not an
            # independent verdict that the Task's functional tests failed.
            return QAGateResult(state="functional_qa_blocked", functional_tests="not_run")
        return QAGateResult(state="functional_qa_failed", functional_tests="failed")
    if receipt["status"] != "passed":
        raise UntrustedQAReceipt("QA_RESULT_UNSUPPORTED")
    if (
        receipt["exit_code"] != 0
        or receipt["tests_collected"] < 1
        or receipt["tests_passed"] != receipt["tests_collected"]
        or receipt["tests_failed"] != 0
        or receipt["tests_skipped"] != 0
    ):
        raise UntrustedQAReceipt("QA_FALSE_TEST_PASS")
    return QAGateResult(
        state="functional_qa_ready_for_independent_review",
        functional_tests="passed",
    )
