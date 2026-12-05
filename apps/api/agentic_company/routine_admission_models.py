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
