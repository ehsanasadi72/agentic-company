"""Append-only plan clarifications and non-authoritative process observations."""
from sqlalchemy import ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from agentic_company.db import Base


class PlanClarificationRow(Base):
    __tablename__ = "plan_clarifications"
    __table_args__ = (
        UniqueConstraint("mission_id", "plan_sha256", "question_index", "version",
                         name="uq_plan_clarification_version"),
        ForeignKeyConstraint(["workspace_id", "mission_id"], ["missions.workspace_id", "missions.id"],
                             name="fk_plan_clarification_mission_scope"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), index=True)
    mission_id: Mapped[str] = mapped_column(String(36), index=True)
    plan_sha256: Mapped[str] = mapped_column(String(64))
    question_index: Mapped[int] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(Integer)
    answer: Mapped[str] = mapped_column(Text)
    created_at: Mapped[int] = mapped_column(Integer)


class WorkerObservationRow(Base):
    __tablename__ = "worker_observations"
    kind: Mapped[str] = mapped_column(String(40), primary_key=True)
    seen_at: Mapped[int] = mapped_column(Integer)
    model_configuration: Mapped[str] = mapped_column(String(20))
