"""Durable, no-tools consultation worker for Agent-to-Agent advice.

A pending CONSULT is eligible for automated advisory work; handoff and other
authority-changing interactions never auto-accept. Technical state is fenced
from canonical collaboration business state. No silent replay after interruption.
"""
import json
import logging
import os
from agentic_company.secrets import database_url as resolve_database_url
import time
from datetime import datetime, timedelta, timezone
from typing import Callable
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from agentic_company.advisory_attempt import (PRE_SEND_TRACE, SETUP_ERRORS, advisory_dispatch_phase,
                                     read_advisory_trace)
from agentic_company.advisory_model_bridge import ADMISSION_SECONDS, MAX_PROVIDER_SECONDS, write_intent
from agentic_company.advisory_payload import advisory_messages, advisory_messages_sha256
from agentic_company.task_context_packet import build_task_packet
from agentic_company.collaboration_graph import AdvisoryAnswer, postgres_advice
from agentic_company.runtime_prompt_skills import PROMPT_SKILL_LIMIT, select_prompt_skills
from agentic_company.db import (
    AdvisoryModelHandoffRow, AgentProfileRow, CollaborationRequestRow, CollaborationRunRow,
    MissionRow, MissionTaskConsultationRow, MissionTaskRow,
    TaskInteractionRow, make_session_factory,
)
from agentic_company.mission_tasks import approved_mission, checked_rework_context, outstanding_delegated_children, verified_delegation_return
from agentic_company.project_advisory import advisory_projects, task_for_consultation
from agentic_company.project_scope_models import AdvisoryProjectScopeRow

LOG = logging.getLogger("agentic_company.collaboration_worker")
LEASE_SECONDS = 120
MAX_ATTEMPTS = 2


def now():
    return datetime.now(timezone.utc)


def checked_parent_return(session, request: CollaborationRequestRow,
                          task_link: MissionTaskConsultationRow, *, inspection=False) -> dict:
    """Recheck a human-selected child receipt before model send and result commit."""
    return_link = session.get(TaskInteractionRow, task_link.delegation_return_id)
    if (not return_link or task_link.collaboration_id != request.id or
            task_link.workspace_id != request.workspace_id or
            task_link.mission_id != request.mission_id or
            return_link.workspace_id != request.workspace_id or
            return_link.mission_id != request.mission_id or
            return_link.task_id != task_link.task_id):
        raise ValueError("DELEGATED_RETURN_INVALID")
    parent = session.get(MissionTaskRow, task_link.task_id)
    receipt = verified_delegation_return(session, return_link)
    if (not parent or (not inspection and parent.state != "active") or
            parent.owner_agent_id != request.from_agent_id or receipt is None or
            outstanding_delegated_children(session, parent)):
        raise ValueError("DELEGATED_RETURN_INVALID")
    child_request = session.get(CollaborationRequestRow, receipt.evidence_ref_id)
    answer = child_request.response if child_request else None
    if not answer or len(answer) > 2500 or "\x00" in answer:
        raise ValueError("DELEGATED_RETURN_INVALID")
    return {"child_task_id": receipt.child_task_id,
            "receipt_sha256": receipt.receipt_sha256, "answer": answer}


def _load_advisory_context(session, request: CollaborationRequestRow, agent: AgentProfileRow, *,
                           inspection=False) -> dict:
    """Reconstruct context; inspection relaxes lifecycle only, never source integrity.

    The read caller must independently authorize the exact task, consultation,
    and Run before comparing the reconstructed digest to the committed handoff.
    Worker admission retains its active/waiting requirements.
    """
    task_link = session.scalar(select(MissionTaskConsultationRow).where(
        MissionTaskConsultationRow.collaboration_id == request.id,
        MissionTaskConsultationRow.workspace_id == request.workspace_id))
    task_packet = None
    if task_link:
        task = session.get(MissionTaskRow, task_link.task_id)
        try:
            approved, plan = approved_mission(session, task_link.workspace_id, task_link.mission_id)
        except HTTPException:
            raise ValueError("TASK_CONSULTATION_SCOPE_CHANGED") from None
        if (not task or task.workspace_id != request.workspace_id or task.mission_id != request.mission_id or
                task.plan_sha256 != plan or task.owner_agent_id != request.from_agent_id or
                (not inspection and (task.state != "active" or task_link.state != "waiting"))):
            raise ValueError("TASK_CONSULTATION_SCOPE_CHANGED")
        if task_link.context_packet_version is not None:
            task_packet = build_task_packet(session, request, task_link, task, approved, plan)
    returned = checked_parent_return(session, request, task_link, inspection=inspection) if task_link and task_link.delegation_return_id else None
    rework = checked_rework_context(session, request, task_link, inspection=inspection) if task_link and task_link.review_version else None
    revisions, skill_selection = select_prompt_skills(session, agent, "consultation")
    selected_skills = [{"slug": revision.slug, "version": revision.version,
                        "content_sha256": revision.content_sha256, "instructions": manifest.instructions}
                       for revision, manifest, _ in revisions]
    mission = session.get(MissionRow, request.mission_id) if request.mission_id else None
    if request.mission_id and (mission is None or mission.workspace_id != request.workspace_id):
        raise ValueError("ADVISORY_CONTEXT_INVALID")
    capabilities = json.loads(agent.capabilities_json)
    if not isinstance(capabilities, list) or any(not isinstance(item, str) for item in capabilities):
        raise ValueError("ADVISORY_CONTEXT_INVALID")
    return {
        "purpose": request.purpose,
        "expected_result": request.expected_result,
        "specialist_role": agent.role,
        "capabilities": capabilities,
        "mission_objective": mission.objective if mission else "",
        "active_skills": selected_skills,
        "skill_selection": skill_selection,
        "delegated_return": returned,
        "rework": rework,
        "task_context_packet": task_packet,
    }


def recover_expired(factory: sessionmaker, *, current=None) -> int:
    current = current or now()
    answered = []
    with factory.begin() as session:
        expired = session.scalars(select(CollaborationRunRow).where(
            CollaborationRunRow.state == "running",
            CollaborationRunRow.lease_until < current,
        ).with_for_update(skip_locked=True)).all()
        for item in expired:
            unsent = advisory_dispatch_phase(item.trace_json) == "prepared"
            if item.claim_token:
                transfer = session.get(AdvisoryModelHandoffRow, item.claim_token)
                if transfer and transfer.workspace_id == item.workspace_id and transfer.collaboration_id == item.collaboration_id:
                    if transfer.state in {"completed", "invalid"}:
                        answered.append((item.collaboration_id, item.claim_token,
                                         transfer.agent_id, transfer.agent_version))
                        continue
                    unsent = unsent and transfer.state in {"queued", "blocked", "cancelled"}
            item.state = "interrupted" if unsent else "unknown"
            item.claim_token = None
            item.lease_until = None
            item.error_code = "ADVISORY_INTERRUPTED" if unsent else "ADVISORY_OUTCOME_UNKNOWN"
            relation = session.get(CollaborationRequestRow, item.collaboration_id)
            if relation and relation.workspace_id == item.workspace_id and relation.state == "pending":
                relation.state = item.state
    for rid, token, agent_id, version in answered:
        finish(factory, rid, token, answer=None, agent_id=agent_id, agent_version=version,
               current=current, recovering=True)
    return len(expired)


def claim(factory: sessionmaker, *, current=None):
    current = current or now()
    with factory.begin() as session:
        queued = session.scalar(select(CollaborationRunRow).where(CollaborationRunRow.state == "queued")
                                .order_by(CollaborationRunRow.collaboration_id).limit(1)
                                .with_for_update(skip_locked=True))
        if not queued:
            return None
        rid = queued.collaboration_id
        if queued.attempts and advisory_dispatch_phase(queued.trace_json) != "prepared":
            changed = session.execute(update(CollaborationRunRow).where(
                CollaborationRunRow.collaboration_id == rid, CollaborationRunRow.state == "queued",
                CollaborationRunRow.attempts == queued.attempts).values(
                    state="unknown", claim_token=None, lease_until=None, error_code="ADVISORY_OUTCOME_UNKNOWN"))
            if changed.rowcount == 1:
                request = session.get(CollaborationRequestRow, rid)
                if request and request.workspace_id == queued.workspace_id and request.state == "pending":
                    request.state = "unknown"
            return None
        token = str(uuid4())
        changed = session.execute(
            update(CollaborationRunRow)
            .where(CollaborationRunRow.collaboration_id == rid,
                   CollaborationRunRow.state == "queued",
                   CollaborationRunRow.attempts < MAX_ATTEMPTS)
            .values(state="running", claim_token=token,
                    attempts=CollaborationRunRow.attempts + 1,
                    lease_until=current + timedelta(seconds=LEASE_SECONDS),
                    error_code=None, trace_json=PRE_SEND_TRACE)
        )
        if changed.rowcount != 1:
            return None
        request = session.get(CollaborationRequestRow, rid)
        agent = session.get(AgentProfileRow, request.to_agent_id) if request else None
        if (not request or request.workspace_id != queued.workspace_id or
                request.state != "pending" or request.kind != "consult" or
                not agent or not agent.enabled or agent.workspace_id != request.workspace_id):
            item = session.get(CollaborationRunRow, rid)
            item.state = "invalid"
            item.claim_token = None
            item.lease_until = None
            item.error_code = "ADVISORY_AUTHORITY_INVALID"
            return None
        item = session.get(CollaborationRunRow, rid)
        try:
            context = _load_advisory_context(session, request, agent)
            payload_sha256 = advisory_messages_sha256(advisory_messages(context))
        except (ValueError, TypeError) as error:
            code = str(error)
            item.state = request.state = "invalid"
            item.claim_token = None
            item.lease_until = None
            item.error_code = (code if code in {"DELEGATED_RETURN_INVALID", "ACTIVE_SKILL_INTEGRITY_FAILED",
                                                "TASK_CONSULTATION_SCOPE_CHANGED", "TASK_REWORK_SCOPE_CHANGED",
                                                "TASK_REWORK_EVIDENCE_CHANGED", "TASK_CONTEXT_PACKET_CHANGED"}
                               else "ADVISORY_CONTEXT_INVALID")
            return None
        item.trace_json = json.dumps({"dispatch_phase": "prepared", "payload_sha256": payload_sha256})
        return rid, token, context, agent.id, agent.version


def record_advisory_send_start(factory: sessionmaker, rid: str, token: str, *,
                               agent_id: str, agent_version: int, payload_sha256: str,
                               return_receipt_sha256: str | None = None, handoff_messages=None) -> None:
    """Commit a single conservative send fence before invoking the provider."""
    with factory.begin() as session:
        run = session.scalar(select(CollaborationRunRow).where(
            CollaborationRunRow.collaboration_id == rid, CollaborationRunRow.state == "running",
            CollaborationRunRow.claim_token == token, CollaborationRunRow.lease_until >= now()).with_for_update())
        if not run:
            raise RuntimeError("ADVISORY_CLAIM_STALE")
        trace = read_advisory_trace(run.trace_json)
        if trace.get("dispatch_phase") != "prepared":
            raise RuntimeError("ADVISORY_CLAIM_STALE")
        if not payload_sha256 or payload_sha256 != trace.get("payload_sha256"):
            raise RuntimeError("ADVISORY_CONTEXT_CHANGED")
        request = session.get(CollaborationRequestRow, rid)
        agent = session.get(AgentProfileRow, agent_id)
        if (not request or request.workspace_id != run.workspace_id or request.state != "pending" or
                request.kind != "consult" or request.to_agent_id != agent_id or not agent or
                agent.workspace_id != run.workspace_id or not agent.enabled or agent.version != agent_version):
            raise RuntimeError("ADVISORY_CLAIM_STALE")
        try:
            context = _load_advisory_context(session, request, agent)
            current_sha256 = advisory_messages_sha256(advisory_messages(context))
        except (ValueError, TypeError) as error:
            if str(error) == "DELEGATED_RETURN_INVALID":
                raise RuntimeError("DELEGATED_RETURN_CHANGED") from None
            raise RuntimeError("ADVISORY_CONTEXT_CHANGED") from None
        if (context["delegated_return"] or {}).get("receipt_sha256") != return_receipt_sha256:
            raise RuntimeError("DELEGATED_RETURN_CHANGED")
        if current_sha256 != payload_sha256:
            raise RuntimeError("ADVISORY_CONTEXT_CHANGED")
        phase = "prepared" if handoff_messages is not None else "started"
        changed = session.execute(update(CollaborationRunRow).where(
            CollaborationRunRow.collaboration_id == rid,
            CollaborationRunRow.state == "running", CollaborationRunRow.claim_token == token,
            CollaborationRunRow.lease_until >= now(), CollaborationRunRow.trace_json == run.trace_json,
        ).values(trace_json=json.dumps({"dispatch_phase": phase, "payload_sha256": payload_sha256}))
          .execution_options(synchronize_session=False))
        if changed.rowcount != 1:
            raise RuntimeError("ADVISORY_CLAIM_STALE")
        if handoff_messages is not None:
            if handoff_messages != advisory_messages(context):
                raise RuntimeError("ADVISORY_CONTEXT_CHANGED")
            write_intent(session, run, agent_id, agent_version, handoff_messages,
                         now() + timedelta(seconds=ADMISSION_SECONDS),
                         task_context=context.get("task_context_packet"))


def finish(factory: sessionmaker, rid: str, token: str,
           *, answer: AdvisoryAnswer | None, error_code: str | None = None,
           agent_id: str, agent_version: int, skill_bindings: list | None = None,
           skill_selection: list[dict[str, str]] | None = None,
           return_receipt_sha256: str | None = None,
           bridge_state: str | None = None,
           current=None, recovering: bool = False) -> bool:
    current = current or now()
    lease_check = CollaborationRunRow.lease_until < current if recovering else CollaborationRunRow.lease_until >= current
    with factory.begin() as session:
        run = session.scalar(
            select(CollaborationRunRow)
            .where(CollaborationRunRow.collaboration_id == rid,
                   CollaborationRunRow.state == "running",
                   CollaborationRunRow.claim_token == token,
                   lease_check)
            .with_for_update()
        )
        if not run:
            return False
        if session.get_bind().dialect.name == "sqlite":
            locked = session.execute(update(CollaborationRunRow).where(
                CollaborationRunRow.collaboration_id == rid,
                CollaborationRunRow.state == "running", CollaborationRunRow.claim_token == token,
                lease_check, CollaborationRunRow.trace_json == run.trace_json,
            ).values(attempts=CollaborationRunRow.attempts).execution_options(synchronize_session=False))
            if locked.rowcount != 1:
                return False
        request = session.get(CollaborationRequestRow, rid)
        agent = session.get(AgentProfileRow, agent_id)
        if (not request or request.workspace_id != run.workspace_id or request.state != "pending" or
                request.to_agent_id != agent_id or not agent or agent.workspace_id != run.workspace_id or
                not agent.enabled or agent.version != agent_version):
            if recovering:
                run.state, run.error_code = "invalid", "ADVISORY_AUTHORITY_INVALID"
                run.claim_token = run.lease_until = None
                if request and request.workspace_id == run.workspace_id and request.state == "pending":
                    request.state = "invalid"
                return True
            return False
        trace = read_advisory_trace(run.trace_json)
        if recovering:
            transfer = session.get(AdvisoryModelHandoffRow, token)
            if (not transfer or not transfer.model_run_id or transfer.collaboration_id != rid or
                    transfer.workspace_id != run.workspace_id or transfer.agent_id != agent_id or
                    transfer.agent_version != agent_version or transfer.state not in {"completed", "invalid"}):
                return False
            bridge_state = transfer.state
            if bridge_state == "completed":
                try:
                    context = _load_advisory_context(session, request, agent)
                    if (advisory_messages_sha256(advisory_messages(context)) != transfer.payload_sha256 or
                            transfer.payload_sha256 != trace.get("payload_sha256")):
                        raise ValueError("ADVISORY_CONTEXT_CHANGED")
                    answer = AdvisoryAnswer.model_validate_json(transfer.answer_json or "")
                    skill_bindings = [{key: item[key] for key in ("slug", "version", "content_sha256")}
                                      for item in context["active_skills"]]
                    skill_selection = context["skill_selection"]
                    return_receipt_sha256 = (context.get("delegated_return") or {}).get("receipt_sha256")
                except (ValueError, TypeError):
                    run.state = request.state = "invalid"
                    run.error_code = "ADVISORY_CONTEXT_CHANGED"
                    run.claim_token = run.lease_until = None
                    return True
        phase = trace.get("dispatch_phase")
        if bridge_state in {"completed", "invalid", "unknown"}:
            phase = "started"
        run.claim_token = None
        run.lease_until = None
        if bridge_state == "invalid":
            run.state = request.state = "invalid"
            run.error_code = "ADVISORY_RESPONSE_INVALID"
            run.trace_json = json.dumps({**trace, "dispatch_phase": phase})
            return True
        if answer is None and phase != "prepared":
            run.state = request.state = "unknown"
            run.error_code = "ADVISORY_OUTCOME_UNKNOWN"
            run.trace_json = json.dumps({**trace, "dispatch_phase": phase})
            return True
        recoverable = bridge_state == "blocked" or error_code in SETUP_ERRORS or error_code == "ADVISORY_CONTEXT_CHANGED"
        run.state = "completed" if answer else "blocked" if recoverable else "failed"
        run.error_code = error_code
        task_link = session.scalar(select(MissionTaskConsultationRow).where(
            MissionTaskConsultationRow.collaboration_id == rid,
            MissionTaskConsultationRow.workspace_id == request.workspace_id))
        if task_link and task_link.delegation_return_id:
            try:
                returned = checked_parent_return(session, request, task_link)
            except ValueError:
                returned = None
            if returned is None or returned["receipt_sha256"] != return_receipt_sha256:
                run.state = "invalid"
                run.error_code = "DELEGATED_RETURN_CHANGED"
                request.state = "invalid"
                return True
        elif return_receipt_sha256 is not None:
            session.rollback()
            return False
        if answer is not None and phase == "started":
            try:
                context = _load_advisory_context(session, request, agent)
                current_sha256 = advisory_messages_sha256(advisory_messages(context))
            except (ValueError, TypeError):
                current_sha256 = None
            if current_sha256 is None or current_sha256 != trace.get("payload_sha256"):
                run.state = request.state = "invalid"
                run.error_code = "ADVISORY_CONTEXT_CHANGED"
                return True
        run.trace_json = json.dumps({
            "target_profile_id": agent_id, "profile_version": agent_version,
            "kind": "model_advisory_no_tools",
            "dispatch_phase": phase,
            "payload_sha256": trace.get("payload_sha256"),
            "skill_revisions": skill_bindings or [],
            "skill_selection_limit": PROMPT_SKILL_LIMIT,
            "skill_selection": skill_selection or [],
            "delegated_return_receipt_sha256": return_receipt_sha256,
        }, sort_keys=True)
        if answer:
            request.state = "answered"
            request.response = answer.answer + (("\nUncertainty: " + answer.uncertainty) if answer.uncertainty else "")
        else:
            request.state = "blocked" if run.state == "blocked" else "failed"
        return True


def process_one(factory: sessionmaker, database_url: str, *, through_model_worker: bool = False,
                adviser: Callable[[str, dict], AdvisoryAnswer | dict] | None = None) -> bool:
    recover_expired(factory)
    item = claim(factory)
    if not item:
        return False
    rid, token, context, aid, version = item
    bindings = [{k: x[k] for k in ("slug", "version", "content_sha256")}
                for x in context["active_skills"]]
    skill_selection = context.pop("skill_selection")
    return_digest = (context.get("delegated_return") or {}).get("receipt_sha256")

    def before_send(payload_sha256: str):
        record_advisory_send_start(factory, rid, token, agent_id=aid, agent_version=version,
                                  payload_sha256=payload_sha256,
                                  return_receipt_sha256=return_digest)

    if through_model_worker:
        messages = advisory_messages(context)
        bridge_state, answer, error = "blocked", None, "ADVISORY_CONTEXT_CHANGED"
        try:
            record_advisory_send_start(factory, rid, token, agent_id=aid, agent_version=version,
                payload_sha256=advisory_messages_sha256(messages), return_receipt_sha256=return_digest,
                handoff_messages=messages)
            bridge_state, answer, error = _wait_for_model(factory, rid, token)
        except RuntimeError as exc:
            if str(exc) in {"ADVISORY_CONTEXT_LIMIT", "ADVISORY_CLAIM_STALE", "DELEGATED_RETURN_CHANGED"}:
                error = str(exc)
        finish(factory, rid, token, answer=answer, error_code=error, bridge_state=bridge_state,
               agent_id=aid, agent_version=version, skill_bindings=bindings,
               skill_selection=skill_selection, return_receipt_sha256=return_digest)
        return True
    try:
        if adviser is None:
            with factory() as session:
                request = session.get(CollaborationRequestRow, rid)
                if (not request or session.get(AdvisoryProjectScopeRow, (request.workspace_id, rid)) or
                        advisory_projects(session, request.workspace_id, request.mission_id,
                                          task_for_consultation(session, request))):
                    raise RuntimeError("ADVISORY_CONTEXT_CHANGED")
        value = adviser(rid, context) if adviser else postgres_advice(database_url, rid, context,
                                                                    before_send=before_send)
        answer = AdvisoryAnswer.model_validate(value)
        success = finish(factory, rid, token, answer=answer, agent_id=aid,
                         agent_version=version, skill_bindings=bindings,
                         skill_selection=skill_selection,
                         return_receipt_sha256=return_digest)
    except Exception as exc:
        recognized = SETUP_ERRORS | {"ADVISORY_CLAIM_STALE", "ADVISORY_CONTEXT_CHANGED", "DELEGATED_RETURN_CHANGED"}
        error = str(exc) if isinstance(exc, RuntimeError) and str(exc) in recognized else "ADVISORY_FAILED"
        success = finish(factory, rid, token, answer=None, error_code=error,
                         agent_id=aid, agent_version=version, skill_bindings=bindings,
                         skill_selection=skill_selection,
                         return_receipt_sha256=return_digest)
    if not success:
        LOG.warning("Ignored stale consultation result %s", rid)
    return True


def _wait_for_model(factory, rid, token):
    deadline = time.monotonic() + ADMISSION_SECONDS + MAX_PROVIDER_SECONDS + 5
    while True:
        with factory() as session:
            row = session.get(AdvisoryModelHandoffRow, token)
            if row is None or row.collaboration_id != rid:
                return "unknown", None, "ADVISORY_OUTCOME_UNKNOWN"
            if row.state == "completed":
                try:
                    return "completed", AdvisoryAnswer.model_validate_json(row.answer_json or ""), None
                except ValueError:
                    return "invalid", None, "ADVISORY_RESPONSE_INVALID"
            if row.state not in {"queued", "dispatching"}:
                return row.state, None, row.error_code
            if time.monotonic() >= deadline:
                return "unknown", None, "ADVISORY_OUTCOME_UNKNOWN"
        time.sleep(.25)


from agentic_company.worker_observation import observed_worker


@observed_worker('advisor', 'AGENTIC_COMPANY_COLLAB')
def main():
    logging.basicConfig(level=logging.INFO)
    url = resolve_database_url()
    if not url.startswith("postgresql"):
        raise RuntimeError("Advisory worker requires PostgreSQL")
    engine, factory = make_session_factory(url, expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
    try:
        LOG.info("Advisory worker active (consult only, no tools or code execution)")
        while True:
            if not process_one(factory, url, through_model_worker=True):
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
