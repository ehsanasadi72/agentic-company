"""Immutable Agent profile snapshots; live authority remains elsewhere."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class AgentProfileRevisionRow(Base):
    __tablename__ = "agent_profile_revisions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "agent_id", "profile_version", name="uq_agent_profile_revision"),
        UniqueConstraint("workspace_id", "agent_id", "id", name="uq_agent_profile_revision_scope"),
        ForeignKeyConstraint(["workspace_id", "agent_id"],
                             ["organization_agents.workspace_id", "organization_agents.id"],
                             name="fk_agent_profile_revision_agent"),
        CheckConstraint("profile_version >= 1", name="ck_agent_profile_revision_version"),
        CheckConstraint("reason IN ('baseline', 'created', 'edited', 'template_created', 'template_upgrade')",
                        name="ck_agent_profile_revision_reason"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(36), nullable=False)
    profile_version: Mapped[int] = mapped_column(Integer, nullable=False)
    content_json: Mapped[str] = mapped_column(Text, nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reason: Mapped[str] = mapped_column(String(24), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))
