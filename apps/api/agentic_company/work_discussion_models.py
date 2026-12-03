"""Append-only revisions for human discussion on shared Tasks."""
from datetime import datetime

from sqlalchemy import (Boolean, CheckConstraint, DateTime, ForeignKeyConstraint,
                        Index, Integer, String, Text, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class WorkDiscussionRevisionRow(Base):
    __tablename__ = "work_discussion_revisions"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "task_id"], ["mission_tasks.workspace_id", "mission_tasks.id"],
                             name="fk_discussion_task_scope"),
        ForeignKeyConstraint(["workspace_id", "artifact_id"], ["managed_artifacts.workspace_id", "managed_artifacts.id"],
                             name="fk_discussion_artifact_scope"),
        UniqueConstraint("workspace_id", "task_id", "author_principal_id", "request_id",
                         name="uq_discussion_request"),
        CheckConstraint("version >= 1", name="ck_discussion_version"),
        CheckConstraint("(artifact_id IS NULL AND artifact_sha256 IS NULL) OR "
                        "(artifact_id IS NOT NULL AND artifact_sha256 IS NOT NULL)",
                        name="ck_discussion_artifact_pair"),
        CheckConstraint("(tombstone AND body = '' AND artifact_id IS NULL) OR "
                        "(NOT tombstone AND length(body) BETWEEN 1 AND 4000)",
                        name="ck_discussion_body"),
        Index("ix_discussion_task_cursor", "workspace_id", "task_id", "version", "created_at", "comment_id"),
    )
    comment_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    task_id: Mapped[str] = mapped_column(String(36), nullable=False)
    author_principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    artifact_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    artifact_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tombstone: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
