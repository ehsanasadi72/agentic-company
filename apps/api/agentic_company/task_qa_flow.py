"""Durable, fail-closed Task functional-QA lifecycle (internal service only).

This module owns orchestration state, NOT execution of repository code.
Its trusted adapters must read canonical Task, execution, Static QA and recipe
rows from the database. No HTTP routes, signing keys or model-accessible
operations are defined here. A passing receipt can never complete a Task.
"""
from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Literal, Mapping

from sqlalchemy import DateTime, ForeignKey, ForeignKeyConstraint, Integer, String, UniqueConstraint, and_, or_, select, text
from sqlalchemy.orm import Mapped, Session, mapped_column

from agentic_company.task_qa_gate import UntrustedQAReceipt, _valid_hash
from agentic_company.task_qa_registry import (
    QARegistryBase,
    TaskQAExpected,
    TaskQAReceiptRow,
    _pin_expected,
    ingest_task_receipt,
)

MAX_QA_GENERATIONS = 3
MAX_LEASE_ATTEMPTS = 2
LEASE_MIN_SECONDS = 60
LEASE_MAX_SECONDS = 1800


class QAWorkflowBlocked(ValueError):
    """The safe preconditions for advancing Task QA were not satisfied."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class TaskQAJobRow(QARegistryBase):
    """One immutable artifact generation gets one durable functional-QA job."""

    __tablename__ = "task_qa_jobs"
    __table_args__ = (
        UniqueConstraint("task_id", "execution_id", name="uq_task_qa_job_generation"),
        UniqueConstraint("receipt_run_id", "job_id", name="uq_task_qa_job_receipt_scope"),
        ForeignKeyConstraint(
            ["workspace_id", "mission_id", "task_id", "execution_id", "receipt_run_id"],
            ["task_qa_trusted_receipts.workspace_id", "task_qa_trusted_receipts.mission_id",
             "task_qa_trusted_receipts.task_id", "task_qa_trusted_receipts.execution_id",
             "task_qa_trusted_receipts.run_id"], name="fk_task_qa_job_receipt_scope"),
    )

    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False)
    task_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    execution_id: Mapped[str] = mapped_column(String(36), nullable=False)
    worktree_id: Mapped[str] = mapped_column(String(36), nullable=False)
    plan_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    static_qa_evidence_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_agent_id: Mapped[str] = mapped_column(String(36), nullable=False)
    owner_profile_version: Mapped[int] = mapped_column(Integer, nullable=False)
    test_revision_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    recipe_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    sandbox_image_id: Mapped[str] = mapped_column(String(71), nullable=False)
    state: Mapped[str] = mapped_column(String(48), nullable=False, default="queued")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    claimed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lease_token_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    lease_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    functional_tests: Mapped[str] = mapped_column(String(16), nullable=False, default="not_run")
    receipt_run_id: Mapped[str | None] = mapped_column(
        String(128), ForeignKey("task_qa_trusted_receipts.run_id"), nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False,
    )


class TaskQAReviewRow(QARegistryBase):
    """One append-only authenticated human QA review per job."""

    __tablename__ = "task_qa_reviews"
    __table_args__ = (ForeignKeyConstraint(
        ["receipt_run_id", "job_id"], ["task_qa_jobs.receipt_run_id", "task_qa_jobs.job_id"],
        name="fk_task_qa_review_job_receipt_scope"),)
    job_id: Mapped[str] = mapped_column(String(36), ForeignKey("task_qa_jobs.job_id"), primary_key=True)
    receipt_run_id: Mapped[str] = mapped_column(String(128), nullable=False)
    reviewer_subject: Mapped[str] = mapped_column(String(128), nullable=False)
    verdict: Mapped[str] = mapped_column(String(32), nullable=False)
    note: Mapped[str] = mapped_column(String(4000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False,
    )


@dataclass(frozen=True)
class TrustedQAInputs:
    """Must be built inside a privileged adapter from current DB state."""

    expected: TaskQAExpected
    execution_state: str
    static_qa_state: str
    task_state: str
    artifact_path: str | None = None


@dataclass(frozen=True)
class QALease:
    """Return token to the trusted QA control-plane only, never a model."""

    job_id: str
    lease_token: str
    runner_id: str
    attempt_number: int
    expires_at: datetime


def _utc(now: datetime | None = None) -> datetime:
    value = now or datetime.now(timezone.utc)
    if value.tzinfo is None:
        raise QAWorkflowBlocked("QA_UNTRUSTED_CLOCK")
    return value.astimezone(timezone.utc)


def _compare_time(value: datetime, now: datetime) -> bool:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)  # SQLite strips timezone metadata.
    return value <= now


def matches_task_qa_generation(row: TaskQAJobRow, expected: TaskQAExpected) -> bool:
    return all(getattr(row, name) == getattr(expected, name) for name in (
        "workspace_id", "mission_id", "task_id", "execution_id", "worktree_id",
        "plan_sha256", "source_sha256", "static_qa_evidence_sha256",
        "owner_agent_id", "owner_profile_version",
    ))


def _lock_task_generation(session: Session, task_id: str) -> None:
    """Serialize competing generations even before the first QA row exists.

    This is PostgreSQL-only. SQLite is for deterministic unit tests, not
    evidence of multi-runner concurrency safety.
    """
    if session.get_bind().dialect.name == "postgresql":
        # Stable signed 64-bit lock key scoped to Task ID.
        lock_key = int.from_bytes(hashlib.blake2b(
            ("agentic-company-qa:" + task_id).encode("utf-8"), digest_size=8,
        ).digest(), byteorder="big", signed=True)
        session.execute(text("SELECT pg_advisory_xact_lock(:lock_key)"), {"lock_key": lock_key})


def _assert_authoritative(inputs: TrustedQAInputs) -> TaskQAExpected:
    if (inputs.execution_state not in {"applied", "review_ready", "reviewed"}
            or inputs.static_qa_state not in {"passed", "integrity_verified"}
            or inputs.task_state not in {"active", "review_ready"}):
        raise QAWorkflowBlocked("QA_VERIFIED_EXECUTION_AND_STATIC_PASS_REQUIRED")
    return inputs.expected


def queue_task_qa(session: Session, *, authority: TrustedQAInputs) -> TaskQAJobRow:
    """Queue QA only for the exact approved edit + independent Static QA PASS.

    The trusted caller must read the current status from canonical DB entities
    under a transaction/mission lock. Never build `authority` from API JSON.
    Caller commits. DB uniqueness protects against duplicate generations.
    """
    expected = _assert_authoritative(authority)
    if any(not _valid_hash(getattr(expected, name)) for name in (
        "plan_sha256", "source_sha256", "static_qa_evidence_sha256",
    )) or type(expected.owner_profile_version) is not int or expected.owner_profile_version < 1:
        raise QAWorkflowBlocked("QA_CANONICAL_ARTIFACT_INVALID")
    _lock_task_generation(session, expected.task_id)
    pins = _pin_expected(session, expected)
    if any(not _valid_hash(pins[name]) for name in (
        "test_revision_sha256", "recipe_sha256", "snapshot_sha256",
    )) or not re.fullmatch(r"sha256:[0-9a-f]{64}", pins["sandbox_image_id"]):
        raise QAWorkflowBlocked("QA_OPERATOR_PIN_INVALID")
    existing = session.scalar(select(TaskQAJobRow).where(
        TaskQAJobRow.task_id == expected.task_id,
        TaskQAJobRow.execution_id == expected.execution_id,
    ))
    if existing:
        if (not matches_task_qa_generation(existing, expected) or any(
            getattr(existing, name) != pins[name] for name in (
                "test_revision_sha256", "recipe_sha256", "snapshot_sha256", "sandbox_image_id",
            )
        )):
            raise QAWorkflowBlocked("QA_EXISTING_GENERATION_CHANGED")
        return existing
    jobs = list(session.scalars(select(TaskQAJobRow).where(
        TaskQAJobRow.task_id == expected.task_id,
    ).with_for_update()))
    if len(jobs) >= MAX_QA_GENERATIONS:
        raise QAWorkflowBlocked("QA_GENERATION_LIMIT_REACHED")
    if any(job.state != "rework_required" for job in jobs):
        raise QAWorkflowBlocked("QA_PREVIOUS_GENERATION_NOT_REVIEWED")
    row = TaskQAJobRow(
        job_id=str(uuid.uuid4()),
        **{field: getattr(expected, field) for field in expected.__dataclass_fields__},
        **{name: pins[name] for name in (
            "test_revision_sha256", "recipe_sha256", "snapshot_sha256", "sandbox_image_id",
        )},
        state="queued", attempts=0, version=1,
    )
    session.add(row)
    session.flush()
    return row


def claim_task_qa(session: Session, *, runner_id: str, now: datetime | None = None,
                  lease_seconds: int = 900) -> QALease | None:
    """DB-locked queue claim; reclaims expired leases with bounded attempts.

    Must run against PostgreSQL in production (`FOR UPDATE SKIP LOCKED`).
    The QA runner is credential-less with respect to Git/LLM repositories.
    """
    if not isinstance(runner_id, str) or not (8 <= len(runner_id) <= 128):
        raise QAWorkflowBlocked("QA_RUNNER_ID_INVALID")
    if type(lease_seconds) is not int or not LEASE_MIN_SECONDS <= lease_seconds <= LEASE_MAX_SECONDS:
        raise QAWorkflowBlocked("QA_LEASE_DURATION_INVALID")
    current = _utc(now)
    while True:
        row = session.scalar(select(TaskQAJobRow).where(or_(
            TaskQAJobRow.state == "queued",
            and_(TaskQAJobRow.state == "leased", TaskQAJobRow.lease_expires_at <= current),
        )).order_by(TaskQAJobRow.created_at, TaskQAJobRow.job_id)
            .limit(1).with_for_update(skip_locked=True))
        if row is None:
            return None
        if row.attempts >= MAX_LEASE_ATTEMPTS:
            row.state = "blocked"
            row.lease_token_sha256 = None
            row.lease_expires_at = None
            row.claimed_by = None
            row.version += 1
            session.flush()
            continue
        token = secrets.token_urlsafe(48)
        deadline = current + timedelta(seconds=lease_seconds)
        row.attempts += 1
        row.version += 1
        row.state = "leased"
        row.claimed_by = runner_id
        row.lease_token_sha256 = hashlib.sha256(token.encode()).hexdigest()
        row.lease_expires_at = deadline
        session.flush()
        return QALease(row.job_id, token, runner_id, row.attempts, deadline)


def submit_task_qa_receipt(
    session: Session, *, job_id: str, runner_id: str, lease_token: str,
    authority: TrustedQAInputs, receipt: Mapping[str, Any],
    signing_keys: Mapping[str, bytes], now: datetime | None = None,
) -> TaskQAJobRow:
    """Verify unexpired lease, exact canonical artifact, trusted signature.

    A runner PASS is not a Task DONE, nor an approved release or merge.
    """
    current = _utc(now)
    row = session.scalar(select(TaskQAJobRow).where(
        TaskQAJobRow.job_id == job_id,
    ).with_for_update())
    if row is None:
        raise QAWorkflowBlocked("QA_JOB_NOT_FOUND")
    if (row.state != "leased" or row.claimed_by != runner_id or
            not isinstance(lease_token, str) or not row.lease_token_sha256 or
            not hmac.compare_digest(row.lease_token_sha256, hashlib.sha256(lease_token.encode()).hexdigest()) or
            row.lease_expires_at is None or _compare_time(row.lease_expires_at, current)):
        raise QAWorkflowBlocked("QA_RUNNER_LEASE_INVALID")
    expected = _assert_authoritative(authority)
    if not matches_task_qa_generation(row, expected):
        raise QAWorkflowBlocked("QA_ARTIFACT_STALE")
    pinned = _pin_expected(session, expected)
    if any(getattr(row, name) != pinned[name] for name in (
        "test_revision_sha256", "recipe_sha256", "snapshot_sha256", "sandbox_image_id",
    )):
        raise QAWorkflowBlocked("QA_RECIPE_PIN_CHANGED")
    verified = ingest_task_receipt(
        session, expected=expected, receipt=receipt, signing_keys=signing_keys,
    )
    row.receipt_run_id = verified.run_id
    row.functional_tests = verified.functional_tests
    row.state = verified.result_state
    row.version += 1
    row.lease_token_sha256 = None
    row.lease_expires_at = None
    row.claimed_by = None
    session.flush()
    return row


def review_task_qa(
    session: Session, *, job_id: str, expected_version: int,
    authenticated_reviewer_subject: str, owner_agent_id: str,
    verdict: Literal["accepted", "changes_required"], note: str,
) -> TaskQAReviewRow:
    """Authenticated-human-only adapter: review immutable verified receipt.

    The reviewer identity MUST originate from validated OIDC/session claims.
    This function does NOT update Task state, release or repository artifacts.
    """
    if (not isinstance(authenticated_reviewer_subject, str) or
            not 5 <= len(authenticated_reviewer_subject) <= 128 or
            not authenticated_reviewer_subject.startswith("human:")):
        raise QAWorkflowBlocked("QA_AUTHENTICATED_HUMAN_REQUIRED")
    if not isinstance(owner_agent_id, str) or not owner_agent_id:
        raise QAWorkflowBlocked("QA_CANONICAL_OWNER_REQUIRED")
    if authenticated_reviewer_subject == owner_agent_id:
        raise QAWorkflowBlocked("QA_SELF_REVIEW_FORBIDDEN")
    if verdict not in ("accepted", "changes_required"):
        raise QAWorkflowBlocked("QA_REVIEW_VERDICT_INVALID")
    if not isinstance(note, str) or not 4 <= len(note.strip()) <= 4000:
        raise QAWorkflowBlocked("QA_REVIEW_NOTE_REQUIRED")
    row = session.scalar(select(TaskQAJobRow).where(TaskQAJobRow.job_id == job_id).with_for_update())
    if row is None or row.receipt_run_id is None:
        raise QAWorkflowBlocked("QA_VERIFIED_RECEIPT_REQUIRED")
    existing = session.get(TaskQAReviewRow, job_id)
    if existing:
        if (existing.reviewer_subject != authenticated_reviewer_subject or
                existing.verdict != verdict or existing.note != note or
                existing.receipt_run_id != row.receipt_run_id):
            raise QAWorkflowBlocked("QA_REVIEW_ALREADY_RECORDED")
        return existing
    if type(expected_version) is not int or row.version != expected_version:
        raise QAWorkflowBlocked("QA_STALE_REVIEW_VERSION")
    if row.owner_agent_id != owner_agent_id:
        raise QAWorkflowBlocked("QA_OWNER_CHANGED")
    if row.state not in ("functional_qa_ready_for_independent_review", "functional_qa_failed"):
        raise QAWorkflowBlocked("QA_UNREVIEWABLE_STATE")
    if row.state == "functional_qa_failed" and verdict == "accepted":
        raise QAWorkflowBlocked("QA_FAILED_TESTS_CANNOT_BE_ACCEPTED")
    receipt = session.get(TaskQAReceiptRow, row.receipt_run_id)
    if receipt is None or receipt.task_id != row.task_id or receipt.execution_id != row.execution_id:
        raise QAWorkflowBlocked("QA_EVIDENCE_NO_LONGER_PRESENT")
    review = TaskQAReviewRow(
        job_id=row.job_id, receipt_run_id=row.receipt_run_id,
        reviewer_subject=authenticated_reviewer_subject, verdict=verdict, note=note,
    )
    session.add(review)
    row.state = "review_accepted" if verdict == "accepted" else "rework_required"
    row.version += 1
    session.flush()
    return review


def job_summary(row: TaskQAJobRow) -> dict[str, Any]:
    """Read-only projection deliberately has no release or completion authority."""
    return {
        "job_id": row.job_id,
        "task_id": row.task_id,
        "execution_id": row.execution_id,
        "state": row.state,
        "attempts": row.attempts,
        "version": row.version,
        "evidence_run_id": row.receipt_run_id,
        "functional_tests": row.functional_tests,
        "task_done": False,
        "release_ready": False,
    }
