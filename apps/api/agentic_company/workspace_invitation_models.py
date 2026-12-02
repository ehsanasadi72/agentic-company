"""Durable, single-use OIDC invitations; plaintext tokens are never stored."""

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class WorkspaceInvitationRow(Base):
    __tablename__ = "security_workspace_invitations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id"), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    issuer: Mapped[str] = mapped_column(String(500), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    role: Mapped[str] = mapped_column(String(24), nullable=False)
    creator_subject: Mapped[str] = mapped_column(String(255), nullable=False)
    creator_principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    expires_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    accepted_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    revoked_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)

    __table_args__ = (
        UniqueConstraint("workspace_id", "creator_principal_id", "request_id",
                         name="uq_workspace_invitation_request"),
        CheckConstraint("role IN ('viewer', 'editor', 'reviewer', 'admin')",
                        name="ck_workspace_invitation_role"),
        CheckConstraint("expires_at > created_at", name="ck_workspace_invitation_expiry"),
        CheckConstraint("accepted_at IS NULL OR revoked_at IS NULL",
                        name="ck_workspace_invitation_terminal"),
        Index("ix_workspace_invitation_history", workspace_id, created_at.desc(), id),
        Index("ix_workspace_invitation_target", workspace_id, principal_id),
    )
