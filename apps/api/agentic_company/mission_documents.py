"""Immutable native document outputs and exact-revision human review."""
from __future__ import annotations

from datetime import timezone
import hashlib
import json
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    AssistantActionReceiptRow, ConversationRow, ConversationTurnRow,
    ManagedArtifactRow, MissionApprovalRow, MissionRow, MissionTaskEventRow, MissionTaskRow,
    ModelBudgetReservationRow, ModelRunRow, NativeDecisionRow, ProjectMissionLinkRow, ProjectRow, ProjectTaskLinkRow,
)
from agentic_company.security_models import WorkspaceMemberRow
from agentic_company.conversations import principal, valid_text
from agentic_company.managed_artifacts import verified_content, visible_artifact
from agentic_company.project_scope import ProjectScopeError, require_project_member, validate_project_run, visible_project_scope
from agentic_company.project_scope_models import ProjectConversationRow, ProjectExecutorRow


MAX_DOCUMENT_BYTES = 256 * 1024
MAX_SOURCE_REFS_BYTES = 48 * 1024
DOCUMENT_CANDIDATE_LIMIT = 100
SOURCE_CANDIDATE_LIMIT = 20


from agentic_company.mission_delivery_models import MissionDocumentOutputRow, MissionDocumentReviewRow


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    turn_id: UUID
    expected_response_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    task_id: UUID | None = None
    expected_task_version: int | None = Field(default=None, ge=1)
    confirm_task_delivery: bool = False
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
    project_ids = _project_ids(session, output)
    try:
        source_project = visible_project_scope(session, output.workspace_id, output.conversation_id)
        if source_project is not None:
            project_ids.add(source_project.project_id)
        for project_id in project_ids:
            require_project_member(session, output.workspace_id, project_id, actor)
    except ProjectScopeError:
        raise HTTPException(404, "Document not found") from None


def visible_document_candidates(statement, workspace_id: str, actor: str):
    """Filter private and Project-denied documents before a candidate bound.

    Exact artifact/source integrity and Project authority are still rechecked
    when a candidate is projected. A cursor cannot create access.
    """
    d = MissionDocumentOutputRow
    a = ManagedArtifactRow

    def link_allowed(link, key, outer_key):
        membership = select(ProjectExecutorRow.project_id).where(
            ProjectExecutorRow.workspace_id == workspace_id,
            ProjectExecutorRow.project_id == link.project_id,
            ProjectExecutorRow.principal_id == actor,
            ProjectExecutorRow.enabled.is_(True),
        ).correlate(link).exists()
        if actor != "local-operator":
            membership = and_(membership, select(WorkspaceMemberRow.principal_id).where(
                WorkspaceMemberRow.workspace_id == workspace_id,
                WorkspaceMemberRow.principal_id == actor,
                WorkspaceMemberRow.role.in_(("editor", "reviewer", "admin")),
            ).correlate(None).exists())
        return ~select(link.project_id).where(
            link.workspace_id == workspace_id, key == outer_key, ~membership,
        ).correlate(d).exists()

    return statement.join(a, and_(a.workspace_id == d.workspace_id, a.id == d.artifact_id)).where(
        d.workspace_id == workspace_id, a.status == "active",
        a.owner_principal_id == d.created_by,
        or_(d.created_by == actor, a.visibility == "workspace"),
        link_allowed(ProjectMissionLinkRow, ProjectMissionLinkRow.mission_id, d.mission_id),
        link_allowed(ProjectTaskLinkRow, ProjectTaskLinkRow.task_id, d.task_id),
        link_allowed(ProjectConversationRow, ProjectConversationRow.conversation_id, d.conversation_id),
    )


def _require_write_authority(session, request, workspace_id, actor, permission):
    from agentic_company.workspace_invitations import lock_membership_workspace
    from agentic_company.authorized_routes import ROLES

    lock_membership_workspace(session, workspace_id)
    security = request.app.state.security
    if not security.enabled:
        return
    who = security.resolve(request)
    if who is None or who.id != actor:
        raise HTTPException(401, "Session expired")
    member = session.get(WorkspaceMemberRow, (workspace_id, actor), populate_existing=True)
    role = "admin" if security.is_platform_admin(who) else member.role if member else None
    if role not in ROLES[permission]:
        raise HTTPException(403, "Current Workspace permission required")


def _utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def _task_attempt_start(session, task):
    """Only a durably started human-admitted Task attempt can receive a new attachment."""
    if (task.state not in {"active", "review_ready", "reviewed"} or not task.owner_agent_id or
            not task.plan_sha256 or task.attempts < 1):
        return None
    return session.scalar(select(MissionTaskEventRow).where(
        MissionTaskEventRow.workspace_id == task.workspace_id,
        MissionTaskEventRow.mission_id == task.mission_id,
        MissionTaskEventRow.task_id == task.id,
        MissionTaskEventRow.event_kind.in_(("started", "advisory_dispatched")),
        MissionTaskEventRow.to_state == "active",
        MissionTaskEventRow.version <= task.version,
    ).order_by(MissionTaskEventRow.version.desc(), MissionTaskEventRow.id.desc()).limit(1))


def _task_delivery_pin(session, task, turn, run, actor, *, attached_version=None):
    """Bind a human-selected final response to the exact active Task attempt.

    This is explicit attachment of existing work, not evidence that the Task
    itself admitted the Run. It creates neither a new Run nor an Agent grant.
    """
    from agentic_company.mission_tasks import delegation_projects, require_task_contract, agent_or_409
    from agentic_company.project_scope import require_project_executor, validate_project_run
    from agentic_company.native_decisions import parse_persisted_decision

    from agentic_company.task_native_admission import task_native_attachment_pin
    native_admission = task_native_attachment_pin(session, task, turn, run, actor)
    start = _task_attempt_start(session, task)
    if (start is None or turn.workspace_id != task.workspace_id or run.workspace_id != task.workspace_id or
            turn.run_id != run.id or turn.state != "completed" or turn.blocked_reason or
            run.state != "completed" or run.agent_id != task.owner_agent_id or
            (task.owner_principal_id is not None and task.owner_principal_id != actor) or
            _utc(turn.created_at) < _utc(start.created_at) or _utc(run.created_at) < _utc(start.created_at)):
        raise HTTPException(409, "Response is not eligible for the current Task attempt")
    creating = attached_version is None
    if creating:
        if task.state != "active":
            raise HTTPException(409, "Start the assigned Task before attaching a response")
        attached_version = task.version
    elif (type(attached_version) is not int or
            not start.version <= attached_version <= task.version):
        raise HTTPException(409, "Task attachment generation changed")
    if creating and native_admission is not None and native_admission["task_version"] != attached_version:
        raise HTTPException(409, "Task-native response belongs to a different admitted generation")
    require_task_contract(session, task, task.plan_sha256)
    agent_or_409(session, task.workspace_id, task.owner_agent_id)
    projects = delegation_projects(session, task)
    scope = validate_project_run(session, task.workspace_id, run.id, turn.conversation_id, actor)
    if len(projects) > 1 or projects != ({scope.project_id} if scope else set()):
        raise HTTPException(409, "Response Project must match the Task Project")
    for project_id in projects:
        require_project_executor(session, task.workspace_id, project_id, actor)
    decision = session.get(NativeDecisionRow, (task.workspace_id, turn.id), populate_existing=True)
    if decision is not None:
        try:
            parsed = parse_persisted_decision(decision, run, turn, session=session)
        except ValueError:
            raise HTTPException(409, "Native response decision is invalid") from None
        if parsed.kind != "final":
            raise HTTPException(409, "A request for missing input is not a deliverable")
    return {
        "schema_version": 1, "kind": "operator_attached_native_response",
        "workspace_id": task.workspace_id, "mission_id": task.mission_id, "task_id": task.id,
        "task_version": attached_version, "task_attempt": task.attempts,
        "attempt_start_event_id": start.id, "attempt_start_version": start.version,
        "owner_agent_id": task.owner_agent_id, "actor": actor,
        "plan_sha256": task.plan_sha256, "contract_revision": task.contract_revision,
        "contract_sha256": task.contract_sha256, "project_ids": sorted(projects),
        "run_id": run.id, "turn_id": turn.id,
        **({"native_admission": native_admission} if native_admission is not None else {}),
    }


def _task_source_pin(session, task, turn, run, actor, *, expected_version=None):
    """Preserve origin-linked documents; new delivery requires explicit version consent."""
    digest = _hash(turn.response_text.encode("utf-8"))
    if expected_version is None:
        from agentic_company.task_native_admission import task_native_run_bound
        if task.origin_turn_id == turn.id and task.origin_response_sha256 == digest and not (
                task_native_run_bound(session, task.workspace_id, run.id)):
            return None
        return _task_delivery_pin(session, task, turn, run, actor)
    if task.version != expected_version:
        raise HTTPException(409, "Task version changed; refresh eligible responses")
    return _task_delivery_pin(session, task, turn, run, actor)


def _checked_task_delivery_pin(session, output, turn, run, prior):
    """Reauthorize the exact historical attachment; a later attempt cannot inherit it."""
    task = session.get(MissionTaskRow, output.task_id, populate_existing=True)
    if (not task or task.workspace_id != output.workspace_id or task.mission_id != output.mission_id or
            task.plan_sha256 != output.task_plan_sha256 or not isinstance(prior, dict)):
        raise HTTPException(409, "Task source changed")
    current = _task_delivery_pin(session, task, turn, run, output.created_by,
                                 attached_version=prior.get("task_version"))
    if prior != current:
        raise HTTPException(409, "Task attachment generation changed")
    return current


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
    from agentic_company.model_budgets import reservation_matches
    if (not turn or not run or not reservation_matches(run, reservation) or reservation.state != "settled" or
            not conversation or turn.workspace_id != output.workspace_id or
            run.workspace_id != output.workspace_id or conversation.workspace_id != output.workspace_id or
            turn.run_id != run.id or turn.conversation_id != conversation.id or
            conversation.owner_principal_id != output.created_by or conversation.test_agent_version is not None or
            run.agent_id != conversation.agent_id or run.state != "completed" or
            turn.state != "completed" or turn.response_text is None or turn.blocked_reason):
        return None
    try:
        if _hash(turn.response_text.encode("utf-8")) != output.content_sha256:
            return None
        current = _context_snapshot(session, turn, run, output.created_by)
        prior = json.loads(output.source_refs_json)
        if not isinstance(prior, dict):
            return None
        if "task_delivery" in prior:
            current["task_delivery"] = _checked_task_delivery_pin(
                session, output, turn, run, prior["task_delivery"])
        if _hash(_canonical(current)) != _hash(_canonical(prior)):
            return None
        return current
    except (HTTPException, ProjectScopeError, ValueError, TypeError, KeyError, AttributeError):
        return None


def _document_access(session, output: MissionDocumentOutputRow, actor: str, *, artifact=None) -> dict:
    if (artifact is not None and
            (artifact.workspace_id != output.workspace_id or artifact.id != output.artifact_id or
             artifact.owner_principal_id != output.created_by or artifact.status != "active")):
        raise HTTPException(404, "Document not found")
    if output.created_by != actor and (artifact is None or artifact.visibility != "workspace"):
        raise HTTPException(404, "Document not found")
    # Check every Project boundary before returning even stale-output metadata.
    _require_project_access(session, output, actor)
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
    if output.created_by != "local-operator":
        owner_member = session.get(WorkspaceMemberRow, (output.workspace_id, output.created_by))
        if owner_member is None:
            return {"available": False, "reason": "source_owner_revoked"}
    current = _current_source_snapshot(session, output)
    if current is None:
        return {"available": False, "reason": "source_changed"}
    return {"available": True, "reason": None}


def document_bytes(session, output, actor, *, artifact=None):
    if artifact is None:
        artifact = visible_artifact(session, output.workspace_id, output.artifact_id, actor)
    access = _document_access(session, output, actor, artifact=artifact)
    if not access["available"]:
        raise HTTPException(409, "Document source or content is no longer current")
    raw = verified_content(artifact)
    if (artifact.sha256 != output.content_sha256 or artifact.media_type != output.media_type or
            len(raw) != output.size_bytes or not 1 <= len(raw) <= MAX_DOCUMENT_BYTES):
        raise HTTPException(409, "Document content no longer matches the recorded revision")
    return raw


def authorize_document_artifact(session, artifact: ManagedArtifactRow, actor: str) -> None:
    """Reauthorize the exact source run before returning any persisted document bytes."""
    rows = session.scalars(select(MissionDocumentOutputRow).where(
        MissionDocumentOutputRow.workspace_id == artifact.workspace_id,
        MissionDocumentOutputRow.artifact_id == artifact.id,
    )).all()
    for output in rows:
        try:
            document_bytes(session, output, actor, artifact=artifact)
        except HTTPException as error:
            if error.status_code == 503:
                raise
            raise HTTPException(404, "Document not found") from None


def _output_view(session, output: MissionDocumentOutputRow, actor: str) -> dict:
    artifact = visible_artifact(session, output.workspace_id, output.artifact_id, actor)
    access = _document_access(session, output, actor, artifact=artifact)
    if access["available"] and (artifact.sha256 != output.content_sha256 or
            artifact.media_type != output.media_type or len(verified_content(artifact)) != output.size_bytes):
        access = {"available": False, "reason": "artifact_integrity_changed"}
    latest = session.scalar(select(MissionDocumentReviewRow).where(
        MissionDocumentReviewRow.workspace_id == output.workspace_id,
        MissionDocumentReviewRow.output_id == output.id,
    ).order_by(MissionDocumentReviewRow.review_version.desc()).limit(1))
    return {
        "id": output.id, "workspace_id": output.workspace_id, "mission_id": output.mission_id,
        "task_id": output.task_id,
        "turn_id": output.turn_id if output.created_by == actor and access["available"] else None,
        "run_id": output.run_id if output.created_by == actor and access["available"] else None,
        "artifact_id": output.artifact_id if access["available"] else None,
        "created_by_current_user": output.created_by == actor,
        "producer_kind": "native_agent_response", "visibility": artifact.visibility,
        "revision": output.revision, "title": output.title, "filename": output.filename,
        "media_type": output.media_type, "content_sha256": output.content_sha256,
        "size_bytes": output.size_bytes, "review_version": output.review_version,
        "availability": "available" if access["available"] else "unavailable",
        "unavailable_reason": access["reason"],
        "content_url": f"/api/workspaces/{output.workspace_id}/artifacts/{output.artifact_id}/content"
                       if access["available"] else None,
        "source_manifest_sha256": _hash(output.source_refs_json.encode("utf-8")) if access["available"] else None,
        # Shared output consent is not consent to disclose a private transcript's
        # source IDs, tool inputs or selected private memory references.
        "source_refs": json.loads(output.source_refs_json) if access["available"] and output.created_by == actor else None,
        "latest_review": ({
            "review_version": latest.review_version, "decision": latest.decision,
            "feedback": latest.feedback, "reviewer": latest.reviewer,
            "created_at": latest.created_at,
        } if latest and access["available"] else None),
        "created_at": output.created_at,
    }


def register_mission_document_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{workspace_id}/missions/{mission_id}/documents"

    @app.get(base)
    def list_documents(workspace_id: str, mission_id: str, request: Request, response: Response,
                       task_id: UUID | None = None,
                       after: str | None = Query(default=None, max_length=101),
                       limit: int = Query(default=25, ge=1, le=50)):
        response.headers["Cache-Control"] = "no-store"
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
            d = MissionDocumentOutputRow
            query = visible_document_candidates(query, workspace_id, actor)
            fingerprint = _hash(_canonical([workspace_id, mission_id, str(task_id) if task_id else None, actor]))
            if after is not None:
                prefix, sep, identifier = after.partition(":")
                if not sep or prefix != fingerprint:
                    raise HTTPException(422, "Invalid document cursor for this scope")
                try:
                    identifier = str(UUID(identifier))
                except ValueError:
                    raise HTTPException(422, "Invalid document cursor") from None
                anchor = session.scalar(query.where(d.id == identifier).limit(1))
                if anchor is None:
                    raise HTTPException(409, "Document cursor unavailable; refresh")
                _output_view(session, anchor, actor)
                query = query.where(or_(d.created_at < anchor.created_at,
                    and_(d.created_at == anchor.created_at, d.id < anchor.id)))
            rows = list(session.scalars(query.order_by(d.created_at.desc(), d.id.desc())
                                        .limit(DOCUMENT_CANDIDATE_LIMIT + 1)))
            result = []
            for row in rows[:DOCUMENT_CANDIDATE_LIMIT]:
                try:
                    result.append(_output_view(session, row, actor))
                except HTTPException as error:
                    if error.status_code != 404:
                        raise
                if len(result) > limit:
                    break
            page = result[:limit]
            return {"items": page,
                    "next_cursor": fingerprint + ":" + page[-1]["id"] if len(result) > limit else None,
                    "partial": len(rows) > DOCUMENT_CANDIDATE_LIMIT and len(result) <= limit}

    @app.get(base + "/sources")
    def list_document_sources(workspace_id: str, mission_id: str, request: Request, response: Response,
                              task_id: UUID | None = None):
        """Show only the operator's own settled, linked, currently usable responses."""
        actor = principal(request)
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            mission = session.get(MissionRow, mission_id)
            approval = session.get(MissionApprovalRow, mission_id)
            if (not mission or mission.workspace_id != workspace_id or not mission.proposal_json or
                    not approval or approval.workspace_id != workspace_id or
                    approval.plan_sha256 != _hash(mission.proposal_json.encode("utf-8"))):
                return {"items": [], "partial": False, "blocker": "approved_plan_required"}
            if task_id is not None:
                task = session.get(MissionTaskRow, str(task_id))
                if not task or task.workspace_id != workspace_id or task.mission_id != mission_id:
                    raise HTTPException(404, "Task not found")
                if task.plan_sha256 != approval.plan_sha256:
                    return {"items": [], "partial": False, "blocker": "linked_response_required"}
                start = _task_attempt_start(session, task) if task.state == "active" else None
                if not task.origin_turn_id and not start:
                    return {"items": [], "partial": False, "blocker": "start_task_required"}
            else:
                task = None
                start = None
            t, c, run = ConversationTurnRow, ConversationRow, ModelRunRow
            statement = select(t).join(c, and_(c.id == t.conversation_id, c.workspace_id == t.workspace_id)
                ).join(run, and_(run.id == t.run_id, run.workspace_id == t.workspace_id)
                ).join(ModelBudgetReservationRow, and_(ModelBudgetReservationRow.run_id == run.id,
                    ModelBudgetReservationRow.workspace_id == run.workspace_id)).where(
                    t.workspace_id == workspace_id, c.owner_principal_id == actor,
                    c.test_agent_version.is_(None), run.agent_id == c.agent_id,
                    t.state == "completed", t.blocked_reason == "", run.state == "completed",
                    ModelBudgetReservationRow.state == "settled", t.response_text.is_not(None))
            if task is not None:
                from agentic_company.mission_tasks import delegation_projects
                projects = delegation_projects(session, task)
                eligible = [t.id == task.origin_turn_id] if task.origin_turn_id else []
                if start and len(projects) <= 1 and (not task.owner_principal_id or task.owner_principal_id == actor):
                    source_scope = select(ProjectConversationRow.project_id).where(
                        ProjectConversationRow.workspace_id == workspace_id,
                        ProjectConversationRow.conversation_id == t.conversation_id,
                    ).correlate(t)
                    project_match = (source_scope.where(
                        ProjectConversationRow.project_id == next(iter(projects))).exists()
                        if projects else ~source_scope.exists())
                    eligible.append(and_(run.agent_id == task.owner_agent_id,
                                         t.created_at >= start.created_at,
                                         run.created_at >= start.created_at, project_match))
                if not eligible:
                    return {"items": [], "partial": False, "blocker": "linked_response_required"}
                statement = statement.where(or_(*eligible))
            else:
                statement = statement.where(select(AssistantActionReceiptRow.turn_id).where(
                    AssistantActionReceiptRow.workspace_id == workspace_id,
                    AssistantActionReceiptRow.turn_id == t.id,
                    AssistantActionReceiptRow.target_id == mission_id,
                ).correlate(t).exists())
            rows = list(session.scalars(statement.order_by(t.created_at.desc(), t.id.desc())
                                        .limit(SOURCE_CANDIDATE_LIMIT + 1)))
            items = []
            from agentic_company.project_scope import validate_project_run
            for turn in rows[:SOURCE_CANDIDATE_LIMIT]:
                current = session.get(ModelRunRow, turn.run_id)
                try:
                    raw = turn.response_text.encode("utf-8")
                    if not 1 <= len(raw) <= MAX_DOCUMENT_BYTES:
                        continue
                    digest = _hash(raw)
                    delivery_pin = _task_source_pin(session, task, turn, current, actor) if task is not None else None
                    validate_project_run(session, workspace_id, current.id, turn.conversation_id, actor)
                    target = MissionDocumentOutputRow(workspace_id=workspace_id, mission_id=mission_id,
                        task_id=str(task_id) if task_id else None, conversation_id=turn.conversation_id)
                    _require_project_access(session, target, actor)
                    from agentic_company.model_budgets import reservation_matches
                    reservation = session.scalar(select(ModelBudgetReservationRow).where(
                        ModelBudgetReservationRow.workspace_id == workspace_id,
                        ModelBudgetReservationRow.run_id == current.id,
                    ))
                    if not reservation_matches(current, reservation) or reservation.state != "settled":
                        continue
                    _context_snapshot(session, turn, current, actor)
                    valid_text(turn.response_text)
                    items.append({"turn_id": turn.id, "response_sha256": digest,
                                  "size_bytes": len(raw), "created_at": turn.created_at,
                                  "preview": turn.response_text[:240],
                                  **({"task_delivery": True, "task_version": delivery_pin["task_version"],
                                      "task_attempt": delivery_pin["task_attempt"]} if delivery_pin else {})})
                except (HTTPException, ProjectScopeError, ValueError, UnicodeError, AttributeError):
                    continue
            return {"items": items, "partial": len(rows) > SOURCE_CANDIDATE_LIMIT,
                    "blocker": None if items else "linked_response_required"}

    @app.get(base + "/sources/{turn_id}")
    def preview_document_source(workspace_id: str, mission_id: str, turn_id: UUID,
                                request: Request, response: Response,
                                sha256: str = Query(pattern=r"^[0-9a-f]{64}$"),
                                task_id: UUID | None = None,
                                expected_task_version: int | None = Query(default=None, ge=1)):
        actor = principal(request)
        response.headers["Cache-Control"] = "no-store"
        if expected_task_version is not None and task_id is None:
            raise HTTPException(422, "Task version requires a Task")
        with factory() as session:
            mission = session.get(MissionRow, mission_id)
            approval = session.get(MissionApprovalRow, mission_id)
            if (not mission or mission.workspace_id != workspace_id or not mission.proposal_json or
                    not approval or approval.workspace_id != workspace_id or
                    approval.plan_sha256 != _hash(mission.proposal_json.encode("utf-8"))):
                raise HTTPException(409, "A currently approved Mission plan is required")
            turn = session.get(ConversationTurnRow, str(turn_id), populate_existing=True)
            conversation = session.get(ConversationRow, turn.conversation_id) if turn else None
            run = session.get(ModelRunRow, turn.run_id) if turn and turn.run_id else None
            if (not turn or turn.workspace_id != workspace_id or turn.state != "completed" or
                    not turn.response_text or not conversation or conversation.workspace_id != workspace_id or
                    conversation.owner_principal_id != actor or conversation.test_agent_version is not None or
                    not run or run.workspace_id != workspace_id or run.agent_id != conversation.agent_id or
                    run.state != "completed"):
                raise HTTPException(404, "Response unavailable")
            if task_id is not None:
                task = session.get(MissionTaskRow, str(task_id), populate_existing=True)
                if (not task or task.workspace_id != workspace_id or task.mission_id != mission_id or
                        task.plan_sha256 != approval.plan_sha256):
                    raise HTTPException(404, "Response unavailable")
                if expected_task_version is not None:
                    try:
                        _task_source_pin(session, task, turn, run, actor, expected_version=expected_task_version)
                    except (ProjectScopeError, ValueError):
                        raise HTTPException(409, "Task response source changed") from None
                elif task.origin_turn_id != turn.id or task.origin_response_sha256 != sha256:
                    raise HTTPException(404, "Response unavailable")
            elif not session.scalar(select(AssistantActionReceiptRow.turn_id).where(
                    AssistantActionReceiptRow.workspace_id == workspace_id,
                    AssistantActionReceiptRow.turn_id == turn.id,
                    AssistantActionReceiptRow.target_id == mission_id).limit(1)):
                raise HTTPException(404, "Response unavailable")
            reservation = session.scalar(select(ModelBudgetReservationRow).where(
                ModelBudgetReservationRow.workspace_id == workspace_id,
                ModelBudgetReservationRow.run_id == run.id))
            from agentic_company.model_budgets import reservation_matches
            if not reservation_matches(run, reservation) or reservation.state != "settled" or turn.blocked_reason:
                raise HTTPException(409, "Response is not settled")
            from agentic_company.project_scope import validate_project_run
            try:
                raw = turn.response_text.encode("utf-8")
                if not 1 <= len(raw) <= MAX_DOCUMENT_BYTES or _hash(raw) != sha256:
                    raise HTTPException(409, "Response bytes changed")
                valid_text(turn.response_text)
                validate_project_run(session, workspace_id, run.id, conversation.id, actor)
                target = MissionDocumentOutputRow(workspace_id=workspace_id, mission_id=mission_id,
                    task_id=str(task_id) if task_id else None, conversation_id=conversation.id)
                _require_project_access(session, target, actor)
                _context_snapshot(session, turn, run, actor)
            except (ProjectScopeError, ValueError, UnicodeError):
                raise HTTPException(409, "Response source unavailable") from None
            return {"turn_id": turn.id, "response_sha256": sha256, "size_bytes": len(raw),
                    "content": turn.response_text}

    @app.post(base, status_code=201)
    def create_document(workspace_id: str, mission_id: str, payload: DocumentCreate, request: Request):
        actor = principal(request)
        if (payload.confirm_task_delivery != (payload.expected_task_version is not None) or
                (payload.confirm_task_delivery and payload.task_id is None)):
            raise HTTPException(422, "Exact Task version and explicit delivery confirmation required")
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
            _require_write_authority(session, request, workspace_id, actor, "edit")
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
                existing_artifact = visible_artifact(session, workspace_id, existing.artifact_id, actor, owner_only=True)
                try:
                    old_pin = json.loads(existing.source_refs_json).get("task_delivery")
                    if old_pin is not None and not isinstance(old_pin, dict):
                        raise ValueError()
                except (ValueError, TypeError, AttributeError):
                    raise HTTPException(409, "Recorded document source unavailable") from None
                if (bool(old_pin) != payload.confirm_task_delivery or
                        (old_pin is not None and old_pin.get("task_version") != payload.expected_task_version) or
                        existing.created_by != actor or existing_artifact.visibility != payload.visibility or
                        existing.mission_id != mission_id or existing.turn_id != str(payload.turn_id) or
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
            if not turn or turn.state != "completed" or turn.blocked_reason or not turn.response_text:
                raise HTTPException(409, "A completed native response is required")
            try:
                valid_text(turn.response_text)
                response_sha256 = _hash(turn.response_text.encode("utf-8"))
            except (ValueError, UnicodeError):
                raise HTTPException(409, "Native response text is not valid UTF-8") from None
            from agentic_company.model_budgets import reservation_matches
            if (response_sha256 != payload.expected_response_sha256 or
                    not conversation or conversation.workspace_id != workspace_id or
                    conversation.owner_principal_id != actor or conversation.test_agent_version is not None or
                    not run or run.workspace_id != workspace_id or run.agent_id != conversation.agent_id or
                    run.state != "completed" or not reservation_matches(run, reservation) or
                    reservation.workspace_id != workspace_id or reservation.state != "settled"):
                raise HTTPException(409, "A completed, settled native response with the exact hash is required")
            linked = session.scalar(select(AssistantActionReceiptRow.turn_id).where(
                AssistantActionReceiptRow.workspace_id == workspace_id,
                AssistantActionReceiptRow.turn_id == turn.id,
                AssistantActionReceiptRow.target_id == mission_id,
            ).limit(1))
            task = None
            delivery_pin = None
            if payload.task_id is not None:
                task = session.scalar(select(MissionTaskRow).where(
                    MissionTaskRow.id == str(payload.task_id),
                    MissionTaskRow.workspace_id == workspace_id,
                    MissionTaskRow.mission_id == mission_id,
                ).with_for_update())
                if not task or task.plan_sha256 != current_plan_sha:
                    raise HTTPException(409, "Task output must match the approved plan")
                if payload.confirm_task_delivery:
                    try:
                        delivery_pin = _task_source_pin(session, task, turn, run, actor,
                                                       expected_version=payload.expected_task_version)
                    except (ProjectScopeError, ValueError):
                        raise HTTPException(409, "Task response source changed") from None
                elif task.origin_turn_id != turn.id or task.origin_response_sha256 != payload.expected_response_sha256:
                    raise HTTPException(409, "Task output requires the exact origin or confirmed active attempt")
                linked = turn.id
            from agentic_company.task_native_admission import task_native_run_bound
            if task_native_run_bound(session, workspace_id, run.id) and not delivery_pin:
                raise HTTPException(409, "Task-native response requires its exact confirmed Task attempt")
            if not linked:
                raise HTTPException(409, "Native response is not linked to this Mission")
            try:
                validate_project_run(session, workspace_id, run.id, conversation.id, actor)
            except ProjectScopeError:
                raise HTTPException(404, "Conversation not found") from None
            source_snapshot = _context_snapshot(session, turn, run, actor)
            if delivery_pin:
                source_snapshot["task_delivery"] = delivery_pin
                if len(_canonical(source_snapshot)) > MAX_SOURCE_REFS_BYTES:
                    raise HTTPException(409, "Document source manifest exceeds the supported bound")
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
    def get_document(workspace_id: str, mission_id: str, output_id: UUID, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        actor = principal(request)
        with factory() as session:
            output = session.get(MissionDocumentOutputRow, str(output_id), populate_existing=True)
            if not output or output.workspace_id != workspace_id or output.mission_id != mission_id:
                raise HTTPException(404, "Document not found")
            return _output_view(session, output, actor)

    @app.get(base + "/{output_id}/preview")
    def preview_document(workspace_id: str, mission_id: str, output_id: UUID,
                         request: Request, response: Response,
                         revision: int = Query(ge=1),
                         sha256: str = Query(pattern=r"^[0-9a-f]{64}$")):
        actor = principal(request)
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            output = session.get(MissionDocumentOutputRow, str(output_id), populate_existing=True)
            if not output or output.workspace_id != workspace_id or output.mission_id != mission_id:
                raise HTTPException(404, "Document not found")
            raw = document_bytes(session, output, actor)
            if output.revision != revision or output.content_sha256 != sha256:
                raise HTTPException(409, "Document revision differs from the requested preview")
            try:
                content = raw.decode("utf-8")
            except UnicodeError:
                raise HTTPException(409, "Document is not valid UTF-8") from None
            return {"output_id": output.id, "revision": output.revision,
                    "sha256": output.content_sha256, "media_type": output.media_type,
                    "size_bytes": len(raw), "content": content}

    @app.get(base + "/{output_id}/reviews")
    def list_document_reviews(workspace_id: str, mission_id: str, output_id: UUID, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        actor = principal(request)
        with factory() as session:
            output = session.get(MissionDocumentOutputRow, str(output_id), populate_existing=True)
            if not output or output.workspace_id != workspace_id or output.mission_id != mission_id:
                raise HTTPException(404, "Document not found")
            document_bytes(session, output, actor)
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
            _require_write_authority(session, request, workspace_id, actor, "review")
            output = session.scalar(select(MissionDocumentOutputRow).where(
                MissionDocumentOutputRow.id == str(output_id),
                MissionDocumentOutputRow.workspace_id == workspace_id,
                MissionDocumentOutputRow.mission_id == mission_id,
            ).with_for_update())
            if not output:
                raise HTTPException(404, "Document not found")
            artifact = visible_artifact(session, workspace_id, output.artifact_id, actor)
            document_bytes(session, output, actor, artifact=artifact)
            existing = session.scalar(select(MissionDocumentReviewRow).where(
                MissionDocumentReviewRow.workspace_id == workspace_id,
                MissionDocumentReviewRow.request_key == str(payload.request_id),
            ))
            if existing:
                if (existing.output_id != output.id or existing.expected_revision != payload.expected_revision or
                        existing.artifact_sha256 != payload.expected_sha256 or
                        existing.review_version != payload.expected_review_version + 1 or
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
