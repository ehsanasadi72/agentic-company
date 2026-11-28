"""Workspace-bound tool grants and read-operation receipts."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class ToolGrantRow(Base):
    __tablename__ = "tool_grants"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_tool_grant_scope_id"),
        UniqueConstraint("workspace_id", "request_key", name="uq_tool_grant_request"),
        ForeignKeyConstraint(["workspace_id", "agent_id"],
                             ["organization_agents.workspace_id", "organization_agents.id"],
                             name="fk_tool_grant_agent_scope"),
        CheckConstraint("max_calls >= 1 AND max_calls <= 20 AND used_calls >= 0 AND used_calls <= max_calls",
                        name="ck_tool_grant_calls"),
        CheckConstraint("state IN ('active','revoked')", name="ck_tool_grant_state"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    agent_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_key: Mapped[str] = mapped_column(String(80), nullable=False)
    tool_version: Mapped[int] = mapped_column(Integer, nullable=False)
    scope_json: Mapped[str] = mapped_column(Text, nullable=False)
    max_calls: Mapped[int] = mapped_column(Integer, nullable=False)
    used_calls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    state: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    granted_by_principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))


class ToolInvocationRow(Base):
    __tablename__ = "tool_invocations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "request_key", name="uq_tool_invocation_request"),
        ForeignKeyConstraint(["workspace_id", "run_id"],
                             ["model_runs.workspace_id", "model_runs.id"],
                             name="fk_tool_invocation_run_scope"),
        ForeignKeyConstraint(["workspace_id", "grant_id"],
                             ["tool_grants.workspace_id", "tool_grants.id"],
                             name="fk_tool_invocation_grant_scope"),
        CheckConstraint("state IN ('completed')", name="ck_tool_invocation_state"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    grant_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    tool_key: Mapped[str] = mapped_column(String(80), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    result_json: Mapped[str] = mapped_column(Text, nullable=False)
    result_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))
