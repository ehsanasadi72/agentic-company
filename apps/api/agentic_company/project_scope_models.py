"""Executable Project scope attached to existing conversations and Model Runs."""
from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKeyConstraint, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class ProjectExecutorRow(Base):
    __tablename__ = "project_executors"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_project_executor_project_scope"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    principal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)


class ProjectCheckoutRow(Base):
    __tablename__ = "project_checkouts"
    __table_args__ = (
        Index("ix_project_checkouts_workspace_checkout", "workspace_id", "checkout_id"),
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_project_checkout_project_scope"),
        ForeignKeyConstraint(["workspace_id", "checkout_id"], ["repository_checkouts.workspace_id", "repository_checkouts.id"],
                             name="fk_project_checkout_checkout_scope"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    checkout_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    revision_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)


class ProjectConversationRow(Base):
    __tablename__ = "project_conversations"
    __table_args__ = (
        UniqueConstraint("workspace_id", "conversation_id", name="uq_project_conversation_scope"),
        ForeignKeyConstraint(["workspace_id", "conversation_id"], ["conversations.workspace_id", "conversations.id"],
                             name="fk_project_conversation_conversation_scope"),
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_project_conversation_project_scope"),
        ForeignKeyConstraint(["workspace_id", "project_id", "checkout_id"],
                             ["project_checkouts.workspace_id", "project_checkouts.project_id", "project_checkouts.checkout_id"],
                             name="fk_project_conversation_checkout_scope"),
        CheckConstraint("(checkout_id IS NULL AND checkout_version IS NULL AND checkout_revision_sha IS NULL) OR "
                        "(checkout_id IS NOT NULL AND checkout_version IS NOT NULL AND checkout_revision_sha IS NOT NULL)",
                        name="ck_project_conversation_checkout_pair"),
    )
    conversation_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    project_id: Mapped[str] = mapped_column(String(36), nullable=False)
    checkout_id: Mapped[str | None] = mapped_column(String(36))
    checkout_version: Mapped[int | None] = mapped_column(Integer)
    checkout_revision_sha: Mapped[str | None] = mapped_column(String(64))


class ProjectRunRow(Base):
    __tablename__ = "project_model_runs"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"],
                             name="fk_project_run_model_scope"),
        ForeignKeyConstraint(["workspace_id", "conversation_id"],
                             ["project_conversations.workspace_id", "project_conversations.conversation_id"],
                             name="fk_project_run_conversation_scope"),
        ForeignKeyConstraint(["workspace_id", "advisory_project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_project_run_advisory_scope"),
        CheckConstraint("(conversation_id IS NULL) <> (advisory_project_id IS NULL)",
                        name="ck_project_run_origin"),
    )
    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    conversation_id: Mapped[str | None] = mapped_column(String(36))
    advisory_project_id: Mapped[str | None] = mapped_column(String(36))
    executor_version: Mapped[int] = mapped_column(Integer, nullable=False)


class AdvisoryProjectScopeRow(Base):
    __tablename__ = "advisory_project_scopes"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "collaboration_id"],
                             ["collaboration_requests.workspace_id", "collaboration_requests.id"],
                             name="fk_advisory_project_collaboration_scope"),
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_advisory_project_project_scope"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    collaboration_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(36), nullable=False)
    principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    executor_version: Mapped[int] = mapped_column(Integer, nullable=False)


class ProjectBudgetRow(Base):
    __tablename__ = "project_model_budgets"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_project_budget_project_scope"),
        CheckConstraint("limit_microusd >= 0 AND reserved_microusd >= 0 AND spent_microusd >= 0",
                        name="ck_project_budget_nonnegative"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    limit_microusd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    reserved_microusd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    spent_microusd: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    limit_microcredits: Mapped[int | None] = mapped_column(BigInteger)
    reserved_microcredits: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    spent_microcredits: Mapped[int] = mapped_column(BigInteger, nullable=False, server_default="0")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
