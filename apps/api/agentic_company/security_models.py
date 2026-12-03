"""Durable identity state; bearer/refresh tokens are never stored."""

from uuid import uuid4

from sqlalchemy import BigInteger, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class LoginFlowRow(Base):
    __tablename__ = "security_login_flows"
    state_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    browser_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    nonce: Mapped[str] = mapped_column(String(128), nullable=False)
    verifier: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)


class SessionRow(Base):
    __tablename__ = "security_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    public_id: Mapped[str] = mapped_column(String(36), nullable=False, default=lambda: str(uuid4()))
    issuer: Mapped[str] = mapped_column(String(500), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    csrf_token: Mapped[str] = mapped_column(String(128), nullable=False)
    provider_sid_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    identity_issued_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    expires_at: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    __table_args__ = (
        Index("ix_security_sessions_public_id", public_id, unique=True),
        Index("ix_security_sessions_owner", issuer, subject, public_id),
        Index("ix_security_sessions_provider_sid", issuer, provider_sid_sha256),
    )


class ProviderLogoutFenceRow(Base):
    """Durable signed logout floor; raw logout tokens and session IDs are absent."""
    __tablename__ = "identity_provider_logout_fences"
    target_sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    revoked_through: Mapped[int] = mapped_column(BigInteger, nullable=False)


class WorkspaceMemberRow(Base):
    __tablename__ = "security_workspace_members"
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    principal_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    worker_lock: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")


class SecurityAuditRow(Base):
    __tablename__ = "security_audit_events"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    request_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    principal_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_principal_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_role: Mapped[str | None] = mapped_column(String(24), nullable=True)
    bindings_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    workspace_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    route: Mapped[str] = mapped_column(String(240), nullable=False)
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    __table_args__ = (Index("ix_security_audit_workspace_history", workspace_id, created_at.desc(), id),)


class SecurityRateRow(Base):
    __tablename__ = "security_rate_limits"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    bucket: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False)
