"""Durable authorization and readback evidence for a bounded external effect."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class ExternalOperationRow(Base):
    __tablename__ = "external_operations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "request_id", name="uq_external_operation_request"),
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_external_operation_project"),
        ForeignKeyConstraint(["workspace_id", "site_id"], ["workspace_sites.workspace_id", "workspace_sites.id"],
                             name="fk_external_operation_site"),
        ForeignKeyConstraint(["workspace_id", "site_id", "environment_id"],
                             ["site_environments.workspace_id", "site_environments.site_id", "site_environments.id"],
                             name="fk_external_operation_environment"),
        CheckConstraint("state IN ('proposed','queued','dispatching','verified','blocked','unknown')",
                        name="ck_external_operation_state"),
        CheckConstraint("reconcile_attempts BETWEEN 0 AND 4", name="ck_external_operation_reconcile_limit"),
        Index("ix_external_operation_work", "state", "next_check_at", "created_at"),
        Index("ix_external_operation_project_cursor", "workspace_id", "project_id", "id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36))
    project_id: Mapped[str] = mapped_column(String(36))
    site_id: Mapped[str] = mapped_column(String(36))
    site_version: Mapped[int] = mapped_column(Integer)
    environment_id: Mapped[str] = mapped_column(String(36))
    environment_version: Mapped[int] = mapped_column(Integer)
    origin: Mapped[str] = mapped_column(String(253))
    tool_key: Mapped[str] = mapped_column(String(48))
    tool_version: Mapped[int] = mapped_column(Integer)
    request_id: Mapped[str] = mapped_column(String(36))
    resource_id: Mapped[str] = mapped_column(String(36))
    expected_revision: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(160))
    proposal_sha256: Mapped[str] = mapped_column(String(64))
    proposer: Mapped[str] = mapped_column(String(64))
    proposer_version: Mapped[int] = mapped_column(Integer)
    reviewer: Mapped[str | None] = mapped_column(String(64))
    reviewer_version: Mapped[int | None] = mapped_column(Integer)
    state: Mapped[str] = mapped_column(String(16), default="proposed")
    version: Mapped[int] = mapped_column(Integer, default=1)
    error_code: Mapped[str | None] = mapped_column(String(48))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_check_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reconcile_attempts: Mapped[int] = mapped_column(Integer, default=0)
    applied_revision: Mapped[int | None] = mapped_column(Integer)
    observed_revision: Mapped[int | None] = mapped_column(Integer)
    receipt_sha256: Mapped[str | None] = mapped_column(String(64))
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
