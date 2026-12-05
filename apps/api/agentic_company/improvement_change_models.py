"""Immutable association between a private reviewed improvement and native change."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKeyConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class SkillImprovementChangeRow(Base):
    __tablename__ = "skill_improvement_changes"
    __table_args__ = (
        UniqueConstraint("workspace_id", "change_id", name="uq_improvement_native_change"),
        UniqueConstraint("workspace_id", "revision_id", name="uq_improvement_native_revision"),
        UniqueConstraint("workspace_id", "request_id", name="uq_improvement_change_request"),
        ForeignKeyConstraint(["improvement_id"], ["skill_improvements.id"]),
        ForeignKeyConstraint(["workspace_id", "change_id"],
                             ["workspace_config_changes.workspace_id", "workspace_config_changes.id"]),
        ForeignKeyConstraint(["workspace_id", "slug", "revision_id"],
                             ["skill_revisions.workspace_id", "skill_revisions.slug", "skill_revisions.id"]),
    )
    improvement_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    change_id: Mapped[str] = mapped_column(String(36), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    revision_id: Mapped[str] = mapped_column(String(36), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    review_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    suite_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    candidate_tree_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))
