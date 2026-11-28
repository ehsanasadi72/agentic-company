"""Business-state contracts for managed Git jobs; no secrets or filesystem access."""

import json
import re
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from agentic_company.db import GitWorktreeRow, RepositoryCheckoutRow, RepositorySourceRow, WorkspaceRow

TASK_KEY = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{1,63}$")
PROFILE_KEY = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")
MAX_MANUAL_ATTEMPTS = 3


class CheckoutCreate(BaseModel):
    credential_profile: str | None = Field(default=None, max_length=64)


class CheckoutRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    workspace_id: str
    source_id: str
    credential_profile: str | None
    state: str
    attempts: int
    error_code: str | None
    revision_sha: str | None
    stack: dict | None

    @classmethod
    def from_row(cls, row: RepositoryCheckoutRow):
        return cls(id=row.id, workspace_id=row.workspace_id, source_id=row.source_id,
                   credential_profile=row.credential_profile, state=row.state, attempts=row.attempts,
                   error_code=row.error_code, revision_sha=row.revision_sha,
                   stack=json.loads(row.stack_json) if row.stack_json else None)


class WorktreeCreate(BaseModel):
    task_label: str = Field(min_length=2, max_length=64)


class WorktreeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    workspace_id: str
    checkout_id: str
    task_label: str
    branch: str
    state: str
    attempts: int
    error_code: str | None
    revision_sha: str | None


def require_workspace(session: Session, workspace_id: str) -> None:
    if session.get(WorkspaceRow, workspace_id) is None:
        raise HTTPException(status_code=404, detail="Workspace not found")


def require_checkout(session: Session, workspace_id: str, checkout_id: str) -> RepositoryCheckoutRow:
    checkout = session.get(RepositoryCheckoutRow, checkout_id)
    if checkout is None or checkout.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Checkout not found")
    return checkout


def create_checkout(session: Session, workspace_id: str, source_id: str, payload: CheckoutCreate):
    source = session.get(RepositorySourceRow, source_id)
    if source is None or source.workspace_id != workspace_id:
        raise HTTPException(status_code=404, detail="Repository source not found")
    if payload.credential_profile and not PROFILE_KEY.fullmatch(payload.credential_profile):
        raise HTTPException(status_code=422, detail="Invalid credential profile reference")
    existing = session.scalar(select(RepositoryCheckoutRow).where(RepositoryCheckoutRow.source_id == source_id))
    if existing:
        if existing.credential_profile != payload.credential_profile:
            raise HTTPException(status_code=409, detail="Checkout already exists; retry with an updated profile after failure")
        return existing
    row = RepositoryCheckoutRow(id=str(uuid4()), workspace_id=workspace_id, source_id=source_id,
                                credential_profile=payload.credential_profile, state="queued", attempts=0)
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return session.scalar(select(RepositoryCheckoutRow).where(RepositoryCheckoutRow.source_id == source_id))
    session.refresh(row)
    return row


def retry_checkout(session: Session, checkout: RepositoryCheckoutRow, payload: CheckoutCreate):
    if checkout.state != "failed":
        raise HTTPException(status_code=409, detail="Only failed checkouts can be retried")
    if checkout.attempts >= MAX_MANUAL_ATTEMPTS:
        raise HTTPException(status_code=409, detail="Checkout retry limit reached")
    if payload.credential_profile and not PROFILE_KEY.fullmatch(payload.credential_profile):
        raise HTTPException(status_code=422, detail="Invalid credential profile reference")
    checkout.credential_profile = payload.credential_profile
    checkout.state = "queued"
    checkout.error_code = None
    checkout.updated_at = datetime.now(timezone.utc)
    session.commit()
    session.refresh(checkout)
    return checkout


def create_worktree(session: Session, checkout: RepositoryCheckoutRow, payload: WorktreeCreate):
    if checkout.state != "ready":
        raise HTTPException(status_code=409, detail="Checkout must be ready before creating a task worktree")
    if not TASK_KEY.fullmatch(payload.task_label):
        raise HTTPException(status_code=422, detail="Use letters, digits, dash or underscore for task label")
    existing = session.scalar(select(GitWorktreeRow).where(GitWorktreeRow.checkout_id == checkout.id,
                                                         GitWorktreeRow.task_label == payload.task_label))
    if existing:
        return existing
    id = str(uuid4())
    row = GitWorktreeRow(id=id, workspace_id=checkout.workspace_id, checkout_id=checkout.id,
                         task_label=payload.task_label, branch=f"agentic_company/work-{id[:12]}", state="queued", attempts=0)
    session.add(row)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        return session.scalar(select(GitWorktreeRow).where(GitWorktreeRow.checkout_id == checkout.id,
                                                           GitWorktreeRow.task_label == payload.task_label))
    session.refresh(row)
    return row


def retry_worktree(session: Session, row: GitWorktreeRow):
    if row.state != "failed" or row.attempts >= MAX_MANUAL_ATTEMPTS:
        raise HTTPException(status_code=409, detail="Worktree is not retryable")
    row.error_code = None
    row.state = "queued"
    row.updated_at = datetime.now(timezone.utc)
    session.commit()
    session.refresh(row)
    return row
