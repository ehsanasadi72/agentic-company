"""API-only immutable quarantined Skill package and native import provenance."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (CheckConstraint, DateTime, ForeignKeyConstraint, Integer,
                        LargeBinary, String, UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class RegistrySkillPackageRow(Base):
    __tablename__ = "registry_skill_packages"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_registry_package_scope"),
        UniqueConstraint("workspace_id", "request_id", name="uq_registry_package_request"),
        UniqueConstraint("workspace_id", "archive_sha256", name="uq_registry_package_archive"),
        ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_registry_package_workspace"),
        CheckConstraint("size_bytes > 0 AND size_bytes <= 4194304", name="ck_registry_package_size"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    archive_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    archive: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    package_format: Mapped[str] = mapped_column(String(16), nullable=False, default="native", server_default="native")
    signer_key_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    detached_signature: Mapped[str | None] = mapped_column(String(88), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))


class RegistrySkillImportRow(Base):
    __tablename__ = "registry_skill_imports"
    __table_args__ = (
        UniqueConstraint("workspace_id", "request_id", name="uq_registry_skill_import_request"),
        UniqueConstraint("workspace_id", "slug", "revision_id", name="uq_registry_skill_import_revision"),
        ForeignKeyConstraint(["workspace_id", "package_id"],
                             ["registry_skill_packages.workspace_id", "registry_skill_packages.id"],
                             name="fk_registry_skill_import_package"),
        ForeignKeyConstraint(["workspace_id", "slug", "revision_id"],
                             ["skill_revisions.workspace_id", "skill_revisions.slug", "skill_revisions.id"],
                             name="fk_registry_skill_import_revision"),
        CheckConstraint("revision_version >= 1", name="ck_registry_skill_import_version"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    package_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(64), nullable=False)
    authority: Mapped[str] = mapped_column(String(24), nullable=False)
    archive_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    manifest_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    revision_id: Mapped[str] = mapped_column(String(36), nullable=False)
    revision_version: Mapped[int] = mapped_column(Integer, nullable=False)
    native_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))
