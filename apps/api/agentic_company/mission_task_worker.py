"""Advance an active Mission Task when its specialist run produced real advice.

The worker only handles already-answered consultation records, never calls an
LLM, edits a repository, or claims functional QA. It cannot self-review a Task.
"""
from __future__ import annotations

import logging
import os
from agentic_company.secrets import database_url as resolve_database_url
import time

from fastapi import HTTPException
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    CollaborationRequestRow, CollaborationRunRow, MissionTaskConsultationRow,
    MissionTaskRow, make_session_factory,
)
from agentic_company.mission_tasks import (
    advisory_proof, approved_mission, move,
)
from agentic_company.goal_schedule_worker import process_scheduled_goal

LOG = logging.getLogger("agentic_company.task_coordinator")


def process_one(factory: sessionmaker) -> bool:
    """Exactly one DB-transactional, bounded state reconciliation per call."""
    with factory.begin() as session:
        link = session.scalar(
            select(MissionTaskConsultationRow)
            .join(CollaborationRequestRow,
                  CollaborationRequestRow.id == MissionTaskConsultationRow.collaboration_id)
            .where(
                MissionTaskConsultationRow.state == "waiting",
                or_(
                    CollaborationRequestRow.state.in_(["answered", "failed", "declined", "invalid", "cancelled", "unknown"]),
                    and_(
                        CollaborationRequestRow.state.in_(["blocked", "interrupted"]),
                        select(CollaborationRunRow.attempts).where(
                            CollaborationRunRow.collaboration_id ==
                            MissionTaskConsultationRow.collaboration_id,
                        ).scalar_subquery() >= 2,
                    ),
                ),
            )
            .order_by(MissionTaskConsultationRow.created_at, MissionTaskConsultationRow.id)
            .with_for_update(of=MissionTaskConsultationRow, skip_locked=True)
            .limit(1)
        )
        if link is None:
            return False
        task = session.get(MissionTaskRow, link.task_id)
        request = session.get(CollaborationRequestRow, link.collaboration_id)
        try:
            _, approved_hash = approved_mission(session, link.workspace_id, link.mission_id)
            if (not task or not request or task.workspace_id != link.workspace_id or
                    task.mission_id != link.mission_id or task.plan_sha256 != approved_hash or
                    task.state != "active" or not task.owner_agent_id or
                    request.workspace_id != link.workspace_id or
                    request.mission_id != link.mission_id or
                    request.from_agent_id != task.owner_agent_id or
                    request.kind != "consult"):
                raise ValueError("TASK_CONSULTATION_SCOPE_CHANGED")
            if request.state != "answered":
                link.state = "blocked"
                link.error_code = {
                    "cancelled": "CONSULTATION_CANCELLED",
                    "unknown": "CONSULTATION_OUTCOME_UNKNOWN",
                }.get(request.state, "CONSULTATION_NOT_ANSWERED")
                LOG.info("Task consultation unsuccessful: %s", link.id)
                return True
            sha = advisory_proof(session, request)
            move(session, task, task.version, "consultation_submitted",
                 state="review_ready", evidence_kind="consultation",
                 evidence_ref_id=request.id, evidence_sha256=sha,
                 review_note=None, review_level=None)
            link.state = "delivered"
            link.error_code = None
        except (HTTPException, ValueError):
            link.state = "invalid"
            link.error_code = "TASK_CONSULTATION_INVALID"
        return True


from agentic_company.worker_observation import observed_worker


@observed_worker('task_coordinator', None)
def main() -> None:
    logging.basicConfig(level=logging.INFO)
    url = resolve_database_url()
    if not url.startswith("postgresql"):
        raise RuntimeError("Task coordinator requires PostgreSQL")
    engine, factory = make_session_factory(url, expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
    LOG.info("Task coordinator started")
    try:
        mode = os.getenv("AGENTIC_COMPANY_SECURITY_MODE", "local")
        if mode not in {"local", "oidc"}:
            raise RuntimeError("Task coordinator security mode is invalid")
        next_schedule_poll = 0.0
        while True:
            worked = process_one(factory)
            if time.monotonic() >= next_schedule_poll:
                process_scheduled_goal(factory, secured=mode == "oidc")
                next_schedule_poll = time.monotonic() + 2
            if not worked:
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
