"""Short-lived MCP App transport sessions shared across API replicas."""
from sqlalchemy import BigInteger, Boolean, ForeignKeyConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class ReviewAppSessionRow(Base):
    __tablename__ = "mcp_review_app_sessions"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], name="fk_review_app_session_workspace"),
    )
    token_sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    scope_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[int] = mapped_column(BigInteger, nullable=False)
    initialized: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
