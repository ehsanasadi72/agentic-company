"""Functional QA controller requires real signed receipt and separate review."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from agentic_company.task_qa_gate import UntrustedQAReceipt
from agentic_company.task_qa_flow import (
    MAX_QA_GENERATIONS, QAWorkflowBlocked, TaskQAJobRow, TaskQAReviewRow,
    TrustedQAInputs, claim_task_qa, job_summary, queue_task_qa,
    review_task_qa, submit_task_qa_receipt,
)
from agentic_company.task_qa_registry import QARegistryBase, TaskQAExpected, TaskQARecipeRow, TaskQAReceiptRow
from test_task_qa_gate import EXPECTED, KEY, receipt

NOW = datetime(2026, 10, 27, 12, 0, 0, tzinfo=timezone.utc)
SIGNING_KEYS = {"trusted-local-runner-v1": KEY}


def canonical():
    return TaskQAExpected(**{k: EXPECTED[k] for k in TaskQAExpected.__dataclass_fields__})


def authority(**kwargs):
    return TrustedQAInputs(
        expected=kwargs.get("expected", canonical()),
        execution_state=kwargs.get("execution_state", "applied"),
        static_qa_state=kwargs.get("static_qa_state", "passed"),
        task_state=kwargs.get("task_state", "active"),
    )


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


def expect_block(code, func, *args, **kwargs):
    with pytest.raises(QAWorkflowBlocked, match=code):
        func(*args, **kwargs)


def queue_and_claim(session):
    job = queue_task_qa(session, authority=authority())
    lease = claim_task_qa(session, runner_id="trusted-runner-1", now=NOW)
    assert lease is not None and lease.job_id == job.job_id
    return job, lease


def sign_and_submit(session, job, lease, **updates):
    return submit_task_qa_receipt(
        session, job_id=job.job_id, runner_id=lease.runner_id,
        lease_token=lease.lease_token, authority=authority(),
        receipt=receipt(**updates), signing_keys=SIGNING_KEYS,
        now=NOW + timedelta(seconds=10),
    )


def test_queue_idempotent_exact_artifact(db):
    with Session(db) as s:
        a = queue_task_qa(s, authority=authority())
        b = queue_task_qa(s, authority=authority())
        assert a.job_id == b.job_id and a.attempts == 0
        assert job_summary(a)["task_done"] is False
        assert job_summary(a)["release_ready"] is False
        assert s.scalar(select(TaskQAJobRow).where(TaskQAJobRow.task_id == a.task_id)) is a


@pytest.mark.parametrize("key,value", [
    ("execution_state", "queued"), ("execution_state", "failed"),
    ("static_qa_state", "not_run"), ("static_qa_state", "failed"),
    ("task_state", "pending"), ("task_state", "reviewed"),
])
def test_qa_requires_applied_execution_and_true_static_qa(db, key, value):
    with Session(db) as s:
        expect_block("QA_VERIFIED_EXECUTION_AND_STATIC_PASS_REQUIRED",
                     queue_task_qa, s, authority=authority(**{key: value}))
        assert s.scalar(select(TaskQAJobRow)) is None


def test_trusted_operator_test_recipe_pin_required(db):
    with Session(db) as s:
        s.delete(s.get(TaskQARecipeRow, (EXPECTED["task_id"], EXPECTED["execution_id"])))
        s.flush()
        with pytest.raises(UntrustedQAReceipt, match="QA_RECIPE_NOT_TRUSTED"):
            queue_task_qa(s, authority=authority())


def test_queue_wrong_authority_generation_does_not_reuse_job(db):
    with Session(db) as s:
        job = queue_task_qa(s, authority=authority())
        swapped = authority(expected=replace(canonical(), owner_profile_version=19))
        expect_block("QA_EXISTING_GENERATION_CHANGED", queue_task_qa, s, authority=swapped)
        assert job.state == "queued"


def test_claim_lease_no_key_leaked_in_summary(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        assert lease.lease_token not in str(job_summary(job))
        assert job.lease_token_sha256 != lease.lease_token
        assert job.attempts == 1 and job.state == "leased"
        assert claim_task_qa(s, runner_id="trusted-runner-2", now=NOW) is None
        assert lease.expires_at == NOW + timedelta(seconds=900)


@pytest.mark.parametrize("bad", ["a", "a" * 129, "", None])
def test_reject_invalid_runner_id(db, bad):
    with Session(db) as s:
        expect_block("QA_RUNNER_ID_INVALID", claim_task_qa, s, runner_id=bad)


@pytest.mark.parametrize("seconds", [0, 1, 59, 1801, False])
def test_reject_invalid_lease_period(db, seconds):
    with Session(db) as s:
        expect_block("QA_LEASE_DURATION_INVALID", claim_task_qa, s,
                     runner_id="trusted-runner-1", lease_seconds=seconds)


def test_signed_pass_is_evidence_ready_not_task_done(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        done = sign_and_submit(s, job, lease)
        assert done.receipt_run_id == "sandbox-job-12345"
        assert done.state == "functional_qa_ready_for_independent_review"
        assert job_summary(done)["functional_tests"] == "passed"
        assert job_summary(done)["task_done"] is False
        assert job_summary(done)["release_ready"] is False
        assert s.get(TaskQAReceiptRow, done.receipt_run_id) is not None
        assert done.lease_token_sha256 is None and done.claimed_by is None


def test_signed_failure_is_persisted_and_not_review_accepted(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        done = sign_and_submit(s, job, lease, status="failed", exit_code=1,
                               tests_collected=2, tests_passed=1, tests_failed=1)
        assert job_summary(done)["functional_tests"] == "failed"
        expect_block("QA_FAILED_TESTS_CANNOT_BE_ACCEPTED", review_task_qa, s,
                     job_id=job.job_id, expected_version=job.version,
                     authenticated_reviewer_subject="human:reviewer-1",
                     owner_agent_id=job.owner_agent_id,
                     verdict="accepted", note="Wrong acceptance")
        reviewed = review_task_qa(s, job_id=job.job_id, expected_version=job.version,
                                  authenticated_reviewer_subject="human:reviewer-1",
                                  owner_agent_id=job.owner_agent_id,
                                  verdict="changes_required", note="Fix failing test")
        assert reviewed.verdict == "changes_required"
        assert job.state == "rework_required"


def test_tampered_signer_blocked_and_no_receipt_mutated(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        signed = receipt()
        signed["tests_passed"] = 888
        with pytest.raises(UntrustedQAReceipt, match="QA_ATTESTATION_MISMATCH"):
            submit_task_qa_receipt(s, job_id=job.job_id, runner_id=lease.runner_id,
                                   lease_token=lease.lease_token, authority=authority(),
                                   receipt=signed, signing_keys=SIGNING_KEYS,
                                   now=NOW + timedelta(seconds=10))
        assert s.scalar(select(TaskQAReceiptRow)) is None
        assert job.state == "leased"


def test_foreign_or_expired_lease_refused(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        for kwargs in ({"lease_token": "wrong-token"},
                       {"runner_id": "trusted-runner-2"}):
            arguments = dict(job_id=job.job_id, runner_id=lease.runner_id,
                             lease_token=lease.lease_token, authority=authority(),
                             receipt=receipt(), signing_keys=SIGNING_KEYS,
                             now=NOW + timedelta(seconds=10))
            arguments.update(kwargs)
            expect_block("QA_RUNNER_LEASE_INVALID", submit_task_qa_receipt, s, **arguments)
        expect_block("QA_RUNNER_LEASE_INVALID", submit_task_qa_receipt, s,
                     job_id=job.job_id, runner_id=lease.runner_id,
                     lease_token=lease.lease_token, authority=authority(),
                     receipt=receipt(), signing_keys=SIGNING_KEYS,
                     now=NOW + timedelta(seconds=1000))


def test_changed_source_after_claim_blocks_old_receipt(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        changed = authority(expected=replace(canonical(), source_sha256="9" * 64))
        expect_block("QA_ARTIFACT_STALE", submit_task_qa_receipt, s,
                     job_id=job.job_id, runner_id=lease.runner_id,
                     lease_token=lease.lease_token, authority=changed,
                     receipt=receipt(), signing_keys=SIGNING_KEYS,
                     now=NOW + timedelta(seconds=12))
        assert job.state == "leased" and job.receipt_run_id is None


def test_expired_lease_reclaim_and_block_after_attempt_limit(db):
    with Session(db) as s:
        job, first = queue_and_claim(s)
        second = claim_task_qa(s, runner_id="trusted-runner-2",
                               now=NOW + timedelta(seconds=901))
        assert second is not None and second.job_id == job.job_id
        assert second.lease_token != first.lease_token and second.attempt_number == 2
        expect_block("QA_RUNNER_LEASE_INVALID", submit_task_qa_receipt, s,
                     job_id=job.job_id, runner_id=first.runner_id,
                     lease_token=first.lease_token, authority=authority(),
                     receipt=receipt(), signing_keys=SIGNING_KEYS,
                     now=NOW + timedelta(seconds=902))
        third = claim_task_qa(s, runner_id="trusted-runner-3",
                              now=NOW + timedelta(seconds=1803))
        assert third is None
        assert job.state == "blocked" and job.attempts == 2


def test_independent_review_keeps_task_unfinished(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        sign_and_submit(s, job, lease)
        r = review_task_qa(s, job_id=job.job_id, expected_version=job.version,
                           authenticated_reviewer_subject="human:qa-reviewer",
                           owner_agent_id=job.owner_agent_id,
                           verdict="accepted", note="Checks reviewed and accepted")
        assert r.receipt_run_id == job.receipt_run_id
        assert job.state == "review_accepted"
        assert job_summary(job)["task_done"] is False
        assert job_summary(job)["release_ready"] is False
        again = review_task_qa(s, job_id=job.job_id, expected_version=1,
                               authenticated_reviewer_subject="human:qa-reviewer",
                               owner_agent_id=job.owner_agent_id,
                               verdict="accepted", note="Checks reviewed and accepted")
        assert again is r
        assert len(s.scalars(select(TaskQAReviewRow)).all()) == 1


def test_review_requires_human_identity_note_version_and_no_replay_change(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        sign_and_submit(s, job, lease)
        args = dict(job_id=job.job_id, expected_version=job.version,
                    authenticated_reviewer_subject="human:qa-reviewer",
                    owner_agent_id=job.owner_agent_id, verdict="accepted",
                    note="Reviewed matching evidence")
        expect_block("QA_AUTHENTICATED_HUMAN_REQUIRED", review_task_qa, s,
                     **dict(args, authenticated_reviewer_subject="agent-reviewer"))
        expect_block("QA_REVIEW_NOTE_REQUIRED", review_task_qa, s,
                     **dict(args, note="no"))
        expect_block("QA_STALE_REVIEW_VERSION", review_task_qa, s,
                     **dict(args, expected_version=1))
        expect_block("QA_OWNER_CHANGED", review_task_qa, s,
                     **dict(args, owner_agent_id="someone-new"))
        review_task_qa(s, **args)
        expect_block("QA_REVIEW_ALREADY_RECORDED", review_task_qa, s,
                     **dict(args, note="Changed verdict after signing"))


def test_no_review_without_real_qa_receipt(db):
    with Session(db) as s:
        job = queue_task_qa(s, authority=authority())
        expect_block("QA_VERIFIED_RECEIPT_REQUIRED", review_task_qa, s,
                     job_id=job.job_id, expected_version=job.version,
                     authenticated_reviewer_subject="human:qa-reviewer",
                     owner_agent_id=job.owner_agent_id,
                     verdict="accepted", note="cannot pass without evidence")


def test_new_code_generation_requires_human_rework_and_is_bounded(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        sign_and_submit(s, job, lease)
        review_task_qa(s, job_id=job.job_id, expected_version=job.version,
                       authenticated_reviewer_subject="human:reviewer-1",
                       owner_agent_id=job.owner_agent_id,
                       verdict="changes_required", note="Needs actual fix")
        original = canonical()
        for index in range(2, MAX_QA_GENERATIONS + 1):
            new_exec = f"execution-{index}"
            with_pending = replace(original, execution_id=new_exec, source_sha256=str(index) * 64)
            s.add(TaskQARecipeRow(task_id=original.task_id, execution_id=new_exec,
                                  test_revision_sha256=EXPECTED["test_revision_sha256"],
                                  recipe_sha256=EXPECTED["recipe_sha256"],
                                  snapshot_sha256=EXPECTED["snapshot_sha256"],
                                  sandbox_image_id=EXPECTED["sandbox_image_id"]))
            s.flush()
            next_job = queue_task_qa(s, authority=authority(expected=with_pending))
            assert next_job.execution_id == new_exec
            if index < MAX_QA_GENERATIONS:
                claim = claim_task_qa(s, runner_id=f"trusted-runner-{index}",
                                      now=NOW + timedelta(seconds=index * 20))
                assert claim is not None and claim.job_id == next_job.job_id
                attested = receipt(
                    run_id=f"sandbox-job-generation-{index}",
                    execution_id=new_exec, source_sha256=str(index) * 64,
                    status="failed", exit_code=1, tests_collected=2,
                    tests_passed=1, tests_failed=1,
                )
                submit_task_qa_receipt(
                    s, job_id=next_job.job_id, runner_id=claim.runner_id,
                    lease_token=claim.lease_token, authority=authority(expected=with_pending),
                    receipt=attested, signing_keys=SIGNING_KEYS,
                    now=NOW + timedelta(seconds=index * 20 + 5),
                )
                review_task_qa(s, job_id=next_job.job_id, expected_version=next_job.version,
                               authenticated_reviewer_subject="human:reviewer-1",
                               owner_agent_id=next_job.owner_agent_id,
                               verdict="changes_required", note="Another validated rework needed")
        last = replace(original, execution_id="execution-4", source_sha256="4" * 64)
        s.add(TaskQARecipeRow(task_id=original.task_id, execution_id=last.execution_id,
                              test_revision_sha256=EXPECTED["test_revision_sha256"],
                              recipe_sha256=EXPECTED["recipe_sha256"],
                              snapshot_sha256=EXPECTED["snapshot_sha256"],
                              sandbox_image_id=EXPECTED["sandbox_image_id"]))
        s.flush()
        expect_block("QA_GENERATION_LIMIT_REACHED", queue_task_qa, s,
                     authority=authority(expected=last))
        assert len(s.scalars(select(TaskQAJobRow)).all()) == MAX_QA_GENERATIONS


def test_second_generation_requires_first_rework_review(db):
    with Session(db) as s:
        queue_task_qa(s, authority=authority())
        new = replace(canonical(), execution_id="execution-2", source_sha256="2" * 64)
        s.add(TaskQARecipeRow(task_id=new.task_id, execution_id=new.execution_id,
                              test_revision_sha256=EXPECTED["test_revision_sha256"],
                              recipe_sha256=EXPECTED["recipe_sha256"],
                              snapshot_sha256=EXPECTED["snapshot_sha256"],
                              sandbox_image_id=EXPECTED["sandbox_image_id"]))
        s.flush()
        expect_block("QA_PREVIOUS_GENERATION_NOT_REVIEWED", queue_task_qa,
                     s, authority=authority(expected=new))


def test_rework_review_keeps_actual_passing_test_result(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        sign_and_submit(s, job, lease)
        review_task_qa(s, job_id=job.job_id, expected_version=job.version,
                       authenticated_reviewer_subject="human:reviewer-1",
                       owner_agent_id=job.owner_agent_id,
                       verdict="changes_required", note="Results pass, acceptance criteria mismatch")
        assert job.state == "rework_required"
        assert job_summary(job)["functional_tests"] == "passed"
        assert job_summary(job)["release_ready"] is False


def test_claim_distinct_queued_jobs_without_leasing_the_whole_queue(db):
    with Session(db) as s:
        first = queue_task_qa(s, authority=authority())
        second_identity = replace(canonical(), task_id="task-another", execution_id="execution-another")
        s.add(TaskQARecipeRow(
            task_id=second_identity.task_id, execution_id=second_identity.execution_id,
            test_revision_sha256=EXPECTED["test_revision_sha256"],
            recipe_sha256=EXPECTED["recipe_sha256"],
            snapshot_sha256=EXPECTED["snapshot_sha256"],
            sandbox_image_id=EXPECTED["sandbox_image_id"],
        ))
        s.flush()
        second = queue_task_qa(s, authority=authority(expected=second_identity))
        lease_a = claim_task_qa(s, runner_id="trusted-runner-1", now=NOW)
        lease_b = claim_task_qa(s, runner_id="trusted-runner-2", now=NOW)
        assert lease_a is not None and lease_b is not None
        assert {lease_a.job_id, lease_b.job_id} == {first.job_id, second.job_id}
        assert claim_task_qa(s, runner_id="trusted-runner-3", now=NOW) is None


def test_lease_submission_rejects_static_qa_revocation(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        expect_block("QA_VERIFIED_EXECUTION_AND_STATIC_PASS_REQUIRED", submit_task_qa_receipt,
                     s, job_id=job.job_id, runner_id=lease.runner_id,
                     lease_token=lease.lease_token,
                     authority=authority(static_qa_state="failed"),
                     receipt=receipt(), signing_keys=SIGNING_KEYS,
                     now=NOW + timedelta(seconds=5))
        assert s.scalar(select(TaskQAReceiptRow)) is None


def test_lease_submission_rejects_revoked_operator_recipe(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        pin = s.get(TaskQARecipeRow, (job.task_id, job.execution_id))
        pin.test_revision_sha256 = "0" * 64
        expect_block("QA_RECIPE_PIN_CHANGED", submit_task_qa_receipt,
                     s, job_id=job.job_id, runner_id=lease.runner_id,
                     lease_token=lease.lease_token, authority=authority(),
                     receipt=receipt(), signing_keys=SIGNING_KEYS,
                     now=NOW + timedelta(seconds=5))
        assert s.scalar(select(TaskQAReceiptRow)) is None


def test_returned_lease_cannot_replay_after_verified_submission(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        sign_and_submit(s, job, lease)
        expect_block("QA_RUNNER_LEASE_INVALID", submit_task_qa_receipt,
                     s, job_id=job.job_id, runner_id=lease.runner_id,
                     lease_token=lease.lease_token, authority=authority(),
                     receipt=receipt(), signing_keys=SIGNING_KEYS,
                     now=NOW + timedelta(seconds=20))
        assert len(s.scalars(select(TaskQAReceiptRow)).all()) == 1


def test_tampered_counters_cannot_be_verified_with_valid_signer(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        with pytest.raises(UntrustedQAReceipt, match="QA_FALSE_TEST_PASS"):
            sign_and_submit(s, job, lease, tests_collected=0, tests_passed=0)
        assert job.receipt_run_id is None
        assert s.scalar(select(TaskQAReceiptRow)) is None


def test_infrastructure_failure_is_not_a_fake_functional_test_failure(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        done = sign_and_submit(s, job, lease, status="failed", exit_code=127,
                               tests_collected=0, tests_passed=0, tests_failed=0)
        assert done.state == "functional_qa_blocked"
        assert job_summary(done)["functional_tests"] == "not_run"
        assert job_summary(done)["task_done"] is False
        expect_block("QA_UNREVIEWABLE_STATE", review_task_qa, s,
                     job_id=job.job_id, expected_version=job.version,
                     authenticated_reviewer_subject="human:qa-reviewer",
                     owner_agent_id=job.owner_agent_id,
                     verdict="accepted", note="No functional test ever ran")


def test_broken_harness_with_zero_assertion_failures_is_not_task_failed(db):
    with Session(db) as s:
        job, lease = queue_and_claim(s)
        done = sign_and_submit(s, job, lease, status="failed", exit_code=2,
                               tests_collected=2, tests_passed=2, tests_failed=0)
        assert done.state == "functional_qa_blocked"
        assert job_summary(done)["functional_tests"] == "not_run"


def test_invalid_canonical_source_hash_rejected_before_queue(db):
    with Session(db) as s:
        bad = authority(expected=replace(canonical(), source_sha256="unverified"))
        expect_block("QA_CANONICAL_ARTIFACT_INVALID", queue_task_qa, s, authority=bad)
        assert s.scalar(select(TaskQAJobRow)) is None


def test_invalid_operator_pins_rejected_before_lease(db):
    with Session(db) as s:
        pin = s.get(TaskQARecipeRow, (EXPECTED["task_id"], EXPECTED["execution_id"]))
        pin.recipe_sha256 = "not-a-digest"
        expect_block("QA_OPERATOR_PIN_INVALID", queue_task_qa, s, authority=authority())
        assert s.scalar(select(TaskQAJobRow)) is None
