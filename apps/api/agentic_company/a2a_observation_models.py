"""API-only immutable external A2A observation quarantine."""
from datetime import datetime, timezone

from sqlalchemy import (CheckConstraint, DateTime, ForeignKeyConstraint, Integer,
                        LargeBinary, String, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class A2AObservationRow(Base):
    __tablename__ = "a2a_observations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "request_id", name="uq_a2a_observation_request"),
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"]),
        ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"]),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 65536", name="ck_a2a_observation_size"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    project_id: Mapped[str] = mapped_column(String(36), nullable=False)
    task_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    peer: Mapped[str] = mapped_column(String(64), nullable=False)
    peer_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    remote_state: Mapped[str] = mapped_column(String(24), nullable=False)
    response_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    artifact_count: Mapped[int] = mapped_column(Integer, nullable=False)
    response_bytes: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))
