"""Durable Goal cadence and immutable identities for each scheduled check-in."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKeyConstraint, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class GoalScheduleRow(Base):
    __tablename__ = "goal_schedules"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "goal_id"], ["workspace_goals.workspace_id", "workspace_goals.id"],
                             name="fk_goal_schedule_goal_scope"),
        CheckConstraint("every_days BETWEEN 1 AND 90", name="ck_goal_schedule_cadence"),
        CheckConstraint("version > 0", name="ck_goal_schedule_version"),
        Index("ix_goal_schedule_due", "enabled", "next_due_at", "goal_id"),
    )

    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    goal_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    next_due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    every_days: Mapped[int] = mapped_column(Integer)
    version: Mapped[int] = mapped_column(Integer, default=1)
    enabled: Mapped[bool] = mapped_column(Boolean)


class GoalCheckInRow(Base):
    __tablename__ = "goal_check_ins"
    __table_args__ = (
        UniqueConstraint("workspace_id", "goal_id", "scheduled_for", name="uq_goal_check_in_slot"),
        UniqueConstraint("workspace_id", "task_id", name="uq_goal_check_in_task"),
        UniqueConstraint("workspace_id", "goal_id", "observation_id", name="uq_goal_check_in_observation"),
        ForeignKeyConstraint(["workspace_id", "goal_id"], ["goal_schedules.workspace_id", "goal_schedules.goal_id"],
                             name="fk_goal_check_in_schedule_scope"),
        ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                             name="fk_goal_check_in_task_scope"),
        ForeignKeyConstraint(["workspace_id", "goal_id", "observation_id"],
                             ["goal_observations.workspace_id", "goal_observations.goal_id", "goal_observations.id"],
                             name="fk_goal_check_in_observation_scope"),
        CheckConstraint("schedule_version > 0", name="ck_goal_check_in_revision"),
        Index("ix_goal_check_in_history", "workspace_id", "goal_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36))
    goal_id: Mapped[str] = mapped_column(String(36))
    scheduled_for: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    schedule_version: Mapped[int] = mapped_column(Integer)
    task_id: Mapped[str] = mapped_column(String(36))
    observation_id: Mapped[str | None] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
