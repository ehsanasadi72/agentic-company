"""Immutable owner-reviewed compaction bound to one exact future user message."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKeyConstraint, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from agentic_company.db import Base


class ConversationCompactionRow(Base):
    __tablename__ = "conversation_compactions"
    __table_args__ = (
        ForeignKeyConstraint(["workspace_id", "conversation_id", "target_message_id"],
            ["conversation_messages.workspace_id", "conversation_messages.conversation_id", "conversation_messages.id"]),
        ForeignKeyConstraint(["workspace_id", "conversation_id", "first_recent_message_id"],
            ["conversation_messages.workspace_id", "conversation_messages.conversation_id", "conversation_messages.id"]),
    )
    target_message_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    conversation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    owner: Mapped[str] = mapped_column(String(64), nullable=False)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    first_recent_message_id: Mapped[str] = mapped_column(String(36), nullable=False)
    source_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    selection_json: Mapped[str] = mapped_column(Text, nullable=False)
    selection_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                default=lambda: datetime.now(timezone.utc))
