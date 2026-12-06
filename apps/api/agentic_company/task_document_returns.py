"""Human-authorized typed document returns on the existing delegation lineage.

The API may read current reviewed documents; advisory/interaction workers must
not gain document content or new authority. The return is an immutable
reference, never Task completion, functional QA or external publication.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from agentic_company.conversations import principal
from agentic_company.db import (
    CollaborationRequestRow, MissionTaskEventRow, MissionTaskRow, OrganizationRelationRow,
    TaskDelegationReturnRow, TaskInteractionRow,
)
from agentic_company.mission_delivery_models import (
    MissionDocumentOutputRow, MissionDocumentReviewRow, TaskDocumentReturnRow,
)
from agentic_company.security_models import WorkspaceMemberRow

MAX_RETURN_BYTES = 8192
MAX_RETURN_GENERATIONS = 12


class DocumentReturnCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    parent_version: int = Field(ge=1)
    child_version: int = Field(ge=1)
    output_id: UUID
    expected_revision: int = Field(ge=1)
    expected_review_version: int = Field(ge=1)
    expected_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    confirm: Literal[True]


def _canonical(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                     separators=(",", ":"), allow_nan=False).encode("utf-8")
    if len(raw) > MAX_RETURN_BYTES:
        raise ValueError("Document return exceeds its receipt bound")
    return raw


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _reviewer_current(session, wid, actor):
    if actor == "local-operator":
        return True
    member = session.get(WorkspaceMemberRow, (wid, actor), populate_existing=True)
    return bool(member and member.role in {"reviewer", "admin"})


def latest_document_return(session, link):
    return session.scalar(select(TaskDocumentReturnRow).where(
        TaskDocumentReturnRow.workspace_id == link.workspace_id,
        TaskDocumentReturnRow.mission_id == link.mission_id,
        TaskDocumentReturnRow.parent_task_id == link.task_id,
        TaskDocumentReturnRow.child_task_id == link.child_task_id,
        TaskDocumentReturnRow.collaboration_id == link.collaboration_id,
    ).order_by(TaskDocumentReturnRow.generation.desc()).limit(1).execution_options(populate_existing=True))


def _envelope(session, link, output_id, actor, issuer, generation, parent_version, child_version, request_key):
    from agentic_company.mission_tasks import (
        agent_or_409, approved_mission, delegation_depth, delegation_projects,
        outstanding_delegated_children, require_task_contract,
    )
    from agentic_company.task_evidence_policy import reviewed_document
    from agentic_company.project_scope import require_project_executor

    parent = session.get(MissionTaskRow, link.task_id, populate_existing=True)
    child = session.get(MissionTaskRow, link.child_task_id, populate_existing=True)
    request = session.get(CollaborationRequestRow, link.collaboration_id, populate_existing=True)
    if (link.state not in {"child_created", "returned"} or not parent or not child or
            not request or parent.id == child.id or
            request.workspace_id != link.workspace_id or request.mission_id != link.mission_id or
            request.kind != "delegate" or request.state != "accepted" or
            request.from_agent_id != link.expected_owner_agent_id or
            request.to_agent_id != child.owner_agent_id or
            parent.workspace_id != link.workspace_id or parent.mission_id != link.mission_id or
            child.workspace_id != link.workspace_id or child.mission_id != link.mission_id or
            parent.owner_agent_id != link.expected_owner_agent_id or
            parent.state not in {"active", "review_ready", "reviewed"} or
            child.state not in {"active", "review_ready", "reviewed"} or
            parent.attempts < 1 or child.attempts < 1 or
            type(parent_version) is not int or not 1 <= parent_version <= parent.version or
            child.version != child_version or
            not _reviewer_current(session, link.workspace_id, issuer)):
        raise HTTPException(409, "Current accepted delegation and exact Task generations required")
    _, plan_sha = approved_mission(session, link.workspace_id, link.mission_id)
    if (parent.plan_sha256 != plan_sha or child.plan_sha256 != plan_sha or
            parent.contract_revision != child.contract_revision or
            parent.contract_sha256 != child.contract_sha256):
        raise HTTPException(409, "Delegation plan or contract changed")
    require_task_contract(session, parent, plan_sha)
    require_task_contract(session, child, plan_sha)
    agent_or_409(session, link.workspace_id, parent.owner_agent_id)
    agent_or_409(session, link.workspace_id, child.owner_agent_id)
    relation = session.scalar(select(OrganizationRelationRow.id).where(
        OrganizationRelationRow.workspace_id == link.workspace_id,
        OrganizationRelationRow.source_id == parent.owner_agent_id,
        OrganizationRelationRow.target_id == child.owner_agent_id,
        OrganizationRelationRow.kind == "delegates_to",
    ).limit(1))
    if not relation or delegation_depth(session, child) != request.hops:
        raise HTTPException(409, "Delegation relationship or lineage changed")
    projects = delegation_projects(session, parent)
    if len(projects) > 1 or delegation_projects(session, child) != projects:
        raise HTTPException(409, "Delegation Project changed")
    for project_id in projects:
        require_project_executor(session, link.workspace_id, project_id, actor)
        require_project_executor(session, link.workspace_id, project_id, issuer)
    if outstanding_delegated_children(session, child, actor=actor):
        raise HTTPException(409, "Child has outstanding delegated work")
    proof = reviewed_document(session, child, actor, projects=projects)
    if not proof or proof["output_id"] != output_id:
        raise HTTPException(409, "Current independently reviewed shared child document required")
    output = session.get(MissionDocumentOutputRow, output_id, populate_existing=True)
    review = session.scalar(select(MissionDocumentReviewRow).where(
        MissionDocumentReviewRow.workspace_id == link.workspace_id,
        MissionDocumentReviewRow.output_id == output_id,
        MissionDocumentReviewRow.review_version == proof["review_version"],
    ).execution_options(populate_existing=True))
    if (not output or output.task_id != child.id or not review or
            (output.created_by != "local-operator" and issuer == output.created_by) or
            not _reviewer_current(session, link.workspace_id, review.reviewer)):
        raise HTTPException(409, "Independent document review is no longer current")
    source = json.loads(output.source_refs_json)
    if not isinstance(source, dict) or not isinstance(source.get("task_delivery"), dict):
        raise HTTPException(409, "A document attached to the current child attempt is required")
    if actor != issuer and reviewed_document(session, child, issuer, projects=projects) != proof:
        raise HTTPException(409, "Issuing reviewer no longer has current document access")
    return {
        "schema_version": 1, "evidence_kind": "reviewed_document",
        "workspace_id": link.workspace_id, "mission_id": link.mission_id,
        "collaboration_id": link.collaboration_id, "generation": generation,
        "request_key": request_key, "issued_by": issuer,
        "parent_task_id": parent.id, "parent_task_version": parent_version,
        "parent_attempt": parent.attempts, "parent_owner_agent_id": parent.owner_agent_id,
        "child_task_id": child.id, "child_task_version": child.version,
        "child_attempt": child.attempts, "child_owner_agent_id": child.owner_agent_id,
        "plan_sha256": plan_sha, "contract_revision": child.contract_revision,
        "contract_sha256": child.contract_sha256, "project_ids": sorted(projects),
        "output_id": output_id, "document_revision": proof["revision"],
        "document_review_version": proof["review_version"], "document_review_id": review.id,
        "content_sha256": proof["sha256"],
        "source_manifest_sha256": _digest(output.source_refs_json.encode("utf-8")),
    }


def _verified(session, link, actor):
    if not actor or link.state != "returned" or not link.child_task_id:
        return None
    if session.get(TaskDelegationReturnRow, link.collaboration_id) is not None:
        return None
    row = latest_document_return(session, link)
    if not row or not isinstance(row.receipt_json, str) or len(row.receipt_json.encode("utf-8")) > MAX_RETURN_BYTES:
        return None
    try:
        recorded = json.loads(row.receipt_json)
        current = _envelope(
            session, link, row.output_id, actor, recorded["issued_by"], row.generation,
            recorded["parent_task_version"], recorded["child_task_version"], row.request_key,
        )
        raw = _canonical(current)
        if (row.review_version != current["document_review_version"] or
                raw.decode("utf-8") != row.receipt_json or _digest(raw) != row.receipt_sha256):
            return None
        return row, current
    except (HTTPException, ValueError, TypeError, KeyError, AttributeError):
        return None


def verified_document_return(session, link, actor):
    """Current reader/issuer and all exact descendant proof must still be authorized."""
    from agentic_company.project_scope import ProjectScopeError
    try:
        checked = _verified(session, link, actor)
    except ProjectScopeError:
        return None
    if not checked:
        return None
    row, envelope = checked
    return {
        "child_task_id": row.child_task_id, "evidence_kind": "reviewed_document",
        "evidence_ref_id": row.output_id, "evidence_sha256": envelope["content_sha256"],
        "review_version": row.review_version, "document_revision": envelope["document_revision"],
        "child_task_version": envelope["child_task_version"], "generation": row.generation,
        "receipt_sha256": row.receipt_sha256, "release_ready": False,
    }


def record_document_return(factory, wid, mid, tid, collaboration_id, body, request: Request):
    """Explicit human decision over a shared, already independently reviewed revision."""
    from agentic_company.mission_documents import _require_write_authority
    from agentic_company.mission_tasks import lock_task_graph
    from agentic_company.project_scope import ProjectScopeError

    actor = principal(request)
    with factory.begin() as session:
        _require_write_authority(session, request, wid, actor, "review")
        lock_task_graph(session, mid)
        link = session.scalar(select(TaskInteractionRow).where(
            TaskInteractionRow.workspace_id == wid, TaskInteractionRow.mission_id == mid,
            TaskInteractionRow.task_id == tid, TaskInteractionRow.collaboration_id == collaboration_id,
        ).with_for_update(skip_locked=True).execution_options(populate_existing=True))
        if not link or not link.child_task_id:
            raise HTTPException(409, "Current delegated child link unavailable; refresh")
        if session.get(TaskDelegationReturnRow, collaboration_id) is not None:
            raise HTTPException(409, "Existing advisory return cannot be replaced by a document")
        # Lock exact current Task and output generations before issuing a
        # receipt. A skipped lock is a retryable conflict, not a new return.
        locked = {task.id: task for task in session.scalars(select(MissionTaskRow).where(
            MissionTaskRow.workspace_id == wid, MissionTaskRow.mission_id == mid,
            MissionTaskRow.id.in_((tid, link.child_task_id)),
        ).order_by(MissionTaskRow.id).with_for_update(skip_locked=True).execution_options(populate_existing=True))}
        parent, child = locked.get(tid), locked.get(link.child_task_id)
        output = session.scalar(select(MissionDocumentOutputRow).where(
            MissionDocumentOutputRow.workspace_id == wid, MissionDocumentOutputRow.mission_id == mid,
            MissionDocumentOutputRow.task_id == link.child_task_id,
            MissionDocumentOutputRow.id == str(body.output_id),
        ).with_for_update(skip_locked=True).execution_options(populate_existing=True))
        if not parent or not child or not output or parent.id == child.id:
            raise HTTPException(409, "Task or document changed; refresh")
        prior = latest_document_return(session, link)
        replay = session.scalar(select(TaskDocumentReturnRow).where(
            TaskDocumentReturnRow.workspace_id == wid,
            TaskDocumentReturnRow.request_key == str(body.request_id),
        ))
        if replay:
            current = verified_document_return(session, link, actor)
            if (prior is None or prior.id != replay.id or current is None or
                    replay.output_id != str(body.output_id) or replay.review_version != body.expected_review_version):
                raise HTTPException(409, "Document return request already used or stale")
            stored = json.loads(replay.receipt_json)
            if (stored["issued_by"] != actor or stored["parent_task_version"] != body.parent_version or
                    stored["child_task_version"] != body.child_version or
                    stored["document_revision"] != body.expected_revision or
                    stored["content_sha256"] != body.expected_sha256):
                raise HTTPException(409, "Document return request differs")
            return current
        if (parent.version != body.parent_version or child.version != body.child_version or
                parent.state not in {"active", "review_ready"} or
                (link.state == "returned" and not prior)):
            raise HTTPException(409, "Parent or child changed; refresh")
        if prior and verified_document_return(session, link, actor):
            raise HTTPException(409, "Current return already verified")
        generation = 1 if prior is None else prior.generation + 1
        if generation > MAX_RETURN_GENERATIONS:
            raise HTTPException(409, "Document return revision limit reached")
        try:
            envelope = _envelope(
                session, link, str(body.output_id), actor, actor, generation,
                body.parent_version, body.child_version, str(body.request_id),
            )
        except ProjectScopeError:
            raise HTTPException(404, "Delegated document unavailable") from None
        except (ValueError, TypeError, KeyError, AttributeError):
            raise HTTPException(409, "Invalid document source evidence") from None
        if (envelope["document_revision"] != body.expected_revision or
                envelope["document_review_version"] != body.expected_review_version or
                envelope["content_sha256"] != body.expected_sha256):
            raise HTTPException(409, "Exact reviewed document revision changed")
        raw = _canonical(envelope)
        row = TaskDocumentReturnRow(
            workspace_id=wid, mission_id=mid, parent_task_id=tid, child_task_id=child.id,
            collaboration_id=collaboration_id, generation=generation,
            request_key=str(body.request_id), output_id=str(body.output_id),
            review_version=body.expected_review_version,
            receipt_json=raw.decode("utf-8"), receipt_sha256=_digest(raw),
        )
        session.add(row)
        link.state = "returned"
        link.error_code = None
        session.add(MissionTaskEventRow(
            workspace_id=wid, mission_id=mid, task_id=tid,
            from_state=parent.state, to_state=parent.state, version=parent.version,
            event_kind="delegated_document_returned", evidence_sha256=row.receipt_sha256,
        ))
        try:
            session.flush()
        except IntegrityError:
            raise HTTPException(409, "Concurrent document return; refresh") from None
        result = verified_document_return(session, link, actor)
        if result is None:
            raise HTTPException(409, "Document return changed before confirmation")
        return result
