"""Private extractive memory proposals; no duplicate text storage."""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class MemoryProposalRow(Base):
    __tablename__ = "memory_proposals"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_memory_proposal_scope"),
        UniqueConstraint("workspace_id", "owner", "request_id", name="uq_memory_proposal_request"),
        UniqueConstraint("workspace_id", "owner", "source_turn_id", "kind", "content_sha256",
                         name="uq_memory_proposal_source"),
        ForeignKeyConstraint(["workspace_id", "source_turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"]),
        CheckConstraint("start_offset >= 0 AND end_offset > start_offset AND end_offset - start_offset <= 2000",
                        name="ck_memory_proposal_range"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    source_turn_id: Mapped[str] = mapped_column(String(36), nullable=False)
    source_response_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    start_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    end_offset: Mapped[int] = mapped_column(Integer, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    proposal_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class MemoryProposalDecisionRow(Base):
    __tablename__ = "memory_proposal_decisions"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "proposal_id"], ["memory_proposals.workspace_id", "memory_proposals.id"]),
        ForeignKeyConstraint(["workspace_id", "record_id"], ["memory_records.workspace_id", "memory_records.id"]),
        UniqueConstraint("workspace_id", "owner", "request_id", name="uq_memory_proposal_decision_request"),
        CheckConstraint("(decision = 'rejected' AND record_id IS NULL) OR "
                        "(decision IN ('accepted','edited') AND record_id IS NOT NULL)",
                        name="ck_memory_proposal_decision"),
    )
    proposal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    proposal_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    record_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
