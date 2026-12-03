"""Separate directory-managed access from durable manual Workspace grants."""
from sqlalchemy import BigInteger, Boolean, CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class IdentityPolicyRevisionRow(Base):
    __tablename__ = "identity_policy_revisions"
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, primary_key=True)
    issuer: Mapped[str] = mapped_column(String(512), nullable=False)
    rules_json: Mapped[str] = mapped_column(Text, nullable=False)
    proposal_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    activated_by: Mapped[str] = mapped_column(String(64), nullable=False)
    activated_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    __table_args__ = (CheckConstraint("version >= 1", name="ck_identity_policy_version"),)


class IdentityObservationRow(Base):
    __tablename__ = "identity_observations"
    principal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    issuer: Mapped[str] = mapped_column(String(512), nullable=False)
    issued_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    claims_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    conflicted: Mapped[bool] = mapped_column(Boolean, nullable=False)


class ManagedMembershipRow(Base):
    __tablename__ = "identity_managed_memberships"
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    principal_id: Mapped[str] = mapped_column(ForeignKey("identity_observations.principal_id"), primary_key=True)
    policy_version: Mapped[int] = mapped_column(Integer, nullable=False)
    block_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    session_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    observed_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expires_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "policy_version"],
                             ["identity_policy_revisions.workspace_id", "identity_policy_revisions.version"],
                             name="fk_managed_membership_policy"),
        CheckConstraint("role = 'viewer'", name="ck_managed_membership_viewer"),
        CheckConstraint("expires_at > observed_at", name="ck_managed_membership_lease"),
        Index("ix_managed_membership_principal", "principal_id", "expires_at"),
    )


class ManagedIdentityBlockRow(Base):
    __tablename__ = "identity_managed_blocks"
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    principal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    blocked: Mapped[bool] = mapped_column(Boolean, nullable=False)
    changed_by: Mapped[str] = mapped_column(String(64), nullable=False)
    changed_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    __table_args__ = (CheckConstraint("version >= 1", name="ck_identity_block_version"),)
