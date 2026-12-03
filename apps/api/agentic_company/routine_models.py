"""Native recurring-work definitions; immutable versions and human lifecycle events."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class RoutineRow(Base):
    __tablename__ = "routines"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_routine_scope"),
        ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_routine_workspace"),
        CheckConstraint("generation >= 1 AND latest_version >= 1", name="ck_routine_generation"),
        CheckConstraint("state IN ('draft', 'reviewed', 'changes_required', 'paused', 'archived')", name="ck_routine_state"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    generation: Mapped[int] = mapped_column(Integer, nullable=False)
    latest_version: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class RoutineVersionRow(Base):
    __tablename__ = "routine_versions"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "routine_id"], ["routines.workspace_id", "routines.id"],
                             name="fk_routine_version_scope"),
        ForeignKeyConstraint(["workspace_id", "agent_id"], ["organization_agents.workspace_id", "organization_agents.id"],
                             name="fk_routine_version_agent"),
        CheckConstraint("version >= 1", name="ck_routine_version"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    routine_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    agent_id: Mapped[str] = mapped_column(String(36), nullable=False)
    content_json: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    author: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class RoutineEventRow(Base):
    __tablename__ = "routine_events"
    __table_args__ = (
        UniqueConstraint("workspace_id", "request_id", name="uq_routine_event_request"),
        UniqueConstraint("workspace_id", "routine_id", "generation", name="uq_routine_event_generation"),
        ForeignKeyConstraint(["workspace_id", "routine_id", "routine_version"],
                             ["routine_versions.workspace_id", "routine_versions.routine_id", "routine_versions.version"],
                             name="fk_routine_event_version"),
        CheckConstraint("generation >= 1", name="ck_routine_event_generation"),
        CheckConstraint("kind IN ('create', 'revise', 'accept', 'changes_required', 'pause', 'archive')", name="ck_routine_event_kind"),
        CheckConstraint("authority IN ('owner', 'human_reviewer', 'local_confirmation')", name="ck_routine_event_authority"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    routine_id: Mapped[str] = mapped_column(String(36), nullable=False)
    routine_version: Mapped[int] = mapped_column(Integer, nullable=False)
    generation: Mapped[int] = mapped_column(Integer, nullable=False)
    version_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(24), nullable=False)
    authority: Mapped[str] = mapped_column(String(24), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    note: Mapped[str | None] = mapped_column(String(1000))
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
