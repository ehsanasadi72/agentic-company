"""Durable, cancellable ingestion using the managed-artifact and source contracts."""

import asyncio
from datetime import datetime, timedelta, timezone
import logging
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import Field, model_validator
from sqlalchemy import and_, or_, select, update, func
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from starlette.concurrency import run_in_threadpool

from agentic_company.artifact_parsers import ArtifactParseError, extract_artifact
from agentic_company.conversations import principal
from agentic_company.db import KnowledgeImportRow, KnowledgeSourceRow, ManagedArtifactRow, WorkspaceRow
from agentic_company.knowledge_sources import ArtifactImport, append_revision, persist_artifact_source
from agentic_company.managed_artifacts import TEXT_MEDIA_TYPES, verified_content, visible_artifact
from agentic_company.oidc import SecuritySettings
from agentic_company.security import allowed, principal_id
from agentic_company.security_models import WorkspaceMemberRow

LOG = logging.getLogger(__name__)
MAX_ATTEMPTS = 2
LEASE = timedelta(seconds=40)
BASE = "/api/workspaces/{workspace_id}/knowledge/import-jobs"
ACTIVE_STATES = ("queued", "processing")
MAX_ACTIVE_WORKSPACE = 32
MAX_ACTIVE_OWNER = 8
MAX_ACTIVE_BYTES = 4 * 1024 * 1024


class QueuedArtifactImport(ArtifactImport):
    target_source_id: UUID | None = None
    expected_source_version: int | None = Field(default=None, ge=1, strict=True)

    @model_validator(mode="after")
    def target_pair(self):
        if (self.target_source_id is None) != (self.expected_source_version is None):
            raise ValueError("A replacement requires an exact current source version")
        return self


def _check_import_artifact(artifact):
    maximum = 60_000 if artifact.media_type in {"text/plain", "text/markdown"} else 256 * 1024
    if artifact.media_type not in TEXT_MEDIA_TYPES:
        raise HTTPException(415, "Unsupported knowledge import type")
    if not 0 < artifact.size_bytes <= maximum:
        raise HTTPException(413, "Knowledge import exceeds its type-specific limit")


def _replacement_target(session, wid, actor, target_id, version, title, artifact, *, lock=False):
    if target_id is None:
        return None
    statement = select(KnowledgeSourceRow).where(KnowledgeSourceRow.workspace_id == wid,
        KnowledgeSourceRow.id == target_id, KnowledgeSourceRow.owner_principal_id == actor)
    source = session.scalar(statement.with_for_update() if lock else statement)
    if not source or source.status != "active":
        raise HTTPException(404, "Replacement source unavailable")
    source_format = "markdown" if artifact.media_type == "text/markdown" else "text"
    if (source.version != version or source.title != title or
            source.visibility != artifact.visibility or source.format != source_format):
        raise HTTPException(409, "Replacement source version, format or visibility changed")
    return source


def _lock_queue_workspace(session, wid):
    if session.get_bind().dialect.name == "sqlite":
        session.execute(update(WorkspaceRow).where(WorkspaceRow.id == wid)
                        .values(version=WorkspaceRow.version))
    workspace = session.scalar(select(WorkspaceRow).where(WorkspaceRow.id == wid).with_for_update())
    if not workspace:
        raise HTTPException(404, "Workspace not found")
    if workspace.archived_at is not None:
        raise HTTPException(409, "Workspace archived")
    return workspace


def _check_queue_capacity(session, wid, actor, size):
    scope = (KnowledgeImportRow.workspace_id == wid, KnowledgeImportRow.state.in_(ACTIVE_STATES))
    workspace_count, byte_count = session.execute(select(func.count(KnowledgeImportRow.id),
        func.coalesce(func.sum(ManagedArtifactRow.size_bytes), 0)).select_from(KnowledgeImportRow)
        .join(ManagedArtifactRow, and_(ManagedArtifactRow.id == KnowledgeImportRow.artifact_id,
                                      ManagedArtifactRow.workspace_id == KnowledgeImportRow.workspace_id))
        .where(*scope)).one()
    owner_count = session.scalar(select(func.count()).select_from(KnowledgeImportRow)
        .where(*scope, KnowledgeImportRow.owner_principal_id == actor))
    if (workspace_count >= MAX_ACTIVE_WORKSPACE or owner_count >= MAX_ACTIVE_OWNER or
            byte_count + size > MAX_ACTIVE_BYTES):
        raise HTTPException(429, "Knowledge import queue capacity reached; finish or cancel pending imports")


def _view(job: KnowledgeImportRow) -> dict:
    return {"id": job.id, "title": job.title, "state": job.state,
            "attempts": job.attempts, "source_id": job.source_id,
            "error_code": job.error_code, "created_at": job.created_at,
            "target_source_id": job.target_source_id, "expected_source_version": job.expected_source_version,
            "result_revision": job.result_revision}


def _owner_can_edit(session: Session, settings: SecuritySettings, job: KnowledgeImportRow) -> bool:
    workspace = session.get(WorkspaceRow, job.workspace_id, populate_existing=True)
    if not workspace or workspace.archived_at is not None:
        return False
    if settings.mode == "local":
        return job.owner_principal_id == "local-operator"
    if any(principal_id(settings.issuer, subject) == job.owner_principal_id
           for subject in settings.admin_subjects):
        return allowed("admin", "POST", BASE)
    role = session.scalar(select(WorkspaceMemberRow.role).where(
        WorkspaceMemberRow.workspace_id == job.workspace_id,
        WorkspaceMemberRow.principal_id == job.owner_principal_id).with_for_update())
    return allowed(role, "POST", BASE)


def _set_failed(job: KnowledgeImportRow, code: str) -> None:
    job.state = "failed"
    job.error_code = code
    job.claim_token = None
    job.lease_until = None


def _claim(factory: sessionmaker, settings: SecuritySettings) -> tuple[str, str, bytes, str] | None:
    now = datetime.now(timezone.utc)
    lease_expired = and_(KnowledgeImportRow.state == "processing",
                         or_(KnowledgeImportRow.lease_until <= now, KnowledgeImportRow.lease_until.is_(None)))
    can_claim = or_(KnowledgeImportRow.state == "queued", lease_expired)
    with factory.begin() as session:
        job = session.scalar(select(KnowledgeImportRow).where(can_claim)
            .order_by(KnowledgeImportRow.created_at, KnowledgeImportRow.id)
            .limit(1).with_for_update(skip_locked=True))
        if job is None:
            return None
        token = str(uuid4())
        exhausted = job.attempts >= MAX_ATTEMPTS
        changes = ({"state": "failed", "error_code": "IMPORT_INTERRUPTED", "claim_token": None, "lease_until": None}
                   if exhausted else {"state": "processing", "error_code": None, "attempts": job.attempts + 1,
                                      "claim_token": token, "lease_until": now + LEASE})
        changed = session.execute(update(KnowledgeImportRow).where(
            KnowledgeImportRow.id == job.id, KnowledgeImportRow.attempts == job.attempts,
            KnowledgeImportRow.claim_token == job.claim_token, can_claim
        ).values(**changes).execution_options(synchronize_session=False))
        if changed.rowcount != 1 or exhausted:
            return None
        session.refresh(job)
        if not _owner_can_edit(session, settings, job):
            _set_failed(job, "IMPORT_ACCESS_CHANGED")
            return None
        try:
            artifact = visible_artifact(session, job.workspace_id, job.artifact_id,
                                        job.owner_principal_id, owner_only=True)
            if artifact.sha256 != job.artifact_sha256:
                raise HTTPException(409, "Artifact changed")
            _check_import_artifact(artifact)
            _replacement_target(session, job.workspace_id, job.owner_principal_id, job.target_source_id,
                                job.expected_source_version, job.title, artifact)
            return job.id, token, verified_content(artifact), artifact.media_type
        except HTTPException:
            _set_failed(job, "IMPORT_SOURCE_UNAVAILABLE")
            return None


def _finish(factory: sessionmaker, settings: SecuritySettings, job_id: str, token: str,
            parsed: tuple[str, str] | None, error_code: str | None) -> None:
    # Resolve the immutable Workspace identity in a separate read transaction.
    # Publication must lock Workspace before the job, backing artifact and
    # source. Taking the source first can deadlock with contract approval's
    # Workspace lock and the revision/index foreign-key checks.
    with factory() as lookup:
        wid = lookup.scalar(select(KnowledgeImportRow.workspace_id).where(
            KnowledgeImportRow.id == job_id, KnowledgeImportRow.claim_token == token,
            KnowledgeImportRow.state == "processing"))
    if wid is None:
        return
    from agentic_company.workspace_invitations import lock_membership_workspace
    with factory.begin() as session:
        lock_membership_workspace(session, wid, active=False)
        # Re-evaluate the lease after obtaining the Workspace lock.
        fence = (KnowledgeImportRow.workspace_id == wid, KnowledgeImportRow.id == job_id,
                 KnowledgeImportRow.claim_token == token, KnowledgeImportRow.state == "processing",
                 KnowledgeImportRow.lease_until > datetime.now(timezone.utc))
        job = session.scalar(select(KnowledgeImportRow).where(*fence).with_for_update()
                             .execution_options(populate_existing=True))
        if job is None:
            return
        if session.get_bind().dialect.name == "sqlite":
            locked = session.execute(update(KnowledgeImportRow).where(*fence)
                                     .values(attempts=KnowledgeImportRow.attempts)
                                     .execution_options(synchronize_session=False))
            if locked.rowcount != 1:
                return
        if parsed is None:
            _set_failed(job, error_code or "IMPORT_PARSE_FAILED")
            return
        if not _owner_can_edit(session, settings, job):
            _set_failed(job, "IMPORT_ACCESS_CHANGED")
            return
        try:
            artifact = visible_artifact(session, job.workspace_id, job.artifact_id,
                                        job.owner_principal_id, owner_only=True, lock=True)
            if artifact.sha256 != job.artifact_sha256:
                raise HTTPException(409, "Artifact changed")
            _check_import_artifact(artifact)
            verified_content(artifact)
        except HTTPException:
            _set_failed(job, "IMPORT_SOURCE_UNAVAILABLE")
            return
        try:
            with session.begin_nested():
                target = _replacement_target(session, job.workspace_id, job.owner_principal_id,
                    job.target_source_id, job.expected_source_version, job.title, artifact, lock=True)
                if target is not None:
                    # Revision, index and terminal job state commit together.
                    revision = append_revision(session, target, parsed[0], job.request_key,
                                               artifact_id=artifact.id, parser_version=parsed[1])
                    source = target
                    result_revision = revision.revision
                else:
                    source = persist_artifact_source(session, artifact, job.owner_principal_id,
                                                    job.request_key, job.title, *parsed)
                    result_revision = 1
                if source.status != "active":
                    raise HTTPException(409, "Source was revoked")
                session.flush()
        except (IntegrityError, HTTPException):
            _set_failed(job, "IMPORT_SOURCE_CONFLICT")
            return
        job.source_id = source.id
        job.result_revision = result_revision
        job.state = "completed"
        job.claim_token = None
        job.lease_until = None


def process_one_import(factory: sessionmaker, settings: SecuritySettings) -> bool:
    claimed = _claim(factory, settings)
    if claimed is None:
        return False
    job_id, token, content, media_type = claimed
    try:
        parsed = extract_artifact(content, media_type)
    except ArtifactParseError:
        _finish(factory, settings, job_id, token, None, "IMPORT_PARSE_FAILED")
    else:
        _finish(factory, settings, job_id, token, parsed, None)
    return True


async def run_knowledge_imports(factory: sessionmaker, settings: SecuritySettings, stop: asyncio.Event):
    """Run one bounded import at a time in the API process that owns the data."""
    while not stop.is_set():
        try:
            if await run_in_threadpool(process_one_import, factory, settings):
                continue
        except SQLAlchemyError:
            LOG.warning("Knowledge import queue unavailable")
        try:
            await asyncio.wait_for(stop.wait(), timeout=2)
        except TimeoutError:
            continue


def register_knowledge_import_routes(app: FastAPI, factory: sessionmaker):
    @app.get(BASE)
    def list_jobs(workspace_id: str, request: Request):
        with factory() as session:
            if session.get(WorkspaceRow, workspace_id) is None:
                raise HTTPException(404, "Workspace not found")
            rows = session.scalars(select(KnowledgeImportRow).where(
                KnowledgeImportRow.workspace_id == workspace_id,
                KnowledgeImportRow.owner_principal_id == principal(request))
                .order_by(KnowledgeImportRow.created_at.desc(), KnowledgeImportRow.id.desc()).limit(20))
            return {"items": [_view(row) for row in rows]}

    @app.post(BASE, status_code=202)
    def queue_job(workspace_id: str, request: Request, payload: QueuedArtifactImport):
        actor = principal(request)
        key = str(payload.request_id)
        target_id = str(payload.target_source_id) if payload.target_source_id else None
        with factory() as session:
            _lock_queue_workspace(session, workspace_id)

            def previous():
                job = session.scalar(select(KnowledgeImportRow).where(
                    KnowledgeImportRow.workspace_id == workspace_id, KnowledgeImportRow.owner_principal_id == actor,
                    KnowledgeImportRow.request_key == key))
                if job is not None and (job.artifact_id != str(payload.artifact_id) or job.title != payload.title or
                        job.target_source_id != target_id or job.expected_source_version != payload.expected_source_version):
                    raise HTTPException(409, "Request ID already used for another import")
                return job

            job = previous()
            if job is not None:
                return _view(job)
            artifact = visible_artifact(session, workspace_id, str(payload.artifact_id), actor, owner_only=True)
            _check_import_artifact(artifact)
            _replacement_target(session, workspace_id, actor, target_id, payload.expected_source_version,
                                payload.title, artifact)
            _check_queue_capacity(session, workspace_id, actor, artifact.size_bytes)
            job = KnowledgeImportRow(workspace_id=workspace_id, owner_principal_id=actor,
                request_key=key, artifact_id=artifact.id, artifact_sha256=artifact.sha256,
                title=payload.title, state="queued", target_source_id=target_id,
                expected_source_version=payload.expected_source_version)
            session.add(job)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                job = previous()
                if job is None:
                    raise HTTPException(409, "Concurrent import request") from None
            return _view(job)

    @app.post(BASE + "/{job_id}/cancel")
    def cancel_job(workspace_id: str, job_id: UUID, request: Request):
        actor = principal(request)
        with factory.begin() as session:
            scope = (KnowledgeImportRow.workspace_id == workspace_id, KnowledgeImportRow.id == str(job_id),
                     KnowledgeImportRow.owner_principal_id == actor)
            session.execute(update(KnowledgeImportRow).where(*scope,
                KnowledgeImportRow.state.in_(["queued", "processing"])
            ).values(state="cancelled", error_code=None, lease_until=None, claim_token=None))
            job = session.scalar(select(KnowledgeImportRow).where(*scope))
            if job is None:
                raise HTTPException(404, "Import not found")
            if job.state != "cancelled":
                raise HTTPException(409, "This import is already finished")
            return _view(job)
