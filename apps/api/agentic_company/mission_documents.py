"""Immutable native document outputs and exact-revision human review."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, mapped_column, sessionmaker

from agentic_company.db import (
    AssistantActionReceiptRow, Base, ConversationRow, ConversationTurnRow,
    ManagedArtifactRow, MissionApprovalRow, MissionRow, MissionTaskRow, ModelBudgetReservationRow,
    ModelRunRow, ProjectMissionLinkRow, ProjectRow, ProjectTaskLinkRow,
)
from agentic_company.security_models import WorkspaceMemberRow
from agentic_company.conversations import principal, valid_text
from agentic_company.managed_artifacts import verified_content, visible_artifact
from agentic_company.project_scope import ProjectScopeError, require_project_member


MAX_DOCUMENT_BYTES = 256 * 1024
MAX_SOURCE_REFS_BYTES = 48 * 1024


class MissionDocumentOutputRow(Base):
    __tablename__ = "mission_document_outputs"
    __table_args__ = (
        UniqueConstraint("workspace_id", "id", name="uq_document_output_scope_id"),
        UniqueConstraint("workspace_id", "request_key", name="uq_document_output_request"),
        ForeignKeyConstraint(["workspace_id", "mission_id"],
                             ["missions.workspace_id", "missions.id"],
                             name="fk_document_output_mission"),
        ForeignKeyConstraint(["workspace_id", "mission_id", "task_id"],
                             ["mission_tasks.workspace_id", "mission_tasks.mission_id",
                              "mission_tasks.id"], name="fk_document_output_task"),
        ForeignKeyConstraint(["workspace_id", "conversation_id"],
                             ["conversations.workspace_id", "conversations.id"],
                             name="fk_document_output_conversation"),
        ForeignKeyConstraint(["workspace_id", "turn_id"],
                             ["conversation_turns.workspace_id", "conversation_turns.id"],
                             name="fk_document_output_turn"),
        ForeignKeyConstraint(["workspace_id", "run_id"],
                             ["model_runs.workspace_id", "model_runs.id"],
                             name="fk_document_output_run"),
        ForeignKeyConstraint(["workspace_id", "artifact_id"],
                             ["managed_artifacts.workspace_id", "managed_artifacts.id"],
                             name="fk_document_output_artifact"),
        CheckConstraint("revision >= 1 AND review_version >= 0 AND size_bytes > 0",
                        name="ck_document_output_counters"),
        CheckConstraint("media_type IN ('text/markdown','text/plain')",
                        name="ck_document_output_media_type"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    mission_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    task_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    task_plan_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    conversation_id: Mapped[str] = mapped_column(String(36), nullable=False)
    turn_id: Mapped[str] = mapped_column(String(36), nullable=False)
    run_id: Mapped[str] = mapped_column(String(36), nullable=False)
    artifact_id: Mapped[str] = mapped_column(String(36), nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    revision: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    filename: Mapped[str] = mapped_column(String(120), nullable=False)
    media_type: Mapped[str] = mapped_column(String(64), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    source_refs_json: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[str] = mapped_column(String(64), nullable=False)
    review_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))


class MissionDocumentReviewRow(Base):
    __tablename__ = "mission_document_reviews"
    __table_args__ = (
        UniqueConstraint("workspace_id", "output_id", "review_version",
                         name="uq_document_review_version"),
        UniqueConstraint("workspace_id", "request_key", name="uq_document_review_request"),
        ForeignKeyConstraint(["workspace_id", "output_id"],
                             ["mission_document_outputs.workspace_id",
                              "mission_document_outputs.id"],
                             name="fk_document_review_output"),
        CheckConstraint("review_version >= 1 AND expected_revision >= 1",
                        name="ck_document_review_counters"),
        CheckConstraint("decision IN ('accepted','request_changes','rejected')",
                        name="ck_document_review_decision"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    output_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    review_version: Mapped[int] = mapped_column(Integer, nullable=False)
    request_key: Mapped[str] = mapped_column(String(36), nullable=False)
    expected_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    artifact_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    reviewer: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(24), nullable=False)
    feedback: Mapped[str] = mapped_column(String(1800), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                 default=lambda: datetime.now(timezone.utc))


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    turn_id: UUID
    expected_response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    task_id: UUID | None = None
    title: str = Field(min_length=1, max_length=160)
    filename: str = Field(min_length=1, max_length=120)
    format: str = Field(default="markdown", pattern=r"^(markdown|text)$")
    visibility: str = Field(default="private", pattern=r"^(private|workspace)$")
    confirm_workspace_visibility: bool = False


class DocumentReview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    expected_revision: int = Field(ge=1)
    expected_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    expected_review_version: int = Field(ge=0)
    decision: str = Field(pattern=r"^(accepted|request_changes|rejected)$")
    feedback: str = Field(default="", max_length=1800)


def _hash(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _project_ids(session, output: MissionDocumentOutputRow) -> set[str]:
    ids = set(session.scalars(select(ProjectMissionLinkRow.project_id).where(
        ProjectMissionLinkRow.workspace_id == output.workspace_id,
        ProjectMissionLinkRow.mission_id == output.mission_id,
    )).all())
    if output.task_id:
        ids.update(session.scalars(select(ProjectTaskLinkRow.project_id).where(
            ProjectTaskLinkRow.workspace_id == output.workspace_id,
            ProjectTaskLinkRow.task_id == output.task_id,
        )).all())
    return ids


def _require_project_access(session, output: MissionDocumentOutputRow, actor: str) -> None:
    for project_id in _project_ids(session, output):
        try:
            require_project_member(session, output.workspace_id, project_id, actor)
        except ProjectScopeError:
            raise HTTPException(404, "Document not found") from None


def _context_snapshot(session, turn: ConversationTurnRow, run: ModelRunRow, actor: str) -> dict:
    from agentic_company.call_context import authorized_call_contexts
    from agentic_company.context_manifest import admitted_context_manifest
    from agentic_company.model_run_calls import call_rows

    initial = admitted_context_manifest(session, run.workspace_id, turn, run, actor)
    calls = call_rows(session, run)
    call_contexts = authorized_call_contexts(session, run, calls, initial)
    if initial.get("state") != "current" or not calls or not call_contexts or any(
        item.get("availability") != "current" for item in call_contexts
    ):
        raise HTTPException(409, "Run context is no longer fully authorized")
    result = {
        "schema_version": 1,
        "run_id": run.id,
        "turn_id": turn.id,
        "context_sha256": run.context_sha256,
        "initial": initial,
        "calls": call_contexts,
    }
    raw = _canonical(result)
    if len(raw) > MAX_SOURCE_REFS_BYTES:
        raise HTTPException(409, "Document source manifest exceeds the supported bound")
    return result


def _current_source_snapshot(session, output: MissionDocumentOutputRow) -> dict | None:
    turn = session.get(ConversationTurnRow, output.turn_id, populate_existing=True)
    run = session.get(ModelRunRow, output.run_id, populate_existing=True)
    conversation = session.get(ConversationRow, output.conversation_id, populate_existing=True)
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == output.workspace_id,
        ModelBudgetReservationRow.run_id == output.run_id,
    )) if run else None
    if (not turn or not run or not reservation or reservation.state != "settled" or
            not conversation or turn.workspace_id != output.workspace_id or
            run.workspace_id != output.workspace_id or conversation.workspace_id != output.workspace_id or
            turn.run_id != run.id or turn.conversation_id != conversation.id or
            conversation.owner_principal_id != output.created_by or run.state != "completed" or
            turn.state != "completed" or turn.response_text is None):
        return None
    try:
        current = _context_snapshot(session, turn, run, output.created_by)
        prior = json.loads(output.source_refs_json)
        if _hash(_canonical(current)) != _hash(_canonical(prior)):
            return None
        return current
    except (HTTPException, ValueError, TypeError, KeyError, AttributeError):
        return None


def _document_access(session, output: MissionDocumentOutputRow, actor: str, *, artifact=None) -> dict:
    if output.created_by != actor and (artifact is None or artifact.visibility != "workspace"):
        raise HTTPException(404, "Document not found")
    mission = session.get(MissionRow, output.mission_id, populate_existing=True)
    approval = session.get(MissionApprovalRow, output.mission_id)
    current_plan_sha = _hash(mission.proposal_json.encode("utf-8")) if mission and mission.proposal_json else None
    if (not mission or mission.workspace_id != output.workspace_id or not approval or
            approval.workspace_id != output.workspace_id or approval.plan_sha256 != current_plan_sha or
            (output.task_plan_sha256 and output.task_plan_sha256 != current_plan_sha)):
        return {"available": False, "reason": "approved_plan_changed"}
    if output.task_id:
        task = session.get(MissionTaskRow, output.task_id, populate_existing=True)
        if (not task or task.workspace_id != output.workspace_id or task.mission_id != output.mission_id or
                task.plan_sha256 != output.task_plan_sha256):
            raise HTTPException(404, "Document source changed")
    _require_project_access(session, output, actor)
    if output.created_by != "local-operator":
        owner_member = session.get(WorkspaceMemberRow, (output.workspace_id, output.created_by))
        if owner_member is None:
            return {"available": False, "reason": "source_owner_revoked"}
    current = _current_source_snapshot(session, output)
    if current is None:
        return {"available": False, "reason": "source_changed"}
    return {"available": True, "reason": None}


def authorize_document_artifact(session, artifact: ManagedArtifactRow, actor: str) -> None:
    """Reauthorize the exact source run before returning any persisted document bytes."""
    rows = session.scalars(select(MissionDocumentOutputRow).where(
        MissionDocumentOutputRow.workspace_id == artifact.workspace_id,
        MissionDocumentOutputRow.artifact_id == artifact.id,
    )).all()
    for output in rows:
        access = _document_access(session, output, actor, artifact=artifact)
        if (not access["available"] or artifact.sha256 != output.content_sha256 or
                len(verified_content(artifact)) != output.size_bytes):
            raise HTTPException(404, "Document not found")


def _output_view(session, output: MissionDocumentOutputRow, actor: str) -> dict:
    artifact = visible_artifact(session, output.workspace_id, output.artifact_id, actor)
    access = _document_access(session, output, actor, artifact=artifact)
    if artifact.sha256 != output.content_sha256 or len(verified_content(artifact)) != output.size_bytes:
        access = {"available": False, "reason": "artifact_integrity_changed"}
    latest = session.scalar(select(MissionDocumentReviewRow).where(
        MissionDocumentReviewRow.workspace_id == output.workspace_id,
        MissionDocumentReviewRow.output_id == output.id,
    ).order_by(MissionDocumentReviewRow.review_version.desc()).limit(1))
    return {
        "id": output.id, "workspace_id": output.workspace_id, "mission_id": output.mission_id,
        "task_id": output.task_id, "turn_id": output.turn_id, "run_id": output.run_id,
        "revision": output.revision, "title": output.title, "filename": output.filename,
        "media_type": output.media_type, "content_sha256": output.content_sha256,
        "size_bytes": output.size_bytes, "review_version": output.review_version,
        "availability": "available" if access["available"] else "unavailable",
        "unavailable_reason": access["reason"],
        "content_url": f"/api/workspaces/{output.workspace_id}/artifacts/{output.artifact_id}/content"
                       if access["available"] else None,
        "source_refs": json.loads(output.source_refs_json),
        "latest_review": ({
            "review_version": latest.review_version, "decision": latest.decision,
            "feedback": latest.feedback, "reviewer": latest.reviewer,
            "created_at": latest.created_at,
        } if latest else None),
        "created_at": output.created_at,
    }


def register_mission_document_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{workspace_id}/missions/{mission_id}/documents"

    @app.get(base)
    def list_documents(workspace_id: str, mission_id: str, request: Request,
                       task_id: UUID | None = None):
        actor = principal(request)
        with factory() as session:
            mission = session.get(MissionRow, mission_id)
            if not mission or mission.workspace_id != workspace_id:
                raise HTTPException(404, "Mission not found")
            query = select(MissionDocumentOutputRow).where(
                MissionDocumentOutputRow.workspace_id == workspace_id,
                MissionDocumentOutputRow.mission_id == mission_id,
            )
            if task_id is not None:
                query = query.where(MissionDocumentOutputRow.task_id == str(task_id))
            rows = session.scalars(query.order_by(
                MissionDocumentOutputRow.revision.desc(), MissionDocumentOutputRow.created_at.desc()
            ).limit(100)).all()
            result = []
            for row in rows:
                try:
                    result.append(_output_view(session, row, actor))
                except HTTPException as error:
                    if error.status_code != 404:
                        raise
            return {"items": result}

    @app.post(base, status_code=201)
    def create_document(workspace_id: str, mission_id: str, payload: DocumentCreate, request: Request):
        actor = principal(request)
        if payload.visibility == "workspace" and not payload.confirm_workspace_visibility:
            raise HTTPException(422, "Workspace document visibility requires explicit confirmation")
        if (payload.filename in {".", ".."} or payload.filename != payload.filename.strip() or
                any(character in payload.filename for character in "/\\\r\n\x00") or
                any(ord(character) < 32 for character in payload.filename)):
            raise HTTPException(422, "Invalid document filename")
        if payload.format == "markdown" and not payload.filename.lower().endswith(".md"):
            raise HTTPException(422, "Markdown documents must use an .md filename")
        if payload.format == "text" and not payload.filename.lower().endswith(".txt"):
            raise HTTPException(422, "Text documents must use a .txt filename")
        media_type = "text/markdown" if payload.format == "markdown" else "text/plain"
        with factory.begin() as session:
            mission = session.scalar(select(MissionRow).where(
                MissionRow.id == mission_id, MissionRow.workspace_id == workspace_id
            ).with_for_update())
            if not mission:
                raise HTTPException(404, "Mission not found")
            approval = session.get(MissionApprovalRow, mission_id)
            current_plan_sha = _hash(mission.proposal_json.encode("utf-8")) if mission.proposal_json else None
            if not approval or approval.workspace_id != workspace_id or approval.plan_sha256 != current_plan_sha:
                raise HTTPException(409, "A currently approved Mission plan is required")
            existing = session.scalar(select(MissionDocumentOutputRow).where(
                MissionDocumentOutputRow.workspace_id == workspace_id,
                MissionDocumentOutputRow.request_key == str(payload.request_id),
            ))
            if existing:
                if (existing.mission_id != mission_id or existing.turn_id != str(payload.turn_id) or
                        existing.content_sha256 != payload.expected_response_sha256 or
                        existing.title != payload.title or existing.filename != payload.filename or
                        existing.media_type != media_type or
                        (existing.task_id != str(payload.task_id) if payload.task_id else existing.task_id is not None)):
                    raise HTTPException(409, "Document request ID already used for different content")
                return _output_view(session, existing, actor)

            turn = session.scalar(select(ConversationTurnRow).where(
                ConversationTurnRow.id == str(payload.turn_id),
                ConversationTurnRow.workspace_id == workspace_id,
            ).with_for_update())
            conversation = session.get(ConversationRow, turn.conversation_id) if turn else None
            run = session.get(ModelRunRow, turn.run_id) if turn and turn.run_id else None
            reservation = session.scalar(select(ModelBudgetReservationRow).where(
                ModelBudgetReservationRow.workspace_id == workspace_id,
                ModelBudgetReservationRow.run_id == run.id,
            )) if run else None
            if not turn or turn.state != "completed" or not turn.response_text:
                raise HTTPException(409, "A completed native response is required")
            try:
                valid_text(turn.response_text)
                response_sha256 = _hash(turn.response_text.encode("utf-8"))
            except (ValueError, UnicodeError):
                raise HTTPException(409, "Native response text is not valid UTF-8") from None
            if (response_sha256 != payload.expected_response_sha256 or
                    not conversation or conversation.workspace_id != workspace_id or
                    conversation.owner_principal_id != actor or not run or run.workspace_id != workspace_id or
                    run.state != "completed" or not reservation or reservation.workspace_id != workspace_id or
                    reservation.state != "settled"):
                raise HTTPException(409, "A completed, settled native response with the exact hash is required")
            linked = session.scalar(select(AssistantActionReceiptRow.turn_id).where(
                AssistantActionReceiptRow.workspace_id == workspace_id,
                AssistantActionReceiptRow.turn_id == turn.id,
                AssistantActionReceiptRow.target_id == mission_id,
            ).limit(1))
            task = None
            if payload.task_id is not None:
                task = session.scalar(select(MissionTaskRow).where(
                    MissionTaskRow.id == str(payload.task_id),
                    MissionTaskRow.workspace_id == workspace_id,
                    MissionTaskRow.mission_id == mission_id,
                ).with_for_update())
                if (not task or task.plan_sha256 != current_plan_sha or
                        task.origin_turn_id != turn.id or
                        task.origin_response_sha256 != payload.expected_response_sha256):
                    raise HTTPException(409, "Task output must match its exact originating Assistant response")
                linked = turn.id
            if not linked:
                raise HTTPException(409, "Native response is not linked to this Mission")
            from agentic_company.project_scope import ProjectScopeError, validate_project_run
            try:
                validate_project_run(session, workspace_id, run.id, conversation.id, actor)
            except ProjectScopeError:
                raise HTTPException(404, "Conversation not found") from None
            source_snapshot = _context_snapshot(session, turn, run, actor)
            raw = turn.response_text.encode("utf-8")
            if len(raw) > MAX_DOCUMENT_BYTES:
                raise HTTPException(413, "Native document exceeds the supported size")
            try:
                valid_text(turn.response_text)
            except ValueError:
                raise HTTPException(422, "Native document contains invalid text") from None
            digest = _hash(raw)
            latest_query = select(MissionDocumentOutputRow.revision).where(
                MissionDocumentOutputRow.workspace_id == workspace_id,
                MissionDocumentOutputRow.mission_id == mission_id,
            )
            latest_query = (latest_query.where(MissionDocumentOutputRow.task_id == str(payload.task_id))
                            if payload.task_id else latest_query.where(MissionDocumentOutputRow.task_id.is_(None)))
            latest = session.scalar(latest_query.order_by(MissionDocumentOutputRow.revision.desc()).limit(1))
            revision = (latest or 0) + 1
            artifact = ManagedArtifactRow(
                workspace_id=workspace_id, owner_principal_id=actor, request_key=str(uuid4()),
                filename=payload.filename, media_type=media_type, visibility=payload.visibility,
                status="active", size_bytes=len(raw), sha256=digest, content=raw,
            )
            session.add(artifact)
            session.flush()
            output = MissionDocumentOutputRow(
                workspace_id=workspace_id, mission_id=mission_id,
                task_id=str(payload.task_id) if payload.task_id else None,
                task_plan_sha256=task.plan_sha256 if task else None,
                conversation_id=conversation.id, turn_id=turn.id, run_id=run.id,
                artifact_id=artifact.id, request_key=str(payload.request_id), revision=revision,
                title=payload.title, filename=payload.filename, media_type=media_type,
                content_sha256=digest, size_bytes=len(raw),
                source_refs_json=_canonical(source_snapshot).decode("utf-8"),
                created_by=actor, review_version=0,
            )
            session.add(output)
            session.flush()
            return _output_view(session, output, actor)

    @app.get(base + "/{output_id}")
    def get_document(workspace_id: str, mission_id: str, output_id: UUID, request: Request):
        actor = principal(request)
        with factory() as session:
            output = session.get(MissionDocumentOutputRow, str(output_id), populate_existing=True)
            if not output or output.workspace_id != workspace_id or output.mission_id != mission_id:
                raise HTTPException(404, "Document not found")
            return _output_view(session, output, actor)

    @app.get(base + "/{output_id}/reviews")
    def list_document_reviews(workspace_id: str, mission_id: str, output_id: UUID, request: Request):
        actor = principal(request)
        with factory() as session:
            output = session.get(MissionDocumentOutputRow, str(output_id), populate_existing=True)
            if not output or output.workspace_id != workspace_id or output.mission_id != mission_id:
                raise HTTPException(404, "Document not found")
            _output_view(session, output, actor)
            rows = session.scalars(select(MissionDocumentReviewRow).where(
                MissionDocumentReviewRow.workspace_id == workspace_id,
                MissionDocumentReviewRow.output_id == output.id,
            ).order_by(MissionDocumentReviewRow.review_version)).all()
            return {"items": [{
                "id": row.id, "review_version": row.review_version,
                "expected_revision": row.expected_revision, "artifact_sha256": row.artifact_sha256,
                "reviewer": row.reviewer, "decision": row.decision,
                "feedback": row.feedback, "created_at": row.created_at,
            } for row in rows]}

    @app.post(base + "/{output_id}/reviews", status_code=201)
    def review_document(workspace_id: str, mission_id: str, output_id: UUID,
                        payload: DocumentReview, request: Request):
        actor = principal(request)
        with factory.begin() as session:
            output = session.scalar(select(MissionDocumentOutputRow).where(
                MissionDocumentOutputRow.id == str(output_id),
                MissionDocumentOutputRow.workspace_id == workspace_id,
                MissionDocumentOutputRow.mission_id == mission_id,
            ).with_for_update())
            if not output:
                raise HTTPException(404, "Document not found")
            artifact = visible_artifact(session, workspace_id, output.artifact_id, actor)
            access = _document_access(session, output, actor, artifact=artifact)
            if (not access["available"] or artifact.sha256 != output.content_sha256 or
                    len(verified_content(artifact)) != output.size_bytes):
                raise HTTPException(409, "Document source or content is no longer current")
            existing = session.scalar(select(MissionDocumentReviewRow).where(
                MissionDocumentReviewRow.workspace_id == workspace_id,
                MissionDocumentReviewRow.request_key == str(payload.request_id),
            ))
            if existing:
                if (existing.output_id != output.id or existing.expected_revision != payload.expected_revision or
                        existing.artifact_sha256 != payload.expected_sha256 or
                        existing.reviewer != actor or existing.decision != payload.decision or
                        existing.feedback != payload.feedback):
                    raise HTTPException(409, "Review request ID already used for different content")
                return {"id": existing.id, "review_version": existing.review_version,
                        "decision": existing.decision, "feedback": existing.feedback}
            if (output.revision != payload.expected_revision or
                    output.content_sha256 != payload.expected_sha256 or
                    output.review_version != payload.expected_review_version):
                raise HTTPException(409, "Document revision or review state changed; refresh")
            if request.app.state.security.enabled and payload.decision == "accepted" and output.created_by == actor:
                raise HTTPException(403, "The document author cannot approve their own output")
            feedback = valid_text(payload.feedback)
            review = MissionDocumentReviewRow(
                workspace_id=workspace_id, output_id=output.id,
                review_version=output.review_version + 1,
                request_key=str(payload.request_id), expected_revision=output.revision,
                artifact_sha256=output.content_sha256, reviewer=actor,
                decision=payload.decision, feedback=feedback,
            )
            output.review_version += 1
            session.add(review)
            session.flush()
            return {"id": review.id, "review_version": review.review_version,
                    "decision": review.decision, "feedback": review.feedback}


def authorize_document_artifact(session, artifact: ManagedArtifactRow, actor: str) -> None:
    """Hook used by the direct artifact route to reauthorize document sources."""
    rows = session.scalars(select(MissionDocumentOutputRow).where(
        MissionDocumentOutputRow.workspace_id == artifact.workspace_id,
        MissionDocumentOutputRow.artifact_id == artifact.id,
    )).all()
    for output in rows:
        _document_access(session, output, actor, artifact=artifact)
