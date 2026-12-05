"""Immutable native evaluation definitions, comparison receipts and decisions."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


def utcnow():
    return datetime.now(timezone.utc)


class EvaluationSuiteRow(Base):
    __tablename__ = "native_eval_suites"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_native_eval_suite_scope"),
        UniqueConstraint("workspace_id", "name", "version", name="uq_native_eval_suite_version"),
        UniqueConstraint("workspace_id", "request_id", name="uq_native_eval_suite_request"),
        ForeignKeyConstraint(["workspace_id"], ["workspaces.id"]),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    author: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    definition_json: Mapped[str] = mapped_column(Text, nullable=False)
    definition_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class EvaluationSuiteReviewRow(Base):
    __tablename__ = "native_eval_suite_reviews"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "suite_id"], ["native_eval_suites.workspace_id", "native_eval_suites.id"]),
        UniqueConstraint("workspace_id", "request_id", name="uq_native_eval_suite_review_request"),
    )
    suite_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(64), nullable=False)
    authority: Mapped[str] = mapped_column(String(24), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    definition_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    note: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class EvaluationSuiteStopRow(Base):
    __tablename__ = "native_eval_suite_stops"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "suite_id"], ["native_eval_suites.workspace_id", "native_eval_suites.id"]),
    )
    suite_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    definition_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reason: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class EvaluationRunRow(Base):
    __tablename__ = "native_eval_runs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_native_eval_run_scope"),
        UniqueConstraint("workspace_id", "change_id", name="uq_native_eval_change_binding"),
        UniqueConstraint("workspace_id", "request_id", name="uq_native_eval_run_request"),
        ForeignKeyConstraint(["workspace_id", "suite_id"], ["native_eval_suites.workspace_id", "native_eval_suites.id"]),
        ForeignKeyConstraint(["workspace_id", "change_id"], ["workspace_config_changes.workspace_id", "workspace_config_changes.id"]),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    change_id: Mapped[str] = mapped_column(String(36), nullable=False)
    suite_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    receipt_json: Mapped[str] = mapped_column(Text, nullable=False)
    receipt_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class EvaluationRunReviewRow(Base):
    __tablename__ = "native_eval_run_reviews"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "run_id"], ["native_eval_runs.workspace_id", "native_eval_runs.id"]),
        UniqueConstraint("workspace_id", "request_id", name="uq_native_eval_run_review_request"),
    )
    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(64), nullable=False)
    authority: Mapped[str] = mapped_column(String(24), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    receipt_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    note: Mapped[str] = mapped_column(String(1000), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
