"""Versioned suggestions for improving a Project's future plans."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class ProcessImprovementRow(Base):
    __tablename__ = "process_improvements"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_process_improvement_project"),
        UniqueConstraint("workspace_id", "project_id", "test_revision_sha256", "version",
                         name="uq_process_improvement_version"),
        UniqueConstraint("workspace_id", "project_id", "evidence_sha256", name="uq_process_improvement_evidence"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    project_id: Mapped[str] = mapped_column(String(36), nullable=False)
    test_revision_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_json: Mapped[str] = mapped_column(Text, nullable=False)
    proposed_change: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))


class ProcessEvaluationScheduleRow(Base):
    __tablename__ = "process_evaluation_schedules"
    __table_args__ = (
        ForeignKeyConstraint(["improvement_id"], ["process_improvements.id"], name="fk_process_schedule_proposal"),
        ForeignKeyConstraint(["mission_id"], ["missions.id"], name="fk_process_schedule_mission"),
    )

    improvement_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False)
    plan_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    owner_principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    interval_days: Mapped[int] = mapped_column(Integer, nullable=False)
    max_checks: Mapped[int] = mapped_column(Integer, nullable=False)
    remaining_checks: Mapped[int] = mapped_column(Integer, nullable=False)
    next_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProcessEvaluationRow(Base):
    __tablename__ = "process_evaluations"
    __table_args__ = (ForeignKeyConstraint(["improvement_id"], ["process_evaluation_schedules.improvement_id"],
                                          name="fk_process_evaluation_schedule"),)

    improvement_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    passed_tasks: Mapped[int] = mapped_column(Integer, nullable=False)
    failed_tasks: Mapped[int] = mapped_column(Integer, nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
