"""Reconcile recipient-reviewed Task interactions without fabricating delivery."""
from __future__ import annotations

import logging
import os
from agentic_company.secrets import database_url as resolve_database_url
import time

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    AgentProfileRow, CollaborationRequestRow, MissionOwnerRow, MissionTaskRow,
    MissionTaskEventRow, TaskDelegationReturnRow, TaskInteractionRow, make_session_factory,
)
from agentic_company.mission_tasks import (
    MAX_DELEGATION_HOPS, MAX_TASKS, approved_mission, delegated_child_evidence,
    delegation_depth,
    delegation_return_digest, event, lock_task_graph, move,
    require_task_contract, require_inheritable_delegation,
)

LOG = logging.getLogger("agentic_company.task_interaction_worker")


def process_interaction_one(factory: sessionmaker) -> bool:
    with factory.begin() as session:
        link = session.scalar(select(TaskInteractionRow).join(
            CollaborationRequestRow,
            CollaborationRequestRow.id == TaskInteractionRow.collaboration_id,
        ).where(
            TaskInteractionRow.state == "waiting",
            CollaborationRequestRow.state.in_(["accepted", "declined"]),
        ).order_by(TaskInteractionRow.created_at, TaskInteractionRow.collaboration_id)
         .with_for_update(of=TaskInteractionRow, skip_locked=True).limit(1))
        if link is None:
            return False
        request = session.get(CollaborationRequestRow, link.collaboration_id)
        task = session.get(MissionTaskRow, link.task_id)

        def invalid(reason: str) -> bool:
            link.state = "invalid"
            link.error_code = reason
            return True

        if not request or not task:
            return invalid("TASK_INTERACTION_MISSING")
        try:
            _, plan_sha = approved_mission(session, link.workspace_id, link.mission_id)
        except HTTPException:
            return invalid("PLAN_NO_LONGER_APPROVED")
        if (task.workspace_id != link.workspace_id or task.mission_id != link.mission_id or
                task.plan_sha256 != plan_sha or request.workspace_id != link.workspace_id or
                request.mission_id != link.mission_id or
                request.from_agent_id != link.expected_owner_agent_id or
                task.owner_agent_id != link.expected_owner_agent_id or
                task.state in {"reviewed", "cancelled"}):
            return invalid("TASK_INTERACTION_SCOPE_CHANGED")
        if request.state == "declined":
            link.state = "declined"
            return True
        if request.state != "accepted":
            return False

        recipient = session.get(AgentProfileRow, request.to_agent_id)
        if not recipient or not recipient.enabled or recipient.workspace_id != link.workspace_id:
            return invalid("TASK_RECIPIENT_DISABLED")

        if request.kind == "handoff":
            owner = session.get(MissionOwnerRow, link.mission_id)
            if (not owner or owner.agent_id != recipient.id or
                    task.owner_agent_id != link.expected_owner_agent_id):
                return invalid("TASK_HANDOFF_NO_LONGER_AUTHORIZED")
            move(session, task, task.version, "task_handoff_accepted",
                 owner_agent_id=recipient.id)
            link.state = "applied"
        elif request.kind == "delegate":
            if task.owner_agent_id != link.expected_owner_agent_id:
                return invalid("TASK_DELEGATION_OWNER_CHANGED")
            lock_task_graph(session, link.mission_id)
            try:
                require_task_contract(session, task, plan_sha)
                require_inheritable_delegation(session, task)
                depth = delegation_depth(session, task)
            except HTTPException:
                return invalid("TASK_DELEGATION_LINEAGE_INVALID")
            if depth >= MAX_DELEGATION_HOPS or request.hops != depth + 1:
                return invalid("TASK_DELEGATION_DEPTH_EXCEEDED")
            number = len(session.scalars(select(MissionTaskRow.id).where(
                MissionTaskRow.mission_id == link.mission_id,
            ).limit(MAX_TASKS)).all())
            if number >= MAX_TASKS:
                return invalid("TASK_LIMIT_REACHED")
            # Child work has its own accountable owner, and still requires
            # dispatch/QA/independent review. Parent is NOT automatically done.
            child = MissionTaskRow(
                workspace_id=link.workspace_id, mission_id=link.mission_id,
                plan_sha256=plan_sha,
                contract_revision=task.contract_revision, contract_sha256=task.contract_sha256,
                task_key="delegate-" + request.id.replace("-", "")[:14],
                title=request.purpose[:160], expected_result=request.expected_result[:600],
                owner_agent_id=recipient.id, state="pending", attempts=0, version=1,
            )
            session.add(child)
            session.flush()
            event(session, child, "delegated_child_created", None)
            link.child_task_id = child.id
            link.state = "child_created"
        elif request.kind in {"escalate", "report"}:
            # An acknowledged managerial decision is not approval to run tools.
            link.state = "acknowledged"
        else:
            return invalid("UNSUPPORTED_TASK_INTERACTION")
        link.error_code = None
        return True


def reconcile_delegated_return(factory: sessionmaker) -> bool:
    """Persist one evidence-bound child return, without self-review of parent.

    A real child advisory run, human review and exact worker trace are required.
    Once issued, the receipt is immutable and live validation catches tampering.
    """
    with factory.begin() as session:
        link = session.scalar(select(TaskInteractionRow).where(
            TaskInteractionRow.state == "child_created",
            TaskInteractionRow.child_task_id.in_(select(MissionTaskRow.id).where(
                MissionTaskRow.state == "reviewed",
            )),
        ).order_by(TaskInteractionRow.created_at, TaskInteractionRow.collaboration_id)
         .with_for_update(skip_locked=True).limit(1))
        if link is None:
            return False
        parent = session.get(MissionTaskRow, link.task_id)
        child = session.get(MissionTaskRow, link.child_task_id)

        def invalid(reason: str) -> bool:
            link.state = "invalid"
            link.error_code = reason
            return True

        try:
            _, plan = approved_mission(session, link.workspace_id, link.mission_id)
        except HTTPException:
            return invalid("DELEGATED_PLAN_NOT_APPROVED")
        if (parent is None or child is None or
                parent.plan_sha256 != plan or child.plan_sha256 != plan or
                parent.state in {"reviewed", "cancelled"}):
            return invalid("DELEGATED_RETURN_SCOPE_CHANGED")
        proof = delegated_child_evidence(session, link, child)
        if proof is None:
            return invalid("DELEGATED_CHILD_EVIDENCE_INVALID")
        if session.get(TaskDelegationReturnRow, link.collaboration_id):
            return invalid("DELEGATED_RETURN_ALREADY_EXISTS")
        receipt = TaskDelegationReturnRow(
            collaboration_id=link.collaboration_id,
            workspace_id=link.workspace_id,
            mission_id=link.mission_id,
            parent_task_id=parent.id,
            child_task_id=child.id,
            child_owner_agent_id=child.owner_agent_id,
            child_review_version=child.version,
            evidence_ref_id=child.evidence_ref_id,
            evidence_sha256=proof,
            receipt_sha256=delegation_return_digest(link, child),
        )
        session.add(receipt)
        link.state = "returned"
        link.error_code = None
        session.add(MissionTaskEventRow(
            workspace_id=parent.workspace_id, mission_id=parent.mission_id,
            task_id=parent.id, from_state=parent.state, to_state=parent.state,
            version=parent.version, event_kind="delegated_child_evidence_returned",
            evidence_sha256=receipt.receipt_sha256,
        ))
        return True


def process_one(factory: sessionmaker) -> bool:
    """Reconcile a completed child return or the next recipient interaction."""
    return reconcile_delegated_return(factory) or process_interaction_one(factory)


from agentic_company.worker_observation import observed_worker


@observed_worker('interactions', None)
def main() -> None:
    logging.basicConfig(level=logging.INFO)
    url = resolve_database_url()
    if not url.startswith("postgresql"):
        raise RuntimeError("Task interaction worker requires PostgreSQL")
    engine, factory = make_session_factory(url, expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
    try:
        LOG.info("Task collaboration reconciler ready; no autonomous approval")
        while True:
            if not process_one(factory):
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
