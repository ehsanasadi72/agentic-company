"""Small, durable planning worker. No shell, Git, deployment or tools.

Local single-owner MVP. A worker claims one queued planning job atomically, then
runs a real LangGraph planner with a persistent PostgreSQL checkpoint. A lease
and random claim token fence late results from stale workers. Expired jobs are
interrupted, not silently retried (which could double-charge model calls).
"""

import logging
import hashlib
import json
import os
from agentic_company.secrets import database_url as resolve_database_url
import time
from datetime import datetime, timedelta, timezone
from typing import Callable
from uuid import uuid4

from pydantic import ValidationError
from sqlalchemy import and_, or_, select, update
from sqlalchemy.orm import sessionmaker

from agentic_company.db import MissionPlanningJobRow, MissionRow, WorkspaceRow, make_session_factory
from agentic_company.mission_graph import PlanDraft, run_postgres_plan
from agentic_company.mission_plan_model import plan_model_outcomes
from agentic_company.missions_api import MAX_PLAN_ATTEMPTS
from agentic_company.plan_revisions import PlanRevisionRow

log = logging.getLogger(__name__)
LEASE_SECONDS = 120
MODEL_OUTCOME_ERRORS = {
    "unknown": "PLAN_MODEL_OUTCOME_UNKNOWN",
    "invalid": "PLAN_MODEL_LINK_INVALID",
    "unavailable": "PLAN_MODEL_OUTPUT_UNAVAILABLE",
}


def _attempt_outcome(session, *, next_attempt: bool = False):
    outcomes = plan_model_outcomes(session)
    attempt = MissionRow.attempts + 1 if next_attempt else MissionRow.attempts
    return outcomes, and_(outcomes.c.workspace_id == MissionRow.workspace_id,
                          outcomes.c.mission_id == MissionRow.id, outcomes.c.attempt == attempt)


def recover_expired(factory: sessionmaker, *, now: datetime | None = None) -> int:
    """Mark ambiguous unfinished LLM runs interrupted; require explicit retry."""
    now = now or datetime.now(timezone.utc)
    with factory.begin() as session:
        outcomes, same_attempt = _attempt_outcome(session)
        ids = session.scalars(
            select(MissionPlanningJobRow.mission_id).where(
                MissionPlanningJobRow.state == "running",
                MissionPlanningJobRow.lease_until < now,
            )
        ).all()
        for mission_id in ids:
            managed = session.scalar(select(outcomes.c.attempt).select_from(MissionRow).join(
                outcomes, same_attempt).where(MissionRow.id == mission_id)) is not None
            changed = session.execute(
                update(MissionPlanningJobRow)
                .where(MissionPlanningJobRow.mission_id == mission_id,
                       MissionPlanningJobRow.state == "running",
                       MissionPlanningJobRow.lease_until < now)
                .values(state="queued" if managed else "interrupted",
                        claim_token=None, lease_until=None, updated_at=now)
            )
            if changed.rowcount != 1:
                continue
            mission_update = update(MissionRow).where(MissionRow.id == mission_id, MissionRow.state == "planning")
            if managed:
                # Only validation was leased. Re-read the same paid attempt.
                session.execute(mission_update.values(state="queued", attempts=MissionRow.attempts - 1,
                                                       updated_at=now))
            else:
                session.execute(mission_update.values(state="interrupted", error_code="INTERRUPTED", updated_at=now))
            session.execute(update(PlanRevisionRow).where(
                PlanRevisionRow.mission_id == mission_id, PlanRevisionRow.state == "running")
                .values(state="queued" if managed else "interrupted"))
        return len(ids)


def claim_job(factory: sessionmaker, *, now: datetime | None = None) -> tuple[str, str, str, str, str, str] | None:
    """CAS claim prevents duplicate dispatch across cooperating worker processes."""
    now = now or datetime.now(timezone.utc)
    with factory.begin() as session:
        outcomes, next_attempt = _attempt_outcome(session, next_attempt=True)
        job_id = session.scalar(
            select(MissionPlanningJobRow.mission_id)
            .join(MissionRow, and_(MissionRow.id == MissionPlanningJobRow.mission_id,
                                  MissionRow.workspace_id == MissionPlanningJobRow.workspace_id))
            .outerjoin(outcomes, next_attempt)
            .where(MissionPlanningJobRow.state == "queued",
                   or_(outcomes.c.attempt.is_(None), outcomes.c.outcome != "pending"))
            .order_by(MissionPlanningJobRow.created_at, MissionPlanningJobRow.mission_id)
            .limit(1)
        )
        if job_id is None:
            return None
        token = str(uuid4())
        changed = session.execute(
            update(MissionPlanningJobRow)
            .where(MissionPlanningJobRow.mission_id == job_id, MissionPlanningJobRow.state == "queued")
            .values(state="running", claim_token=token,
                    lease_until=now + timedelta(seconds=LEASE_SECONDS), updated_at=now)
        )
        if changed.rowcount != 1:
            return None
        updated = session.execute(
            update(MissionRow)
            .where(MissionRow.id == job_id, MissionRow.state == "queued",
                   MissionRow.attempts < MAX_PLAN_ATTEMPTS)
            .values(state="planning", attempts=MissionRow.attempts + 1, updated_at=now)
        )
        if updated.rowcount != 1:
            session.execute(
                update(MissionPlanningJobRow).where(MissionPlanningJobRow.mission_id == job_id)
                .values(state="invalid", claim_token=None, lease_until=None, updated_at=now)
            )
            return None
        mission = session.get(MissionRow, job_id)
        workspace = session.get(WorkspaceRow, mission.workspace_id)
        if workspace is None:
            raise RuntimeError("MISSION_WORKSPACE_MISSING")
        revision = session.scalar(select(PlanRevisionRow).where(
            PlanRevisionRow.mission_id == job_id, PlanRevisionRow.workspace_id == mission.workspace_id,
            PlanRevisionRow.state == "queued").order_by(PlanRevisionRow.number.desc()).limit(1))
        if revision:
            if (not mission.proposal_json or
                    hashlib.sha256(mission.proposal_json.encode()).hexdigest() != revision.source_sha256):
                session.execute(update(MissionPlanningJobRow).where(
                    MissionPlanningJobRow.mission_id == job_id).values(state="invalid",
                    claim_token=None, lease_until=None, updated_at=now))
                session.execute(update(MissionRow).where(MissionRow.id == job_id)
                    .values(state="revision_failed", error_code="PLAN_SOURCE_CHANGED", updated_at=now))
                revision.state = "failed"
                return None
            revision.state = "running"
            objective = json.dumps({"objective": mission.objective,
                "prior_plan": json.loads(revision.source_json),
                "human_clarifications": json.loads(revision.answers_json)},
                ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            thread_id = f"{job_id}:revision:{revision.number}"
        else:
            objective, thread_id = mission.objective, job_id
        return (job_id, token, mission.workspace_id, objective, workspace.name, thread_id)


def finalize_job(factory: sessionmaker, mission_id: str, token: str, *, proposal: PlanDraft | None,
                 error_code: str | None = None, now: datetime | None = None) -> bool:
    """Fenced and atomic: a stale worker cannot overwrite a recovered mission."""
    now = now or datetime.now(timezone.utc)
    with factory.begin() as session:
        job_updated = session.execute(
            update(MissionPlanningJobRow)
            .where(MissionPlanningJobRow.mission_id == mission_id,
                   MissionPlanningJobRow.state == "running",
                   MissionPlanningJobRow.claim_token == token,
                   MissionPlanningJobRow.lease_until >= now)
            .values(state="completed", claim_token=None, lease_until=None, updated_at=now)
        )
        if job_updated.rowcount != 1:
            return False
        revision = session.scalar(select(PlanRevisionRow).where(
            PlanRevisionRow.mission_id == mission_id,
            PlanRevisionRow.state == "running").order_by(PlanRevisionRow.number.desc()).limit(1))
        if proposal is not None and revision and proposal.model_dump_json() == revision.source_json:
            proposal, error_code = None, "PLAN_REVISION_UNCHANGED"
        if proposal is not None:
            proposal_json = proposal.model_dump_json()
            values = dict(state="proposed", proposal_json=proposal_json, error_code=None, updated_at=now)
            if revision:
                revision.result_json = proposal_json
                revision.result_sha256 = hashlib.sha256(proposal_json.encode()).hexdigest()
                revision.state = "completed"
        else:
            if revision:
                revision.state = "failed"
                values = dict(state="revision_failed", error_code=error_code or "PLANNING_FAILED", updated_at=now)
            else:
                values = dict(state="blocked" if error_code in {
                    "MODEL_NOT_CONFIGURED", "MISSION_CHECKPOINT_REQUIRES_POSTGRES", "CHECKPOINT_NOT_READY",
                    "PLAN_MODEL_OUTCOME_UNKNOWN", "PLAN_MODEL_LINK_INVALID",
                } else "failed", proposal_json=None, error_code=error_code or "PLANNING_FAILED", updated_at=now)
        condition = (MissionRow.id == mission_id, MissionRow.state == "planning")
        if revision:
            condition += (MissionRow.workspace_id == revision.workspace_id,
                          MissionRow.proposal_json == revision.source_json)
        mission_updated = session.execute(update(MissionRow).where(*condition).values(**values))
        if mission_updated.rowcount != 1:
            session.rollback()
            return False
        return True


def process_one(factory: sessionmaker, database_url: str, *,
                runner: Callable[[str, str, str], dict] | None = None) -> bool:
    """Execute at most one job; injectable deterministic runner ONLY for tests."""
    recover_expired(factory)
    claim = claim_job(factory)
    if claim is None:
        return False
    mission_id, token, workspace_id, objective, workspace_name, thread_id = claim
    with factory() as session:
        outcomes, same_attempt = _attempt_outcome(session)
        model = session.execute(select(outcomes.c.outcome, outcomes.c.draft_text)
            .select_from(MissionRow).join(MissionPlanningJobRow, and_(
                MissionPlanningJobRow.mission_id == MissionRow.id,
                MissionPlanningJobRow.workspace_id == MissionRow.workspace_id))
            .outerjoin(outcomes, same_attempt)
            .where(MissionRow.id == mission_id, MissionRow.workspace_id == workspace_id,
                   MissionPlanningJobRow.claim_token == token)).one_or_none()
    if model is None:
        return True
    if model.outcome:
        proposal = None
        code = MODEL_OUTCOME_ERRORS.get(model.outcome, "PLAN_MODEL_LINK_INVALID")
        if model.outcome == "ready":
            try:
                proposal = PlanDraft.model_validate_json(model.draft_text)
                if not proposal.tasks:
                    proposal = None
            except ValidationError:
                pass
            code = None if proposal else "PLAN_MODEL_OUTPUT_INVALID"
        if not finalize_job(factory, mission_id, token, proposal=proposal, error_code=code):
            log.warning("Discarded stale planning result for mission %s", mission_id)
        return True
    try:
        proposal_data = (
            runner(mission_id, objective, workspace_name) if runner is not None
            else run_postgres_plan(database_url, thread_id, objective, workspace_name)
        )
        proposal = PlanDraft.model_validate(proposal_data)
        success = finalize_job(factory, mission_id, token, proposal=proposal)
    except Exception as exc:
        # No raw exception messages in business state or log; provider errors
        # could include headers, prompts or credentials.
        recognized = {"MODEL_NOT_CONFIGURED", "MISSION_CHECKPOINT_REQUIRES_POSTGRES", "CHECKPOINT_NOT_READY"}
        code = str(exc) if isinstance(exc, RuntimeError) and str(exc) in recognized else "PLANNING_FAILED"
        success = finalize_job(factory, mission_id, token, proposal=None, error_code=code)
    if not success:
        log.warning("Discarded stale planning result for mission %s", mission_id)
    return True


from agentic_company.worker_observation import observed_worker


@observed_worker('planner', 'AGENTIC_COMPANY_PLANNER')
def main() -> None:
    logging.basicConfig(level=logging.INFO)
    url = resolve_database_url("")
    if not url or not url.startswith("postgresql"):
        raise RuntimeError("Mission worker requires a PostgreSQL DATABASE_URL")
    engine, factory = make_session_factory(url, expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
    log.info("Agentic Company mission planner worker started (no shell or repository tools)")
    try:
        while True:
            if not process_one(factory, url):
                time.sleep(2)
    except KeyboardInterrupt:
        log.info("Agentic Company mission planner worker stopped")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
