"""Immutable inputs and outcomes for human-requested plan revisions."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class PlanRevisionRow(Base):
    __tablename__ = "mission_plan_revisions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "request_key", name="uq_plan_revision_request"),
        UniqueConstraint("mission_id", "number", name="uq_plan_revision_number"),
        ForeignKeyConstraint(["workspace_id", "mission_id"], ["missions.workspace_id", "missions.id"],
                             name="fk_plan_revision_mission_scope"),
        CheckConstraint("state IN ('queued','running','completed','failed','interrupted')",
                        name="ck_plan_revision_state"),
        CheckConstraint("(result_json IS NULL AND result_sha256 IS NULL) OR "
                        "(result_json IS NOT NULL AND result_sha256 IS NOT NULL)",
                        name="ck_plan_revision_result_pair"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    requested_by_principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_json: Mapped[str] = mapped_column(Text, nullable=False)
    answers_json: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    result_json: Mapped[str | None] = mapped_column(Text)
    result_sha256: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))
