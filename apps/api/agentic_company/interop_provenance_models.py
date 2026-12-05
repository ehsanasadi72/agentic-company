"""Immutable reviewed OpenAPI provenance and native CloudEvents pull outbox."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKeyConstraint, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class ImportedReadOperationRow(Base):
    __tablename__ = "interop_read_operations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_interop_operation_scope"),
        UniqueConstraint("workspace_id", "request_id", name="uq_interop_operation_request"),
        UniqueConstraint("workspace_id", "preview_sha256", name="uq_interop_operation_preview"),
        ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    preview_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    preview_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class ImportedReadGrantRow(Base):
    __tablename__ = "interop_read_grants"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "grant_id"], ["tool_grants.workspace_id", "tool_grants.id"]),
        ForeignKeyConstraint(["workspace_id", "operation_id"],
                             ["interop_read_operations.workspace_id", "interop_read_operations.id"]),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    grant_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    operation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    preview_sha256: Mapped[str] = mapped_column(String(64), nullable=False)


class CloudEventOutboxRow(Base):
    __tablename__ = "interop_event_outbox"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_interop_event_scope"),
        ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
        ForeignKeyConstraint(["id"], ["routine_occurrences.id"]),
    )
    # The immutable native occurrence ID is also the CloudEvents ID.
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    event_json: Mapped[str] = mapped_column(Text, nullable=False)
    event_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class CloudEventAckRow(Base):
    __tablename__ = "interop_event_acks"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "event_id"],
                             ["interop_event_outbox.workspace_id", "interop_event_outbox.id"]),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    consumer: Mapped[str] = mapped_column(String(64), primary_key=True)
    event_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
