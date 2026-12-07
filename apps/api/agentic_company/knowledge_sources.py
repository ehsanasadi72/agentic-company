"""Versioned text knowledge with workspace and owner checks before every read."""
import hashlib
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import KnowledgeRevisionRow, KnowledgeSourceRow, ManagedArtifactRow, WorkspaceRow
from agentic_company.knowledge_search import KnowledgeSearchError, search_visible_knowledge
from agentic_company.knowledge_index import remove_current_chunks, replace_current_chunks
from agentic_company.managed_artifacts import verified_content, visible_artifact
from agentic_company.artifact_parsers import ArtifactParseError, extract_artifact


class SourceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    title: str = Field(min_length=1, max_length=120)
    content: str = Field(min_length=1, max_length=60000)
    format: Literal["text", "markdown"] = "text"
    visibility: Literal["private", "workspace"] = "private"

    @field_validator("title", "content")
    @classmethod
    def valid_source_text(cls, value: str) -> str:
        return valid_text(value)


class RevisionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    expected_version: int = Field(ge=1)
    content: str = Field(min_length=1, max_length=60000)

    @field_validator("content")
    @classmethod
    def valid_revision_text(cls, value: str) -> str:
        return valid_text(value)


class ArtifactImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    artifact_id: UUID
    title: str = Field(min_length=1, max_length=120)

    @field_validator("title")
    @classmethod
    def valid_title(cls, value: str) -> str:
        return valid_text(value)


def _digest(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def append_revision(session: Session, source: KnowledgeSourceRow, content: str, request_key: str,
                    *, artifact_id: str | None = None, parser_version: str | None = None) -> KnowledgeRevisionRow:
    revision = KnowledgeRevisionRow(workspace_id=source.workspace_id, source_id=source.id,
        request_key=request_key, revision=source.current_revision + 1, content_sha256=_digest(content),
        content=content, artifact_id=artifact_id, parser_version=parser_version)
    source.current_revision = revision.revision
    source.version += 1
    session.add(revision)
    replace_current_chunks(session, source, revision)
    return revision


def persist_artifact_source(session: Session, artifact: ManagedArtifactRow, actor: str,
                            key: str, title: str, content: str, parser_version: str) -> KnowledgeSourceRow:
    source_format = "markdown" if artifact.media_type == "text/markdown" else "text"
    digest = _digest(content)
    source = session.scalar(select(KnowledgeSourceRow).where(
        KnowledgeSourceRow.workspace_id == artifact.workspace_id,
        KnowledgeSourceRow.owner_principal_id == actor, KnowledgeSourceRow.request_key == key))
    if source:
        first = session.scalar(select(KnowledgeRevisionRow).where(
            KnowledgeRevisionRow.workspace_id == artifact.workspace_id,
            KnowledgeRevisionRow.source_id == source.id, KnowledgeRevisionRow.revision == 1))
        if (not first or source.title != title or source.format != source_format or
                source.visibility != artifact.visibility or first.artifact_id != artifact.id or
                first.content_sha256 != digest or first.parser_version != parser_version):
            raise HTTPException(409, "Request ID already used for another source")
        return source
    source = KnowledgeSourceRow(workspace_id=artifact.workspace_id, owner_principal_id=actor,
        request_key=key, title=title, format=source_format, visibility=artifact.visibility,
        status="active", current_revision=1, version=1)
    session.add(source)
    session.flush()
    first = KnowledgeRevisionRow(workspace_id=artifact.workspace_id, source_id=source.id,
        request_key=key, revision=1, content_sha256=digest, content=content,
        artifact_id=artifact.id, parser_version=parser_version)
    session.add(first)
    replace_current_chunks(session, source, first)
    return source


def _source_view(source: KnowledgeSourceRow, actor: str, revision: KnowledgeRevisionRow | None = None) -> dict:
    result = {"id": source.id, "workspace_id": source.workspace_id, "title": source.title,
              "format": source.format, "visibility": source.visibility, "status": source.status,
              "version": source.version, "current_revision": source.current_revision,
              "created_at": source.created_at,
              "owner_is_current_user": source.owner_principal_id == actor}
    if revision:
        result["content_revision"] = revision.revision
        result["content"] = revision.content
        result["content_sha256"] = revision.content_sha256
        result["artifact_id"] = revision.artifact_id
        result["parser_version"] = revision.parser_version
    return result


def register_knowledge_source_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/knowledge/sources"

    @app.get("/api/workspaces/{workspace_id}/knowledge/search")
    def search_sources(workspace_id: str, request: Request,
                       q: str = Query(min_length=1, max_length=120),
                       limit: int = Query(default=20, ge=1, le=20), workspace_only: bool = False):
        actor = principal(request)
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            try:
                hits = search_visible_knowledge(session, workspace_id, actor, q, limit=limit,
                                                workspace_only=workspace_only)
            except KnowledgeSearchError as error:
                if error.code in {"SEARCH_INDEX_REQUIRED", "SEARCH_CORPUS_INVALID"}:
                    raise HTTPException(503, "Knowledge search unavailable") from None
                raise HTTPException(422, "Invalid search query") from None
            return {"items": [hit.view() for hit in hits]}

    def visible(session, workspace_id: str, source_id: str, actor: str, *, owner_only: bool = False):
        source = session.get(KnowledgeSourceRow, source_id)
        if (not source or source.workspace_id != workspace_id or source.status != "active" or
                (source.owner_principal_id != actor and (owner_only or source.visibility != "workspace"))):
            raise HTTPException(404, "Knowledge source not found")
        return source

    def revision(session, source: KnowledgeSourceRow, number: int):
        row = session.scalar(select(KnowledgeRevisionRow).where(
            KnowledgeRevisionRow.workspace_id == source.workspace_id,
            KnowledgeRevisionRow.source_id == source.id,
            KnowledgeRevisionRow.revision == number))
        if not row:
            raise HTTPException(404, "Knowledge revision not found")
        return row

    @app.get(base)
    def list_sources(workspace_id: str, request: Request,
                     after: str | None = Query(default=None, max_length=36),
                     limit: int = Query(default=50, ge=1, le=100)):
        actor = principal(request)
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            query = select(KnowledgeSourceRow).where(KnowledgeSourceRow.workspace_id == workspace_id,
                KnowledgeSourceRow.status == "active",
                or_(KnowledgeSourceRow.owner_principal_id == actor, KnowledgeSourceRow.visibility == "workspace"))
            if after:
                try:
                    query = query.where(KnowledgeSourceRow.id > str(UUID(after)))
                except ValueError:
                    raise HTTPException(422, "Invalid cursor") from None
            rows = list(session.scalars(query.order_by(KnowledgeSourceRow.id).limit(limit + 1)))
            return {"items": [_source_view(row, actor) for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].id if len(rows) > limit else None}

    @app.post(base, status_code=201)
    def create_source(workspace_id: str, request: Request, payload: SourceCreate):
        actor = principal(request)
        key = str(payload.request_id)
        with factory() as session:
            from agentic_company.config_repository import write_actor
            actor = write_actor(session, request, workspace_id, "edit")
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            def existing():
                source = session.scalar(select(KnowledgeSourceRow).where(
                    KnowledgeSourceRow.workspace_id == workspace_id,
                    KnowledgeSourceRow.owner_principal_id == actor,
                    KnowledgeSourceRow.request_key == key))
                if not source:
                    return None
                first = revision(session, source, 1)
                if (source.title != payload.title or source.format != payload.format or
                        source.visibility != payload.visibility or first.content != payload.content):
                    raise HTTPException(409, "Request ID already used for another source")
                return _source_view(source, actor)
            previous = existing()
            if previous:
                return previous
            source = KnowledgeSourceRow(workspace_id=workspace_id, owner_principal_id=actor,
                request_key=key, title=payload.title, format=payload.format,
                visibility=payload.visibility, status="active", current_revision=1, version=1)
            try:
                session.add(source)
                session.flush()
                first = KnowledgeRevisionRow(workspace_id=workspace_id, source_id=source.id,
                    request_key=key, revision=1, content_sha256=_digest(payload.content),
                    content=payload.content)
                session.add(first)
                replace_current_chunks(session, source, first)
                session.commit()
            except IntegrityError:
                session.rollback()
                actor = write_actor(session, request, workspace_id, "edit")
                previous = existing()
                if previous:
                    return previous
                raise HTTPException(409, "Concurrent source creation") from None
            return _source_view(source, actor)

    @app.post(base + "/from-artifact", status_code=201)
    def import_artifact(workspace_id: str, request: Request, payload: ArtifactImport):
        actor = principal(request)
        key = str(payload.request_id)
        with factory() as session:
            from agentic_company.config_repository import write_actor
            actor = write_actor(session, request, workspace_id, "edit")
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            artifact = visible_artifact(session, workspace_id, str(payload.artifact_id), actor,
                                        owner_only=True, lock=True)
            try:
                content, parser_version = extract_artifact(verified_content(artifact), artifact.media_type)
            except ArtifactParseError as error:
                raise HTTPException(422, str(error)) from None
            if not 1 <= len(content) <= 60000:
                raise HTTPException(422, "Artifact text exceeds knowledge source limit")
            try:
                row = persist_artifact_source(session, artifact, actor, key, payload.title, content, parser_version)
                session.commit()
            except IntegrityError:
                session.rollback()
                actor = write_actor(session, request, workspace_id, "edit")
                artifact = visible_artifact(session, workspace_id, str(payload.artifact_id), actor,
                                            owner_only=True, lock=True)
                try:
                    row = persist_artifact_source(session, artifact, actor, key, payload.title, content, parser_version)
                    session.commit()
                except IntegrityError:
                    raise HTTPException(409, "Concurrent knowledge import") from None
            return _source_view(row, actor)

    @app.get(base + "/{source_id}")
    def read_source(workspace_id: str, source_id: str, request: Request):
        with factory() as session:
            source = visible(session, workspace_id, source_id, principal(request))
            return _source_view(source, principal(request), revision(session, source, source.current_revision))

    @app.get(base + "/{source_id}/revisions/{number}")
    def read_revision(workspace_id: str, source_id: str, number: int, request: Request):
        with factory() as session:
            source = visible(session, workspace_id, source_id, principal(request))
            return _source_view(source, principal(request), revision(session, source, number))

    @app.post(base + "/{source_id}/revisions", status_code=201)
    def add_revision(workspace_id: str, source_id: str, request: Request, payload: RevisionCreate):
        actor = principal(request)
        key = str(payload.request_id)
        with factory() as session:
            from agentic_company.config_repository import write_actor
            actor = write_actor(session, request, workspace_id, "edit")
            source = session.scalar(select(KnowledgeSourceRow).where(KnowledgeSourceRow.id == source_id,
                KnowledgeSourceRow.workspace_id == workspace_id).with_for_update())
            if not source or source.status != "active" or source.owner_principal_id != actor:
                raise HTTPException(404, "Knowledge source not found")
            previous = session.scalar(select(KnowledgeRevisionRow).where(
                KnowledgeRevisionRow.source_id == source_id, KnowledgeRevisionRow.request_key == key))
            if previous:
                if previous.content != payload.content:
                    raise HTTPException(409, "Request ID already used for another revision")
                return _source_view(source, actor, previous)
            if source.version != payload.expected_version:
                raise HTTPException(409, "Knowledge source changed")
            row = append_revision(session, source, payload.content, key)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent knowledge revision") from None
            return _source_view(source, actor, row)

    @app.delete(base + "/{source_id}", status_code=204)
    def revoke_source(workspace_id: str, source_id: str, request: Request,
                      expected_version: int = Query(ge=1)):
        actor = principal(request)
        with factory() as session:
            from agentic_company.config_repository import write_actor
            actor = write_actor(session, request, workspace_id, "edit", active=False)
            source = session.scalar(select(KnowledgeSourceRow).where(KnowledgeSourceRow.id == source_id,
                KnowledgeSourceRow.workspace_id == workspace_id).with_for_update())
            if not source or source.owner_principal_id != actor:
                raise HTTPException(404, "Knowledge source not found")
            if source.status == "revoked" and source.version == expected_version + 1:
                return
            if source.status != "active" or source.version != expected_version:
                raise HTTPException(409, "Knowledge source changed")
            source.status = "revoked"
            source.version += 1
            remove_current_chunks(session, source)
            session.commit()
