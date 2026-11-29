"""Append-only Task functional-QA receipt registry for a trusted local verifier.

The test runner signs; the API verifies. The API MUST get authority from its
canonical database, never from a request body. No receipt marks a Task DONE.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Mapping

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column
from agentic_company.db import Base

from agentic_company.task_qa_gate import (
    UntrustedQAReceipt, _canonical, verify_task_qa_receipt,
)


QARegistryBase = Base  # Share canonical Agentic Company metadata and migrations.


class TaskQARecipeRow(QARegistryBase):
    """Operator-trusted immutable revision pins, provisioned out-of-band.

    There is intentionally NO public create/update API for this row.
    Revisions are anchored to one Task+Execution generation; do not rewrite.
    """
    __tablename__ = "task_qa_recipe_pins"
    __table_args__ = (CheckConstraint(
        "(artifact_archive IS NULL) = (artifact_size_bytes IS NULL) AND "
        "(artifact_size_bytes IS NULL OR artifact_size_bytes BETWEEN 1 AND 2097152)",
        name="ck_task_qa_artifact_archive",
    ),)
    task_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    execution_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    test_revision_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    recipe_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    snapshot_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    sandbox_image_id: Mapped[str] = mapped_column(String(71), nullable=False)
    manifest_json: Mapped[str] = mapped_column(Text, nullable=False, default="")
    artifact_size_bytes: Mapped[int | None] = mapped_column(Integer)
    artifact_archive: Mapped[bytes | None] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


class TaskQAReceiptRow(QARegistryBase):
    """Immutable receipt and verified result; global run_id prevents replay."""
    __tablename__ = "task_qa_trusted_receipts"
    __table_args__ = (
        UniqueConstraint("receipt_sha256", name="uq_task_qa_receipt_digest"),
        UniqueConstraint("workspace_id", "mission_id", "task_id", "execution_id", "run_id",
                         name="uq_task_qa_receipt_scope"),
    )
    run_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    task_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    execution_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    signer_key_id: Mapped[str] = mapped_column(String(128), nullable=False)
    receipt_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    receipt_json: Mapped[str] = mapped_column(Text, nullable=False)
    result_state: Mapped[str] = mapped_column(String(64), nullable=False)
    functional_tests: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False
    )


@dataclass(frozen=True)
class TaskQAExpected:
    """Must be constructed by a trusted adapter from DB rows, not the client."""
    workspace_id: str
    mission_id: str
    task_id: str
    execution_id: str
    worktree_id: str
    plan_sha256: str
    source_sha256: str
    static_qa_evidence_sha256: str
    owner_agent_id: str
    owner_profile_version: int

    def pins(self) -> dict[str, Any]:
        return vars(self).copy()


class QAEvidenceConflict(ValueError):
    pass


def recipe_manifest(pin: TaskQARecipeRow) -> dict[str, Any]:
    if not pin.manifest_json or hashlib.sha256(pin.manifest_json.encode()).hexdigest() != pin.recipe_sha256:
        raise UntrustedQAReceipt("QA_OPERATOR_MANIFEST_CHANGED")
    return json.loads(pin.manifest_json)


def _pin_expected(session: Session, expected: TaskQAExpected) -> dict[str, Any]:
    pins = session.get(TaskQARecipeRow, (expected.task_id, expected.execution_id))
    if not pins or pins.execution_id != expected.execution_id:
        raise UntrustedQAReceipt("QA_RECIPE_NOT_TRUSTED")
    return {
        **expected.pins(),
        "test_revision_sha256": pins.test_revision_sha256,
        "recipe_sha256": pins.recipe_sha256,
        "snapshot_sha256": pins.snapshot_sha256,
        "sandbox_image_id": pins.sandbox_image_id,
    }


def ingest_task_receipt(session: Session, *, expected: TaskQAExpected,
                        receipt: Mapping[str, Any], signing_keys: Mapping[str, bytes]) -> TaskQAReceiptRow:
    """Verify signer, source and recipe pins, then append exactly once.

    Caller controls transaction. Any IntegrityError means a racing writer; it
    must roll back and reload, not silently overwrite another run's evidence.
    """
    trusted_expected = _pin_expected(session, expected)
    result = verify_task_qa_receipt(trusted_expected, receipt, signing_keys)
    body = _canonical(receipt)
    digest = hashlib.sha256(body).hexdigest()
    run_id = receipt["run_id"]
    prior = session.get(TaskQAReceiptRow, run_id)
    if prior:
        if (prior.receipt_sha256 != digest or prior.receipt_json != body.decode("utf-8") or
                prior.workspace_id != expected.workspace_id or prior.mission_id != expected.mission_id or
                prior.task_id != expected.task_id or prior.execution_id != expected.execution_id or
                prior.signer_key_id != receipt["attestation"]["key_id"] or
                prior.result_state != result.state or prior.functional_tests != result.functional_tests):
            raise QAEvidenceConflict("QA_RUN_ID_ALREADY_USED")
        return prior
    record = TaskQAReceiptRow(
        run_id=run_id, workspace_id=expected.workspace_id,
        mission_id=expected.mission_id, task_id=expected.task_id,
        execution_id=expected.execution_id,
        signer_key_id=receipt["attestation"]["key_id"],
        receipt_sha256=digest, receipt_json=body.decode("utf-8"),
        result_state=result.state, functional_tests=result.functional_tests,
    )
    session.add(record)
    session.flush()
    return record


def receipt_summary(row: TaskQAReceiptRow) -> dict[str, Any]:
    return {
        "run_id": row.run_id, "receipt_sha256": row.receipt_sha256,
        "task_id": row.task_id, "execution_id": row.execution_id,
        "state": row.result_state, "functional_tests": row.functional_tests,
        "release_ready": False, "task_done": False,
    }
