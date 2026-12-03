"""Immutable Workbench job identity and signed terminal receipt."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKeyConstraint, Integer, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class WorkbenchJobRow(Base):
    __tablename__ = "workbench_jobs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_workbench_job_scope"),
        UniqueConstraint("workspace_id", "request_id", name="uq_workbench_job_request"),
        ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"]),
        ForeignKeyConstraint(["workspace_id", "grant_id"], ["tool_grants.workspace_id", "tool_grants.id"]),
        ForeignKeyConstraint(["workspace_id", "artifact_id"], ["managed_artifacts.workspace_id", "managed_artifacts.id"]),
        ForeignKeyConstraint(["workspace_id", "conversation_id"], ["conversations.workspace_id", "conversations.id"]),
        ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"]),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    turn_id: Mapped[str] = mapped_column(String(36), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    grant_id: Mapped[str] = mapped_column(String(36), nullable=False)
    grant_version: Mapped[int] = mapped_column(Integer, nullable=False)
    artifact_id: Mapped[str] = mapped_column(String(36), nullable=False)
    manifest_json: Mapped[str] = mapped_column(Text, nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))


class WorkbenchJobResultRow(Base):
    __tablename__ = "workbench_job_results"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "job_id"], ["workbench_jobs.workspace_id", "workbench_jobs.id"]),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    job_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    receipt_json: Mapped[str] = mapped_column(Text, nullable=False)
    receipt_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    signature_b64: Mapped[str] = mapped_column(String(88), nullable=False)
    artifact: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))
