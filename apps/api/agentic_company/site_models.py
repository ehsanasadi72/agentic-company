"""Workspace registry for sites and independently addressed environments."""
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class SiteRow(Base):
    __tablename__ = "workspace_sites"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_site_workspace"),
        UniqueConstraint("workspace_id", "id", name="uq_site_scope_id"),
        UniqueConstraint("workspace_id", "slug", name="uq_site_scope_slug"),
        CheckConstraint("status IN ('active','archived')", name="ck_site_status"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class SiteEnvironmentRow(Base):
    __tablename__ = "site_environments"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "site_id"],
                             ["workspace_sites.workspace_id", "workspace_sites.id"], name="fk_environment_site_scope"),
        UniqueConstraint("workspace_id", "site_id", "slug", name="uq_site_environment_slug"),
        UniqueConstraint("workspace_id", "site_id", "id", name="uq_site_environment_scope"),
        UniqueConstraint("workspace_id", "origin", name="uq_site_environment_origin"),
        CheckConstraint("kind IN ('staging','production')", name="ck_site_environment_kind"),
        CheckConstraint("status IN ('active','archived')", name="ck_site_environment_status"),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    site_id: Mapped[str] = mapped_column(String(36), nullable=False)
    slug: Mapped[str] = mapped_column(String(64), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    origin: Mapped[str] = mapped_column(String(253), nullable=False)
    platform_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    commerce_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    theme_version: Mapped[str] = mapped_column(String(32), nullable=False, default="")
    observed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)


class ProjectSiteLinkRow(Base):
    __tablename__ = "project_site_links"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "project_id"], ["projects.workspace_id", "projects.id"],
                             name="fk_project_site_project_scope"),
        ForeignKeyConstraint(["workspace_id", "site_id"], ["workspace_sites.workspace_id", "workspace_sites.id"],
                             name="fk_project_site_site_scope"),
    )
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    site_id: Mapped[str] = mapped_column(String(36), primary_key=True)
