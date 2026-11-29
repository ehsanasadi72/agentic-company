"""Receipts must be grounded to independent operator pins and replay-proof storage."""
from dataclasses import replace
from copy import deepcopy

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from agentic_company.task_qa_gate import UntrustedQAReceipt
from agentic_company.task_qa_registry import (
    QARegistryBase, TaskQAExpected, TaskQARecipeRow, TaskQAReceiptRow,
    QAEvidenceConflict, ingest_task_receipt, receipt_summary,
)
from test_task_qa_gate import EXPECTED, KEY, receipt


@pytest.fixture
def db():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    QARegistryBase.metadata.create_all(engine)
    with Session(engine) as session:
        session.add(TaskQARecipeRow(
            task_id=EXPECTED["task_id"], execution_id=EXPECTED["execution_id"],
            test_revision_sha256=EXPECTED["test_revision_sha256"],
            recipe_sha256=EXPECTED["recipe_sha256"],
            snapshot_sha256=EXPECTED["snapshot_sha256"],
            sandbox_image_id=EXPECTED["sandbox_image_id"],
        ))
        session.commit()
    yield engine
    engine.dispose()


def canonical():
    keys = {k: EXPECTED[k] for k in TaskQAExpected.__dataclass_fields__}
    return TaskQAExpected(**keys)


def test_append_signed_success_but_never_task_done(db):
    with Session(db) as session:
        row = ingest_task_receipt(session, expected=canonical(), receipt=receipt(),
                                  signing_keys={"trusted-local-runner-v1": KEY})
        summary = receipt_summary(row)
        assert summary["functional_tests"] == "passed"
        assert summary["state"] == "functional_qa_ready_for_independent_review"
        assert summary["task_done"] is False and summary["release_ready"] is False
        session.commit()
    with Session(db) as session:
        assert session.scalar(select(TaskQAReceiptRow)).run_id == "sandbox-job-12345"


def test_identical_replay_is_idempotent(db):
    signed = receipt()
    with Session(db) as session:
        a = ingest_task_receipt(session, expected=canonical(), receipt=signed,
                                signing_keys={"trusted-local-runner-v1": KEY})
        session.commit()
        b = ingest_task_receipt(session, expected=canonical(), receipt=signed,
                                signing_keys={"trusted-local-runner-v1": KEY})
        assert a.run_id == b.run_id
        assert len(session.scalars(select(TaskQAReceiptRow)).all()) == 1


@pytest.mark.parametrize("field,value", [("workspace_id", "different-workspace"),
    ("receipt_json", "{}"), ("result_state", "functional_qa_blocked")])
def test_identical_replay_rejects_a_mismatched_storage_row(db, field, value):
    signed = receipt()
    with Session(db) as session:
        row = ingest_task_receipt(session, expected=canonical(), receipt=signed,
                                  signing_keys={"trusted-local-runner-v1": KEY})
        setattr(row, field, value)
        session.commit()
        with pytest.raises(QAEvidenceConflict, match="QA_RUN_ID_ALREADY_USED"):
            ingest_task_receipt(session, expected=canonical(), receipt=signed,
                                signing_keys={"trusted-local-runner-v1": KEY})


def test_conflicting_run_id_fails_even_with_valid_signature(db):
    with Session(db) as session:
        ingest_task_receipt(session, expected=canonical(), receipt=receipt(),
                            signing_keys={"trusted-local-runner-v1": KEY})
        session.commit()
        from test_task_qa_gate import _canonical, hashlib, hmac
        other = receipt(result_sha256="2" * 64)
        with pytest.raises(QAEvidenceConflict, match="QA_RUN_ID_ALREADY_USED"):
            ingest_task_receipt(session, expected=canonical(), receipt=other,
                                signing_keys={"trusted-local-runner-v1": KEY})


def test_operator_recipe_pin_cannot_be_substituted_by_signed_claim(db):
    claim = receipt(recipe_sha256="0" * 64)
    with Session(db) as session:
        with pytest.raises(UntrustedQAReceipt, match="QA_ARTIFACT_IDENTITY_MISMATCH"):
            ingest_task_receipt(session, expected=canonical(), receipt=claim,
                                signing_keys={"trusted-local-runner-v1": KEY})


def test_missing_operator_pin_is_fail_closed(db):
    with Session(db) as session:
        session.delete(session.get(TaskQARecipeRow, (EXPECTED["task_id"], EXPECTED["execution_id"])))
        session.flush()
        with pytest.raises(UntrustedQAReceipt, match="QA_RECIPE_NOT_TRUSTED"):
            ingest_task_receipt(session, expected=canonical(), receipt=receipt(),
                                signing_keys={"trusted-local-runner-v1": KEY})


def test_invalid_signer_issuer_and_tamper_fails(db):
    with Session(db) as session:
        for bad, keys in [(receipt(), {}), (receipt(), {"another": KEY})]:
            with pytest.raises(UntrustedQAReceipt, match="QA_ATTESTATION_KEY_UNAVAILABLE"):
                ingest_task_receipt(session, expected=canonical(), receipt=bad, signing_keys=keys)
        bad = receipt()
        bad["tests_passed"] = 123
        with pytest.raises(UntrustedQAReceipt, match="QA_ATTESTATION_MISMATCH"):
            ingest_task_receipt(session, expected=canonical(), receipt=bad,
                                signing_keys={"trusted-local-runner-v1": KEY})


def test_authority_changed_blocks_even_correct_original_receipt(db):
    with Session(db) as session:
        with pytest.raises(UntrustedQAReceipt, match="QA_ARTIFACT_IDENTITY_MISMATCH"):
            ingest_task_receipt(session,
                                expected=replace(canonical(), owner_profile_version=6),
                                receipt=receipt(), signing_keys={"trusted-local-runner-v1": KEY})
