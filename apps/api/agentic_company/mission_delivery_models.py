"""Shared mission contract, criterion evidence and document table metadata."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (CheckConstraint, DateTime, ForeignKeyConstraint, Index,
                        Integer, String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class MissionContractRevisionRow(Base):
    __tablename__ = "mission_contract_revisions"
    __table_args__ = (
        Index("ix_mission_contract_history", "workspace_id", "mission_id", "revision"),
        UniqueConstraint("workspace_id", "mission_id", "revision",
                         name="uq_mission_contract_revision"),
        UniqueConstraint("workspace_id", "request_key", name="uq_mission_contract_request"),
        ForeignKeyConstraint(["workspace_id", "mission_id"],
                             ["missions.workspace_id", "missions.id"],
                             name="fk_mission_contract_mission"),
        CheckConstraint("revision >= 1", name="ck_mission_contract_revision_positive"),
        CheckConstraint("state IN ('draft','approved','superseded')",
                        name="ck_mission_contract_state"),
        CheckConstraint("(approved_by IS NULL AND approved_at IS NULL) OR "
                        "(approved_by IS NOT NULL AND approved_at IS NOT NULL)",
                        name="ck_mission_contract_approval_pair"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    original_request: Mapped[str] = mapped_column(Text, nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    parent_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    source_plan_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    contract_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    contract_json: Mapped[str] = mapped_column(Text, nullable=False)
    coverage_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    change_summary: Mapped[str] = mapped_column(String(1200), nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    approved_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))


class MissionCriterionEvidenceRow(Base):
    __tablename__ = "mission_criterion_evidence"
    __table_args__ = (
        Index("ix_criterion_evidence_lookup", "workspace_id", "mission_id", "contract_revision", "criterion_id", "created_at"),
        UniqueConstraint("workspace_id", "request_key", name="uq_criterion_evidence_request"),
        ForeignKeyConstraint(["workspace_id", "mission_id", "contract_revision"],
                             ["mission_contract_revisions.workspace_id",
                              "mission_contract_revisions.mission_id",
                              "mission_contract_revisions.revision"],
                             name="fk_criterion_evidence_contract"),
        ForeignKeyConstraint(["workspace_id", "mission_id", "task_id"],
                             ["mission_tasks.workspace_id", "mission_tasks.mission_id",
                              "mission_tasks.id"], name="fk_criterion_evidence_task"),
        CheckConstraint("evidence_type IN ('task_report','artifact','static_qa','functional_qa','model_run','document_review')",
                        name="ck_criterion_evidence_type"),
        CheckConstraint("verdict IN ('reported','available','pass','fail','skipped','not_run','partial','unknown')",
                        name="ck_criterion_evidence_verdict"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False)
    contract_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    criterion_id: Mapped[str] = mapped_column(String(64), nullable=False)
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    evidence_type: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_ref_id: Mapped[str] = mapped_column(String(36), nullable=False)
    evidence_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    verdict: Mapped[str] = mapped_column(String(16), nullable=False)
    check_identity: Mapped[str | None] = mapped_column(String(160), nullable=True)
    source_revision: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))


class MissionDocumentOutputRow(Base):
    __tablename__ = "mission_document_outputs"
    __table_args__ = (
        Index("ix_document_output_history", "workspace_id", "mission_id", "task_id", "revision"),
        UniqueConstraint("workspace_id", "id", name="uq_document_output_scope_id"),
        UniqueConstraint("workspace_id", "request_key", name="uq_document_output_request"),
        ForeignKeyConstraint(["workspace_id", "mission_id"],
                             ["missions.workspace_id", "missions.id"],
                             name="fk_document_output_mission"),
        ForeignKeyConstraint(["workspace_id", "mission_id", "task_id"],
                             ["mission_tasks.workspace_id", "mission_tasks.mission_id",
                              "mission_tasks.id"], name="fk_document_output_task"),
        ForeignKeyConstraint(["workspace_id", "conversation_id"],
                             ["conversations.workspace_id", "conversations.id"],
                             name="fk_document_output_conversation"),
        ForeignKeyConstraint(["workspace_id", "turn_id"],
                             ["conversation_turns.workspace_id", "conversation_turns.id"],
                             name="fk_document_output_turn"),
        ForeignKeyConstraint(["workspace_id", "run_id"],
                             ["model_runs.workspace_id", "model_runs.id"],
                             name="fk_document_output_run"),
        ForeignKeyConstraint(["workspace_id", "artifact_id"],
                             ["managed_artifacts.workspace_id", "managed_artifacts.id"],
                             name="fk_document_output_artifact"),
        CheckConstraint("revision >= 1 AND review_version >= 0 AND size_bytes > 0",
                        name="ck_document_output_counters"),
        CheckConstraint("media_type IN ('text/markdown','text/plain')",
                        name="ck_document_output_media_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False)
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    task_plan_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    conversation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    turn_id: Mapped[str] = mapped_column(String(36), nullable=False)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    artifact_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    filename: Mapped[str] = mapped_column(String(120), nullable=False)
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    source_refs_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    review_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))


class MissionDocumentReviewRow(Base):
    __tablename__ = "mission_document_reviews"
    __table_args__ = (
        Index("ix_document_review_history", "workspace_id", "output_id", "review_version"),
        UniqueConstraint("workspace_id", "output_id", "review_version",
                         name="uq_document_review_version"),
        UniqueConstraint("workspace_id", "request_key", name="uq_document_review_request"),
        ForeignKeyConstraint(["workspace_id", "output_id"],
                             ["mission_document_outputs.workspace_id",
                              "mission_document_outputs.id"],
                             name="fk_document_review_output"),
        CheckConstraint("review_version >= 1 AND expected_revision >= 1",
                        name="ck_document_review_counters"),
        CheckConstraint("decision IN ('accepted','request_changes','rejected')",
                        name="ck_document_review_decision"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    output_id: Mapped[str] = mapped_column(String(36), nullable=False)
    review_version: Mapped[int] = mapped_column(Integer, nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    expected_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    artifact_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    feedback: Mapped[str] = mapped_column(String(1800), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))


class TaskDocumentReturnRow(Base):
    """API-issued immutable reviewed document return; never an advisory or QA receipt."""

    __tablename__ = "mission_task_document_returns"
    __table_args__ = (
        UniqueConstraint("workspace_id", "collaboration_id", "generation",
                         name="uq_task_doc_return_generation"),
        UniqueConstraint("workspace_id", "request_key", name="uq_task_doc_return_request"),
        ForeignKeyConstraint(
            ["workspace_id", "mission_id", "parent_task_id", "child_task_id", "collaboration_id"],
            ["mission_task_interactions.workspace_id", "mission_task_interactions.mission_id",
             "mission_task_interactions.task_id", "mission_task_interactions.child_task_id",
             "mission_task_interactions.collaboration_id"], name="fk_task_doc_return_interaction"),
        ForeignKeyConstraint(["workspace_id", "output_id", "review_version"],
                             ["mission_document_reviews.workspace_id", "mission_document_reviews.output_id",
                              "mission_document_reviews.review_version"], name="fk_task_doc_return_review"),
        CheckConstraint("generation >= 1 AND review_version >= 1", name="ck_task_doc_return_versions"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False)
    parent_task_id: Mapped[str] = mapped_column(String(36), nullable=False)
    child_task_id: Mapped[str] = mapped_column(String(36), nullable=False)
    collaboration_id: Mapped[str] = mapped_column(String(36), nullable=False)
    generation: Mapped[int] = mapped_column(Integer, nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    output_id: Mapped[str] = mapped_column(String(36), nullable=False)
    review_version: Mapped[int] = mapped_column(Integer, nullable=False)
    receipt_json: Mapped[str] = mapped_column(Text, nullable=False)
    receipt_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))
