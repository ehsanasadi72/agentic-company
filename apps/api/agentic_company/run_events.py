"""Immutable, transaction-bound state transitions for new model Runs."""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, Session, mapped_column

from agentic_company.db import Base


class ModelRunStateEventRow(Base):
    __tablename__ = 'model_run_state_events'
    __table_args__ = (
        UniqueConstraint('run_id', 'run_version', name='uq_run_state_event_version'),
        ForeignKeyConstraint(['workspace_id', 'run_id'],
                             ['model_runs.workspace_id', 'model_runs.id'],
                             name='fk_run_state_event_scope'),
        CheckConstraint('run_version >= 1', name='ck_run_state_event_version'),
        CheckConstraint("state IN ('queued','dispatching','completed','unknown','cancelled','paused')",
                        name='ck_run_state_event_state'),
        Index('ix_run_state_events_scope_cursor', 'workspace_id', 'run_id', 'id'),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    run_version: Mapped[int] = mapped_column(Integer, nullable=False)
    state: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(String(64), nullable=False, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))


def record_run_state(session: Session, workspace_id: str, run_id: str,
                     version: int, state: str, reason: str = '') -> None:
    if state not in {'queued', 'dispatching', 'completed', 'unknown', 'cancelled', 'paused'} or version < 1:
        raise ValueError('Invalid run event transition')
    if not reason.isascii() or len(reason) > 64 or any(not (char.isupper() or char.isdigit() or char == '_') for char in reason):
        raise ValueError('Invalid run event reason')
    session.add(ModelRunStateEventRow(workspace_id=workspace_id, run_id=run_id,
                                      run_version=version, state=state, reason=reason))
