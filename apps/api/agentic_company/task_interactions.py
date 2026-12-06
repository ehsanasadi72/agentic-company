"""Scoped Task collaboration contracts for Delegate, Handoff, Escalate and Report.

Requests are not Agent execution or approval. Only recipient responses and an
independent DB-only reconciler can create a delegation child or apply a handoff.
"""
from __future__ import annotations

import json
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal
from agentic_company.task_document_returns import (
    DocumentReturnCreate, record_document_return, verified_document_return,
)

from agentic_company.db import (
    CollaborationRequestRow, MissionOwnerRow, OrganizationRelationRow,
    TaskInteractionRow,
)
from agentic_company.mission_tasks import (
    MAX_DELEGATION_HOPS, agent_or_409, approved_mission, delegation_depth,
    event, lock_task_graph, task_or_404,
    verified_delegation_return, require_task_contract, require_inheritable_delegation,
)

KINDS = {"delegate", "handoff", "escalate", "report"}
REQUIRED_RELATION = {
    "delegate": {"delegates_to"},
    "escalate": {"reports_to", "escalates_to"},
    "report": {"reports_to", "peers"},
}


class TaskInteractionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    request_key: str = Field(min_length=6, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    to_agent_id: str
    kind: Literal["delegate", "handoff", "escalate", "report"]
    purpose: str = Field(min_length=10, max_length=800)
    expected_result: str = Field(min_length=10, max_length=800)


def interaction_view(session: Session, link: TaskInteractionRow, *, actor=None) -> dict:
    request = session.get(CollaborationRequestRow, link.collaboration_id)
    receipt = verified_delegation_return(session, link)
    document_return = verified_document_return(session, link, actor) if receipt is None and actor else None
    return {
        "task_id": link.task_id, "collaboration_id": link.collaboration_id,
        "kind": request.kind if request else None,
        "to_agent_id": request.to_agent_id if request else None,
        "request_state": request.state if request else "missing",
        "state": link.state, "child_task_id": link.child_task_id,
        "error_code": link.error_code,
        "response": request.response if request else None,
        "return_status": (
            "verified" if receipt or document_return else
            "stale" if link.state == "returned" else
            "awaiting_child_review" if link.state == "child_created" else None
        ),
        "child_return": {
            "child_task_id": receipt.child_task_id,
            "evidence_kind": "consultation",
            "evidence_sha256": receipt.evidence_sha256,
            "evidence_ref_id": receipt.evidence_ref_id,
            "review_version": receipt.child_review_version,
            "receipt_sha256": receipt.receipt_sha256,
            "release_ready": False,
        } if receipt else document_return,
    }


def register_task_interaction_routes(app: FastAPI, factory: sessionmaker) -> None:
    base = "/api/workspaces/{wid}/missions/{mid}/tasks/{tid}/interactions"

    @app.get(base)
    def list_task_interactions(wid: str, mid: str, tid: str, request: Request):
        with factory() as session:
            task_or_404(session, wid, mid, tid)
            links = session.scalars(select(TaskInteractionRow).where(
                TaskInteractionRow.workspace_id == wid,
                TaskInteractionRow.mission_id == mid,
                TaskInteractionRow.task_id == tid,
            ).order_by(TaskInteractionRow.created_at, TaskInteractionRow.collaboration_id)).all()
            return [interaction_view(session, item, actor=principal(request)) for item in links]

    @app.post(base + "/{collaboration_id}/document-return", status_code=201)
    def return_document(wid: str, mid: str, tid: str, collaboration_id: str,
                        body: DocumentReturnCreate, request: Request):
        return record_document_return(factory, wid, mid, tid, collaboration_id, body, request)

    @app.post(base, status_code=202)
    def create_task_interaction(wid: str, mid: str, tid: str, body: TaskInteractionCreate):
        with factory() as session:
            _, sha = approved_mission(session, wid, mid)
            lock_task_graph(session, mid)
            task = task_or_404(session, wid, mid, tid)
            if (task.plan_sha256 != sha or task.state not in
                    {"pending", "active", "review_ready", "needs_changes"} or
                    task.version != body.expected_version or not task.owner_agent_id):
                raise HTTPException(409, "Current accountable Task owner and version required")
            require_task_contract(session, task, sha)
            actor = agent_or_409(session, wid, task.owner_agent_id)
            recipient = agent_or_409(session, wid, body.to_agent_id)
            if actor.id == recipient.id:
                raise HTTPException(422, "Self-interaction is not allowed")
            purpose = body.purpose.strip()
            expected = body.expected_result.strip()
            if len(purpose) < 10 or len(expected) < 10:
                raise HTTPException(422, "Purpose and deliverable must contain real details")
            existing = session.scalar(select(CollaborationRequestRow).where(
                CollaborationRequestRow.workspace_id == wid,
                CollaborationRequestRow.request_key == body.request_key,
            ))
            if existing:
                link = session.get(TaskInteractionRow, existing.id)
                if (link and link.task_id == tid and link.mission_id == mid and
                        existing.from_agent_id == actor.id and
                        existing.to_agent_id == recipient.id and
                        existing.kind == body.kind and existing.purpose == purpose and
                        existing.expected_result == expected):
                    return interaction_view(session, link)
                raise HTTPException(409, "Collaboration request key already belongs to another action")
            hops = 1
            if body.kind == "delegate":
                require_inheritable_delegation(session, task)
                depth = delegation_depth(session, task)
                if depth >= MAX_DELEGATION_HOPS:
                    raise HTTPException(409, "Delegation hop limit reached")
                hops = depth + 1
            if body.kind == "handoff":
                owner = session.get(MissionOwnerRow, mid)
                if not owner or owner.agent_id != actor.id:
                    raise HTTPException(409, "Handoff must come from current Mission owner")
            else:
                permitted = session.scalar(select(OrganizationRelationRow.id).where(
                    OrganizationRelationRow.workspace_id == wid,
                    OrganizationRelationRow.source_id == actor.id,
                    OrganizationRelationRow.target_id == recipient.id,
                    OrganizationRelationRow.kind.in_(REQUIRED_RELATION[body.kind]),
                ))
                if not permitted:
                    raise HTTPException(409, "Configured collaboration relationship required")
            waiting = session.scalars(select(TaskInteractionRow).where(
                TaskInteractionRow.task_id == tid, TaskInteractionRow.state == "waiting",
            )).all()
            if len(waiting) >= 4:
                raise HTTPException(409, "Too many unresolved Task interactions")
            row = CollaborationRequestRow(
                workspace_id=wid, mission_id=mid, from_agent_id=actor.id,
                to_agent_id=recipient.id, parent_id=None, kind=body.kind,
                request_key=body.request_key, purpose=purpose,
                expected_result=expected, hops=hops, state="pending",
            )
            session.add(row)
            session.flush()
            link = TaskInteractionRow(
                collaboration_id=row.id, task_id=tid, workspace_id=wid,
                mission_id=mid, expected_owner_agent_id=actor.id,
                state="waiting",
            )
            session.add(link)
            event(session, task, "task_" + body.kind + "_requested", task.state)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent Task interaction conflict") from None
            return interaction_view(session, link)
