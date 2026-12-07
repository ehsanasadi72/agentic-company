"""Bounded uploads with an immutable manifest and scoped download."""
import hashlib
from urllib.parse import quote
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal, valid_text
from agentic_company.db import KnowledgeRevisionRow, KnowledgeSourceRow, ManagedArtifactRow, WorkspaceRow
from agentic_company.knowledge_index import remove_current_chunks

MAX_ARTIFACT_BYTES = 256 * 1024
MAX_IMAGE_BYTES = 2 * 1024 * 1024
TEXT_MEDIA_TYPES = {"text/plain", "text/markdown", "text/csv", "text/html", "application/pdf"}
IMAGE_MEDIA_TYPES = {"image/png", "image/jpeg", "image/webp"}
MEDIA_TYPES = TEXT_MEDIA_TYPES | IMAGE_MEDIA_TYPES


def upload_limit(media_type: str) -> int:
    return MAX_IMAGE_BYTES if media_type in IMAGE_MEDIA_TYPES else MAX_ARTIFACT_BYTES


def matches_image(data: bytearray, filename: str, media_type: str) -> bool:
    extension = filename.lower().rsplit(".", 1)[-1]
    if media_type == "image/png":
        return extension == "png" and data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    if media_type == "image/jpeg":
        return extension in {"jpg", "jpeg"} and data.startswith(b"\xff\xd8\xff")
    return (extension == "webp" and data.startswith(b"RIFF") and len(data) >= 16
            and data[8:12] == b"WEBP" and data[12:16] in (b"VP8 ", b"VP8L", b"VP8X"))


def artifact_view(row: ManagedArtifactRow, actor: str) -> dict:
    return {"id": row.id, "workspace_id": row.workspace_id, "filename": row.filename,
            "media_type": row.media_type, "visibility": row.visibility, "status": row.status,
            "size_bytes": row.size_bytes, "sha256": row.sha256,
            "owner_is_current_user": row.owner_principal_id == actor,
            "created_at": row.created_at}


def visible_artifact(session, workspace_id: str, artifact_id: str, actor: str, *, owner_only=False, lock=False):
    row = (session.scalar(select(ManagedArtifactRow).where(
        ManagedArtifactRow.id == artifact_id, ManagedArtifactRow.workspace_id == workspace_id).with_for_update())
        if lock else session.get(ManagedArtifactRow, artifact_id))
    if (not row or row.workspace_id != workspace_id or row.status != "active" or
            (row.owner_principal_id != actor and (owner_only or row.visibility != "workspace"))):
        raise HTTPException(404, "Artifact not found")
    return row


def verified_content(row: ManagedArtifactRow) -> bytes:
    if (row.size_bytes != len(row.content) or len(row.content) > upload_limit(row.media_type) or
            hashlib.sha256(row.content).hexdigest() != row.sha256):
        raise HTTPException(503, "Artifact integrity check failed")
    return row.content


def register_managed_artifact_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/artifacts"

    @app.post(base, status_code=201)
    async def upload_artifact(workspace_id: str, request: Request,
                              request_id: UUID, filename: str = Query(min_length=1, max_length=120),
                              visibility: str = Query(default="private", pattern="^(private|workspace)$"),
                              confirm_workspace_visibility: bool = False):
        actor = principal(request)
        media_type = request.headers.get("content-type", "").split(";", 1)[0].lower().strip()
        if media_type not in MEDIA_TYPES:
            raise HTTPException(415, "Unsupported managed file type")
        if (filename in {".", ".."} or filename != filename.strip() or
                any(character in filename for character in "/\\\r\n\x00") or
                any(ord(character) < 32 for character in filename)):
            raise HTTPException(422, "Invalid filename")
        if visibility == "workspace" and not confirm_workspace_visibility:
            raise HTTPException(422, "Workspace visibility requires confirmation")
        limit = upload_limit(media_type)
        if request.headers.get("content-length", "").isdigit() and int(request.headers["content-length"]) > limit:
            raise HTTPException(413, "Artifact too large")
        data = bytearray()
        async for chunk in request.stream():
            data.extend(chunk)
            if len(data) > limit:
                raise HTTPException(413, "Artifact too large")
        if not data:
            raise HTTPException(422, "Empty artifact")
        if media_type in IMAGE_MEDIA_TYPES:
            if not matches_image(data, filename, media_type):
                raise HTTPException(422, "Image content does not match the file type")
        elif media_type == "application/pdf":
            if not data.startswith(b"%PDF-") or not filename.lower().endswith(".pdf"):
                raise HTTPException(422, "Expected a PDF file")
        else:
            try:
                valid_text(bytes(data).decode("utf-8"))
            except (ValueError, UnicodeError):
                raise HTTPException(422, "Expected valid UTF-8 text without NUL") from None
        digest = hashlib.sha256(data).hexdigest()
        key = str(request_id)
        with factory() as session:
            from agentic_company.config_repository import write_actor
            actor = write_actor(session, request, workspace_id, "edit")
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            def existing():
                row = session.scalar(select(ManagedArtifactRow).where(
                    ManagedArtifactRow.workspace_id == workspace_id,
                    ManagedArtifactRow.owner_principal_id == actor,
                    ManagedArtifactRow.request_key == key))
                if row and (row.filename != filename or row.media_type != media_type or
                            row.visibility != visibility or row.sha256 != digest or row.size_bytes != len(data)):
                    raise HTTPException(409, "Request ID already used for another artifact")
                return row
            row = existing()
            if row:
                return artifact_view(row, actor)
            row = ManagedArtifactRow(workspace_id=workspace_id, owner_principal_id=actor,
                request_key=key, filename=filename, media_type=media_type, visibility=visibility,
                status="active", size_bytes=len(data), sha256=digest, content=bytes(data))
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                actor = write_actor(session, request, workspace_id, "edit")
                row = existing()
                if not row:
                    raise HTTPException(409, "Concurrent artifact creation") from None
            return artifact_view(row, actor)

    @app.get(base + "/{artifact_id}")
    def get_artifact(workspace_id: str, artifact_id: str, request: Request):
        actor = principal(request)
        with factory() as session:
            artifact = visible_artifact(session, workspace_id, artifact_id, actor)
            from agentic_company.mission_documents import authorize_document_artifact
            authorize_document_artifact(session, artifact, actor)
            return artifact_view(artifact, actor)

    @app.get(base + "/{artifact_id}/content")
    def download_artifact(workspace_id: str, artifact_id: str, request: Request):
        actor = principal(request)
        with factory() as session:
            row = visible_artifact(session, workspace_id, artifact_id, actor)
            from agentic_company.mission_documents import authorize_document_artifact
            authorize_document_artifact(session, row, actor)
            verified_content(row)
            return Response(content=row.content,
                media_type="text/plain; charset=utf-8" if row.media_type.startswith("text/") else "application/octet-stream",
                headers={"Content-Disposition": "attachment; filename*=UTF-8''" + quote(row.filename, safe=""),
                         "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"})

    @app.delete(base + "/{artifact_id}", status_code=204)
    def revoke_artifact(workspace_id: str, artifact_id: UUID, request: Request):
        actor = principal(request)
        with factory.begin() as session:
            from agentic_company.config_repository import write_actor
            actor = write_actor(session, request, workspace_id, "edit", active=False)
            row = session.scalar(select(ManagedArtifactRow).where(
                ManagedArtifactRow.id == str(artifact_id),
                ManagedArtifactRow.workspace_id == workspace_id).with_for_update())
            if not row or row.owner_principal_id != actor:
                raise HTTPException(404, "Artifact not found")
            if row.status == "revoked":
                return
            if row.status != "active":
                raise HTTPException(409, "Artifact cannot be revoked")
            related_ids = select(KnowledgeRevisionRow.source_id).where(
                KnowledgeRevisionRow.workspace_id == workspace_id,
                KnowledgeRevisionRow.artifact_id == row.id).distinct()
            sources = session.scalars(select(KnowledgeSourceRow).where(
                KnowledgeSourceRow.workspace_id == workspace_id,
                KnowledgeSourceRow.id.in_(related_ids)).order_by(KnowledgeSourceRow.id)
                .with_for_update()).all()
            for source in sources:
                if source.status == "active":
                    source.status = "revoked"
                    source.version += 1
                remove_current_chunks(session, source)
            row.status = "revoked"
