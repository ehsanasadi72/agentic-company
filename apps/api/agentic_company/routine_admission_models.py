"""Immutable one-occurrence admission link to an existing native Run."""
from datetime import datetime, timezone

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class RoutineRunAdmissionRow(Base):
    __tablename__ = "routine_run_admissions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "run_id", name="uq_routine_admission_run"),
        UniqueConstraint("workspace_id", "turn_id", name="uq_routine_admission_turn"),
        ForeignKeyConstraint(["occurrence_id"], ["routine_occurrences.id"]),
        ForeignKeyConstraint(["workspace_id", "routine_id"], ["routines.workspace_id", "routines.id"]),
        ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"]),
        ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"]),
        CheckConstraint("reserved_amount > 0", name="ck_routine_admission_amount"),
        CheckConstraint("currency IN ('USD','codex_credit')", name="ck_routine_admission_currency"),
    )
    occurrence_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    routine_id: Mapped[str] = mapped_column(String(36), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    turn_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reserved_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))


class RoutineOutputCandidateRow(Base):
    """Owner-consented exact response identity, without a duplicate private body."""
    __tablename__ = "routine_output_candidates"
    __table_args__ = (
        UniqueConstraint("occurrence_id", name="uq_routine_output_occurrence"),
        ForeignKeyConstraint(["occurrence_id"], ["routine_run_admissions.occurrence_id"]),
        ForeignKeyConstraint(["workspace_id", "run_id"], ["routine_run_admissions.workspace_id", "routine_run_admissions.run_id"]),
        ForeignKeyConstraint(["workspace_id", "turn_id"], ["routine_run_admissions.workspace_id", "routine_run_admissions.turn_id"]),
        ForeignKeyConstraint(["workspace_id", "routine_id"], ["routines.workspace_id", "routines.id"]),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 48000", name="ck_routine_output_size"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    occurrence_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    routine_id: Mapped[str] = mapped_column(String(36), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    turn_id: Mapped[str] = mapped_column(String(36), nullable=False)
    response_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    call_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    candidate_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))


class RoutineOutputDecisionRow(Base):
    """One exact independent decision and, on acceptance, one published artifact."""
    __tablename__ = "routine_output_decisions"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "occurrence_id"],
                             ["routine_output_candidates.workspace_id", "routine_output_candidates.occurrence_id"]),
        ForeignKeyConstraint(["workspace_id", "artifact_id"], ["managed_artifacts.workspace_id", "managed_artifacts.id"]),
        UniqueConstraint("workspace_id", "artifact_id", name="uq_routine_publication_artifact"),
        CheckConstraint("decision IN ('accepted','rejected','withdrawn')", name="ck_routine_output_decision"),
        CheckConstraint("(decision = 'withdrawn' AND authority = 'owner_withdrawal') OR (decision IN ('accepted','rejected') AND authority IN ('human_reviewer','local_confirmation'))", name="ck_routine_output_authority"),
        CheckConstraint("(decision = 'accepted' AND artifact_id IS NOT NULL) OR "
                        "(decision IN ('rejected','withdrawn') AND artifact_id IS NULL)", name="ck_routine_output_publication"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    occurrence_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    candidate_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(64), nullable=False)
    authority: Mapped[str] = mapped_column(String(24), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    note: Mapped[str] = mapped_column(String(1000), nullable=False)
    decision_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    artifact_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))
