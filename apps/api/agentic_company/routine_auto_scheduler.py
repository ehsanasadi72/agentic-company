"""Opt-in native routine schedule admission in the trusted API control plane.

No provider request is made here. Each due slot either commits its immutable
occurrence and exactly one reserved native Run in one transaction, or rolls
back. All send, usage and unknown-outcome recovery belongs to the native
model worker. The scheduler cannot impersonate an arbitrary request principal.
"""
from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError

from agentic_company.config_repository import digest
from agentic_company.db import ModelBudgetRow, WorkspaceRow
from agentic_company.routine_admission import Admit, admit_locked_occurrence
from agentic_company.routine_event_ingress import _intent
from agentic_company.routine_models import RoutineRow, RoutineOccurrenceRow
from agentic_company.routine_admission_models import RoutineRunAdmissionRow
from agentic_company.routine_scheduler import resolve_slot
from agentic_company.routines import _routine, _version, lock_routine_state
from agentic_company.workspace_invitations import lock_membership_workspace

LOG = logging.getLogger("agentic_company.routine_scheduler")
MAX_BATCH = 32
INTERVAL_SECONDS = 5


def scheduler_enabled():
    value = os.getenv("AGENTIC_COMPANY_ROUTINE_SCHEDULER_ENABLED", "false")
    if value not in {"true", "false"}:
        raise RuntimeError("AGENTIC_COMPANY_ROUTINE_SCHEDULER_ENABLED must be true or false")
    return value == "true"


def due_slot(schedule, now):
    if now.tzinfo is None:
        raise ValueError("Timezone-aware scheduler time required")
    local = now.astimezone(ZoneInfo(schedule.zone))
    day = local.date()
    if day < schedule.start_on or schedule.cadence == "weekly" and day.weekday() != schedule.weekday:
        return None
    slot = resolve_slot(day, schedule)
    # No backlog catch-up or DST duplicate. A missed window is skipped.
    if slot is None or not slot <= now <= slot + timedelta(minutes=5):
        return None
    return slot


def process_due_routine(factory, security, wid, rid, *, now=None):
    """One bounded transaction; safe to retry only before a Run is committed."""
    from agentic_company.chat_transcript import ChatTranscriptError
    from agentic_company.conversation_context import ConversationContextError
    from agentic_company.conversation_runs import ConversationRunLinkError
    from agentic_company.model_budgets import ModelBudgetError
    from agentic_company.model_runs import ModelRunError
    from agentic_company.model_runtime_config import ModelResolutionError

    if not scheduler_enabled():
        return False
    try:
        with factory.begin() as session:
            # The normal native Run lock order remains budget, Workspace,
            # routine state, then native owner and model admission.
            budget = session.scalar(select(ModelBudgetRow).where(
                ModelBudgetRow.workspace_id == wid).with_for_update())
            if budget is None:
                return False
            lock_membership_workspace(session, wid)
            lock_routine_state(session, wid, rid)
            row = _routine(session, wid, rid)
            if row.state != "reviewed":
                return False
            version, value, definition = _version(session, row, row.latest_version)
            if (definition.execution_profile != "automatic_schedule_native_v1"
                    or definition.confirm_automatic_provider_send is not True):
                return False
            instant = now if now is not None else datetime.now(timezone.utc)
            slot = due_slot(definition.schedule, instant)
            if slot is None:
                return False
            source, event_id = "schedule:" + rid, slot.isoformat()
            payload_sha = digest({"routine_id": rid, "version": version.version,
                                  "generation": row.generation, "version_sha256": version.content_sha256,
                                  "slot": event_id})
            previous = session.scalar(select(RoutineOccurrenceRow).where(
                RoutineOccurrenceRow.workspace_id == wid, RoutineOccurrenceRow.source == source,
                RoutineOccurrenceRow.event_id == event_id))
            if previous is not None:
                if session.get(RoutineRunAdmissionRow, previous.id) is not None:
                    return False
                # A changed reviewed definition may not take over a slot.
                if (previous.routine_id != rid or previous.payload_sha256 != payload_sha
                        or previous.routine_generation != row.generation):
                    return False
            recorded = _intent(session, security, wid, rid, row.generation, version.content_sha256,
                               source, event_id, payload_sha, "schedule", slot)
            payload = Admit(expected_generation=row.generation,
                expected_version_sha256=version.content_sha256, expected_payload_sha256=payload_sha,
                confirm_reservation_amount=value["pins"]["estimated_upper_bound"],
                budget_unit=definition.budget_unit, confirm_provider_send=True)
            # Owner/reviewer and all immutable review/consent pins are checked
            # again inside the same native admission transaction.
            admit_locked_occurrence(session, security, row.owner, wid, rid, recorded["id"], payload, automatic=True)
            return True
    except (HTTPException, IntegrityError, ModelRunError, ModelBudgetError,
            ModelResolutionError, ChatTranscriptError, ConversationContextError,
            ConversationRunLinkError):
        # Expected blocked or concurrent cases never leak model text/credentials
        # and never leave a partial paid admission. The bounded due window ends
        # naturally; there is no catch-up/replay of an admitted native Run.
        return False


def process_due_batch(factory, security, cursor=None):
    """Stable bounded keyset scan. Cursor is a scan hint, not execution authority."""
    with factory() as session:
        query = select(RoutineRow.workspace_id, RoutineRow.id).join(
            WorkspaceRow, WorkspaceRow.id == RoutineRow.workspace_id).where(
                RoutineRow.state == "reviewed", WorkspaceRow.archived_at.is_(None))
        if cursor is not None:
            query = query.where(or_(RoutineRow.workspace_id > cursor[0],
                and_(RoutineRow.workspace_id == cursor[0], RoutineRow.id > cursor[1])))
        items = [tuple(row) for row in session.execute(query.order_by(
            RoutineRow.workspace_id, RoutineRow.id).limit(MAX_BATCH)).all()]
    for wid, rid in items:
        if not scheduler_enabled():
            return None
        process_due_routine(factory, security, wid, rid)
    return items[-1] if len(items) == MAX_BATCH else None


async def run_native_routines(factory, security, stop):
    cursor = None
    while not stop.is_set():
        try:
            cursor = await asyncio.to_thread(process_due_batch, factory, security, cursor)
        except Exception:
            # An unexpected DB/control-plane failure is not a provider receipt.
            # Do not expose private definitions or retry a claimed model call.
            LOG.error("Native routine scheduler scan unavailable; details withheld")
            cursor = None
        try:
            await asyncio.wait_for(stop.wait(), timeout=INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass
