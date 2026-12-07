"""Immutable, attempt-bound native Task admission identities."""
from datetime import datetime, timezone

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class TaskNativeAdmissionRow(Base):
    __tablename__ = "mission_task_native_admissions"
    __table_args__ = (
        UniqueConstraint("workspace_id", "task_id", "task_attempt", name="uq_native_task_attempt"),
        UniqueConstraint("workspace_id", "request_key", name="uq_native_task_request"),
        UniqueConstraint("workspace_id", "turn_id", name="uq_native_task_turn"),
        UniqueConstraint("workspace_id", "conversation_id", name="uq_native_task_conversation"),
        ForeignKeyConstraint(["workspace_id", "mission_id", "task_id"],
                             ["mission_tasks.workspace_id", "mission_tasks.mission_id", "mission_tasks.id"],
                             name="fk_native_task_scope"),
        ForeignKeyConstraint(["workspace_id", "mission_id", "contract_revision"],
                             ["mission_contract_revisions.workspace_id", "mission_contract_revisions.mission_id",
                              "mission_contract_revisions.revision"], name="fk_native_task_contract"),
        ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"],
                             name="fk_native_task_run"),
        ForeignKeyConstraint(["workspace_id", "turn_id"], ["conversation_turns.workspace_id", "conversation_turns.id"],
                             name="fk_native_task_turn"),
        ForeignKeyConstraint(["workspace_id", "conversation_id"], ["conversations.workspace_id", "conversations.id"],
                             name="fk_native_task_conversation"),
        ForeignKeyConstraint(["workspace_id", "mission_id", "parent_task_id", "task_id", "collaboration_id"],
                             ["mission_task_interactions.workspace_id", "mission_task_interactions.mission_id",
                              "mission_task_interactions.task_id", "mission_task_interactions.child_task_id",
                              "mission_task_interactions.collaboration_id"], name="fk_native_task_delegation"),
        CheckConstraint("task_version >= 1 AND task_attempt >= 1 AND task_attempt <= 3 AND contract_revision >= 1",
                        name="ck_native_task_generations"),
        CheckConstraint("reserved_amount > 0 AND currency IN ('USD','codex_credit')",
                        name="ck_native_task_reservation"),
        CheckConstraint("security_mode IN ('local','oidc')", name="ck_native_task_security_mode"),
        CheckConstraint(
            "(parent_task_id IS NULL AND parent_task_version IS NULL AND parent_attempt IS NULL "
            "AND parent_agent_id IS NULL AND collaboration_id IS NULL) OR "
            "(parent_task_id IS NOT NULL AND parent_task_version IS NOT NULL AND parent_task_version >= 1 "
            "AND parent_attempt IS NOT NULL AND parent_attempt >= 1 "
            "AND parent_agent_id IS NOT NULL AND collaboration_id IS NOT NULL)",
            name="ck_native_task_parent_pin"),
    )

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False)
    task_id: Mapped[str] = mapped_column(String(36), nullable=False)
    task_version: Mapped[int] = mapped_column(Integer, nullable=False)
    task_attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    security_mode: Mapped[str] = mapped_column(String(8), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(36), nullable=False)
    plan_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    contract_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    contract_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    coverage_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    objective_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    task_content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    parent_task_id: Mapped[str | None] = mapped_column(String(36))
    parent_task_version: Mapped[int | None] = mapped_column(Integer)
    parent_attempt: Mapped[int | None] = mapped_column(Integer)
    parent_agent_id: Mapped[str | None] = mapped_column(String(36))
    collaboration_id: Mapped[str | None] = mapped_column(String(36))
    conversation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    turn_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    quote_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    model_config_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    skill_pins_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    price_revision_id: Mapped[str] = mapped_column(String(36), nullable=False)
    capacity_revision_id: Mapped[str] = mapped_column(String(36), nullable=False)
    input_token_bound: Mapped[int] = mapped_column(Integer, nullable=False)
    output_token_bound: Mapped[int] = mapped_column(Integer, nullable=False)
    reserved_amount: Mapped[int] = mapped_column(BigInteger, nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))


class TaskNativeContinuationRow(Base):
    """One immutable replacement Run for an existing text-only Task attempt.

    The root admission owns the Task, Turn, conversation and reviewed model
    envelope. The child has exactly the same envelope; its separate Run and
    reservation retain their own execution and settlement history.
    """
    __tablename__ = "mission_task_native_continuations"
    __table_args__ = (
        UniqueConstraint("root_run_id", name="uq_native_task_cont_root"),
        UniqueConstraint("workspace_id", "request_key", name="uq_native_task_cont_request"),
        ForeignKeyConstraint(["root_run_id"], ["mission_task_native_admissions.run_id"],
                             name="fk_native_task_cont_admission"),
        ForeignKeyConstraint(["workspace_id", "root_run_id"], ["model_runs.workspace_id", "model_runs.id"],
                             name="fk_native_task_cont_parent"),
        ForeignKeyConstraint(["workspace_id", "run_id"], ["model_runs.workspace_id", "model_runs.id"],
                             name="fk_native_task_cont_run"),
        CheckConstraint("root_run_id <> run_id AND parent_run_version >= 2",
                        name="ck_native_task_cont_lineage"),
    )

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    root_run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    parent_run_version: Mapped[int] = mapped_column(Integer, nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    quote_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    checkpoint_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))
