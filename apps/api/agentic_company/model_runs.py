"""Transaction-bound model dispatch intent; no API, worker, or network calls.

Callers must authenticate and scope the user, create runs and budget reservations
in one transaction, and commit a claim *before* dispatching. A committed claim
is never automatically retried. Configuration must be revalidated at dispatch;
no function here grants permission to use a provider or sends any request.
"""
import json
from uuid import UUID, uuid4
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from agentic_company.db import ConversationTurnRow, ModelBudgetReservationRow, ModelRunRow
from agentic_company.model_budgets import (MAX_MICROUSD, ModelBudgetError, lock_workspace_budget,
                                    require_project_reservation, reservation_matches,
                                    reserve_model_budget, settle_model_budget)
from agentic_company.model_budget_units import BudgetUnit, CODEX_CREDIT, USD, budget_unit
from agentic_company.model_run_calls import CALL_PROTOCOL, MAX_MODEL_CALLS, call_rows, finish_model_call, run_call_limit
from agentic_company.project_scope_models import ProjectRunRow
from agentic_company.model_prices import MAX_TOKENS, confirmed_price, estimate_revision_cost
from agentic_company.model_runtime_config import lock_and_resolve_agent_model, resolve_agent_model
from agentic_company.run_events import record_run_state


class ModelRunError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _uuid(value: str) -> str:
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ModelRunError("INVALID_ID") from None


def prepare_model_run(session: Session, workspace_id: str, request_key: str, agent_id: str,
                      budget_microusd: int, *, project_binding: tuple[str, int] | None = None,
                      advisory_project_binding: tuple[str, int] | None = None,
                      unit: BudgetUnit = USD,
                      selection_preset: str = "default") -> ModelRunRow:
    """Reserve budget and persist a credential-free configuration snapshot atomically."""
    if type(budget_microusd) is not int or not 1 <= budget_microusd <= MAX_MICROUSD:
        raise ModelRunError("INVALID_BUDGET")
    if project_binding and advisory_project_binding:
        raise ModelRunError("PROJECT_RUN_SCOPE_INVALID")
    binding = project_binding or advisory_project_binding
    dollar_amount, credit_amount = (0, budget_microusd) if unit == CODEX_CREDIT else (budget_microusd, None)
    request_key, agent_id = _uuid(request_key), _uuid(agent_id)
    config = resolve_agent_model(session, workspace_id, agent_id, selection_preset=selection_preset)
    # The same Workspace fence serializes request-key lookup and reservation,
    # including callers that do not arrive through ordinary chat admission.
    if lock_workspace_budget(session, workspace_id) is None:
        raise ModelBudgetError("BUDGET_NOT_CONFIGURED")
    existing = session.scalar(select(ModelRunRow).where(ModelRunRow.workspace_id == workspace_id,
                                                        ModelRunRow.request_key == request_key)
                              .execution_options(populate_existing=True))
    if existing:
        if (existing.agent_id != agent_id or
                (existing.budget_microusd, existing.budget_microcredits) != (dollar_amount, credit_amount) or
                existing.config_snapshot_json != json.dumps(config.public_snapshot(), sort_keys=True, separators=(",", ":"))):
            raise ModelRunError("REQUEST_CONFLICT")
        _check_project_replay(session, existing.id, project_binding, advisory_project_binding)
        return existing
    run_id = str(uuid4())
    if not binding:
        reserve_model_budget(session, workspace_id, run_id, budget_microusd, unit=unit, agent_id=agent_id)
    run = ModelRunRow(id=run_id, workspace_id=workspace_id, request_key=request_key,
        agent_id=agent_id, budget_microusd=dollar_amount, budget_microcredits=credit_amount,
        config_snapshot_json=json.dumps(config.public_snapshot(), sort_keys=True, separators=(",", ":")),
        state="queued", version=1)
    session.add(run)
    session.flush()
    if binding:
        scope_id, executor_version = binding
        session.add(ProjectRunRow(workspace_id=workspace_id, run_id=run_id,
                                   conversation_id=scope_id if project_binding else None,
                                   advisory_project_id=scope_id if advisory_project_binding else None,
                                   executor_version=executor_version))
        session.flush()
        reserve_model_budget(session, workspace_id, run_id, budget_microusd, unit=unit, agent_id=agent_id)
    record_run_state(session, workspace_id, run.id, run.version, 'queued')
    return run


def _check_project_replay(session, run_id, project_binding, advisory_project_binding):
    prior = session.get(ProjectRunRow, run_id)
    previous_conversation = (prior.conversation_id, prior.executor_version) if prior and prior.conversation_id else None
    previous_advisory = (prior.advisory_project_id, prior.executor_version) if prior and prior.advisory_project_id else None
    if (previous_conversation, previous_advisory) != (project_binding, advisory_project_binding):
        raise ModelRunError("REQUEST_CONFLICT")


def prepare_priced_model_run(session: Session, workspace_id: str, request_key: str, agent_id: str,
                             input_token_upper_bound: int, output_token_upper_bound: int,
                             *, steps: int = 1, project_binding: tuple[str, int] | None = None,
                             advisory_project_binding: tuple[str, int] | None = None,
                             selection_preset: str = "default") -> ModelRunRow:
    """Pin an administrator-declared price and caller-verified token bounds.

    The caller must prove the bounds and provider-enforced output limit before
    dispatch. This function itself performs no tokenization or provider call.
    """
    if (type(input_token_upper_bound) is not int or type(output_token_upper_bound) is not int or
            not 1 <= input_token_upper_bound <= MAX_TOKENS or
            not 1 <= output_token_upper_bound <= MAX_TOKENS or
            type(steps) is not int or not 1 <= steps <= MAX_MODEL_CALLS or input_token_upper_bound % steps or
            output_token_upper_bound % steps):
        raise ModelRunError("TOKEN_BOUND_INVALID")
    request_key, agent_id = _uuid(request_key), _uuid(agent_id)
    config = resolve_agent_model(session, workspace_id, agent_id, selection_preset=selection_preset)
    expected_snapshot = json.dumps(config.public_snapshot(), sort_keys=True, separators=(",", ":"))
    # The same Workspace fence serializes request-key lookup and reservation,
    # including callers that do not arrive through ordinary chat admission.
    if lock_workspace_budget(session, workspace_id) is None:
        raise ModelBudgetError("BUDGET_NOT_CONFIGURED")
    existing = session.scalar(select(ModelRunRow).where(ModelRunRow.workspace_id == workspace_id,
                                                        ModelRunRow.request_key == request_key)
                              .execution_options(populate_existing=True))
    if existing:
        if (existing.agent_id != agent_id or existing.price_revision_id is None or run_call_limit(existing) != steps or
                existing.input_token_bound != input_token_upper_bound or
                existing.output_token_bound != output_token_upper_bound or
                existing.config_snapshot_json != expected_snapshot):
            raise ModelRunError("REQUEST_CONFLICT")
        _check_project_replay(session, existing.id, project_binding, advisory_project_binding)
        return existing
    price = confirmed_price(session, workspace_id, config.profile_id)
    if not price:
        raise ModelRunError("PRICE_NOT_CONFIGURED")
    amount = max(1, steps * estimate_revision_cost(price, input_token_upper_bound // steps,
                                                  output_token_upper_bound // steps))
    run = prepare_model_run(session, workspace_id, request_key, agent_id, amount,
        project_binding=project_binding, advisory_project_binding=advisory_project_binding,
        unit=budget_unit(price.input_microcredits_per_million), selection_preset=selection_preset)
    run.price_revision_id = price.id
    run.input_token_bound = input_token_upper_bound
    run.output_token_bound = output_token_upper_bound
    run.model_call_limit = steps
    session.flush()
    return run


def claim_model_dispatch(session: Session, workspace_id: str, run_id: str, *, track_calls: bool = False) -> bool:
    """Claim once in a clean session. Commit before any provider call."""
    if session.new or session.dirty or session.deleted:
        raise ModelRunError("CLAIM_REQUIRES_CLEAN_SESSION")
    session.expire_all()
    run_id = _uuid(run_id)
    run = session.get(ModelRunRow, run_id)
    if not run or run.workspace_id != workspace_id:
        raise ModelRunError("RUN_NOT_FOUND")
    if run.state != "queued":
        return False
    budget = lock_workspace_budget(session, workspace_id)
    # Cancellation or another claim may have committed while the budget lock was awaited.
    session.refresh(run)
    if run.state != "queued":
        return False
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == workspace_id, ModelBudgetReservationRow.run_id == run_id))
    if not budget or not reservation_matches(run, reservation) or reservation.state != "reserved":
        raise ModelRunError("RESERVATION_UNAVAILABLE")
    require_project_reservation(session, workspace_id, run_id,
        run.budget_microcredits if run.budget_microcredits is not None else run.budget_microusd,
        budget_unit(run.budget_microcredits))
    try:
        selection_preset = json.loads(run.config_snapshot_json).get("selection_preset", "default")
    except (TypeError, ValueError):
        raise ModelRunError("RUN_CONFIG_CHANGED") from None
    config = lock_and_resolve_agent_model(
        session, workspace_id, run.agent_id, selection_preset=selection_preset)
    if json.dumps(config.public_snapshot(), sort_keys=True, separators=(",", ":")) != run.config_snapshot_json:
        raise ModelRunError("RUN_CONFIG_CHANGED")
    changed = session.execute(update(ModelRunRow).where(ModelRunRow.id == run_id,
        ModelRunRow.workspace_id == workspace_id, ModelRunRow.state == "queued", ModelRunRow.version == run.version)
        .values(state="dispatching", version=ModelRunRow.version + 1,
                dispatch_protocol=CALL_PROTOCOL if track_calls else None)
        .execution_options(synchronize_session=False))
    if changed.rowcount == 1:
        record_run_state(session, workspace_id, run_id, run.version + 1, 'dispatching')
    return changed.rowcount == 1


def mark_model_outcome_unknown(session: Session, workspace_id: str, run_id: str,
                               *, reason: str = "PROVIDER_OUTCOME_UNKNOWN") -> bool:
    """Record an ambiguous result without settling or releasing the reservation."""
    if reason not in {"PROVIDER_OUTCOME_UNKNOWN", "USAGE_EXCEEDS_BOUND"}:
        raise ModelRunError("UNKNOWN_REASON_INVALID")
    run_id = _uuid(run_id)
    changed = session.execute(update(ModelRunRow).where(ModelRunRow.id == run_id,
        ModelRunRow.workspace_id == workspace_id, ModelRunRow.state == "dispatching")
        .values(state="unknown", version=ModelRunRow.version + 1).execution_options(synchronize_session=False))
    if changed.rowcount == 1:
        run = session.get(ModelRunRow, run_id)
        session.refresh(run)
        record_run_state(session, workspace_id, run_id, run.version, 'unknown', reason)
        session.execute(update(ConversationTurnRow).where(ConversationTurnRow.workspace_id == workspace_id,
            ConversationTurnRow.run_id == run_id, ConversationTurnRow.state == "queued")
            .values(state="unknown", blocked_reason=reason)
            .execution_options(synchronize_session=False))
    return changed.rowcount == 1


def mark_model_pre_send_failure(session: Session, workspace_id: str, run_id: str,
                                *, blocked_reason: str = "PROVIDER_NOT_SENT",
                                proved_unsent_call: bool = False,
                                terminal_state: str = "cancelled") -> str | None:
    """Release a proved-unsent reservation and return the committed reason.

    This must never be used for HTTP errors, response validation, timeouts after
    request start, or a caller that cannot prove whether bytes were sent.
    """
    if session.new or session.dirty or session.deleted:
        raise ModelRunError("PRE_SEND_REQUIRES_CLEAN_SESSION")
    if (blocked_reason not in {"PROVIDER_NOT_SENT", "REFERENCE_INVALID", "PROJECT_SCOPE_INVALID", "RUN_CANCELLED",
                               "RUN_PAUSED", "ATTACHMENT_INVALID", "SKILL_CONTEXT_TOO_LARGE",
                               "RUN_PROMPT_SKILLS_CHANGED", "ACTIVE_SKILL_INTEGRITY_FAILED",
                               "NATIVE_DECISION_CONTEXT_TOO_LARGE", "RESUME_REVIEW_REQUIRED", "TASK_NATIVE_CHANGED"} or
            terminal_state not in {"cancelled", "paused"} or
            (blocked_reason == "RUN_PAUSED") != (terminal_state == "paused")):
        raise ModelRunError("PRE_SEND_REASON_INVALID")
    session.expire_all()
    run_id = _uuid(run_id)
    budget = lock_workspace_budget(session, workspace_id)
    run = session.scalar(select(ModelRunRow).where(
        ModelRunRow.id == run_id, ModelRunRow.workspace_id == workspace_id).with_for_update())
    if not budget or not run:
        raise ModelRunError("RUN_NOT_FOUND")
    if run.state != "dispatching":
        return None
    if run.dispatch_protocol == CALL_PROTOCOL:
        calls = call_rows(session, run)
        if proved_unsent_call and len(calls) == 1 and calls[0].state == "started":
            finish_model_call(session, run, 1)
        elif calls or proved_unsent_call:
            return None
    if run.stop_requested and run.stop_reason in {"RUN_PAUSED", "RUN_CANCELLED"}:
        blocked_reason = run.stop_reason
        terminal_state = "paused" if blocked_reason == "RUN_PAUSED" else "cancelled"
    changed = session.execute(update(ModelRunRow).where(
        ModelRunRow.id == run_id, ModelRunRow.workspace_id == workspace_id,
        ModelRunRow.state == "dispatching", ModelRunRow.version == run.version)
        .values(state=terminal_state, version=ModelRunRow.version + 1)
        .execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        return None
    record_run_state(session, workspace_id, run_id, run.version + 1, terminal_state, blocked_reason)
    settle_model_budget(session, workspace_id, run_id, 0)
    session.execute(update(ConversationTurnRow).where(
        ConversationTurnRow.workspace_id == workspace_id,
        ConversationTurnRow.run_id == run_id, ConversationTurnRow.state == "queued")
        .values(state="blocked", blocked_reason=blocked_reason)
        .execution_options(synchronize_session=False))
    return blocked_reason


def request_model_stop(session: Session, workspace_id: str, run_id: str, *, reason: str,
                       task_root_pause: bool = False) -> bool:
    """Request a safe-boundary pause/cancel without pretending an in-flight send stopped."""
    if reason not in {"RUN_PAUSED", "RUN_CANCELLED"}:
        raise ModelRunError("CANCEL_REASON_INVALID")
    session.expire_all()
    run_id = _uuid(run_id)
    # A SQLite stop request must serialize with terminal persistence too.
    # Preserve PostgreSQL's existing Run-row locking and lock order.
    if session.get_bind().dialect.name == "sqlite":
        lock_workspace_budget(session, workspace_id)
    run = session.get(ModelRunRow, run_id)
    if run is None or run.workspace_id != workspace_id:
        raise ModelRunError("RUN_NOT_FOUND")
    if reason == "RUN_PAUSED":
        from agentic_company.task_native_admission import (
            task_native_run_bound, task_native_root_for_run, _current_run_id,
        )
        if task_native_run_bound(session, workspace_id, run_id):
            root = task_native_root_for_run(session, run)
            if (not task_root_pause or root is None or root.run_id != run_id or
                    _current_run_id(session, root) != run_id):
                raise ModelRunError("TASK_NATIVE_PAUSE_UNSUPPORTED")
    if run.state == "queued":
        if cancel_unstarted_model_run(session, workspace_id, run_id, reason=reason):
            return True
        session.expire(run)
        run = session.get(ModelRunRow, run_id)
        if run is None or run.workspace_id != workspace_id:
            raise ModelRunError("RUN_NOT_FOUND")
    if run.state in {"paused", "cancelled"}:
        return run.state == ("paused" if reason == "RUN_PAUSED" else "cancelled")
    if run.state != "dispatching":
        return False
    run = session.scalar(select(ModelRunRow).where(
        ModelRunRow.id == run_id, ModelRunRow.workspace_id == workspace_id
    ).with_for_update().execution_options(populate_existing=True))
    if run is None:
        raise ModelRunError("RUN_NOT_FOUND")
    if run.state != "dispatching":
        return run.state == ("paused" if reason == "RUN_PAUSED" else "cancelled")
    if run.stop_requested:
        if run.stop_reason == "RUN_CANCELLED" or reason == "RUN_PAUSED":
            return True
        run.stop_reason = "RUN_CANCELLED"
        run.version += 1
        record_run_state(session, workspace_id, run_id, run.version, "dispatching", "RUN_CANCELLED_REQUESTED")
        return True
    run.stop_requested = True
    run.stop_reason = reason
    run.version += 1
    record_run_state(session, workspace_id, run_id, run.version, "dispatching", f"{reason}_REQUESTED")
    session.flush()
    return True


def cancel_unstarted_model_run(session: Session, workspace_id: str, run_id: str, *,
                               project_scope_revoked: bool = False,
                               reason: str = "RUN_CANCELLED") -> bool:
    """Cancel only queued runs and release their budget in this transaction.

    A successful claim wins over cancellation; a claimed or unknown request may
    have been sent and its reservation must remain for later reconciliation.
    """
    if session.new or session.dirty or session.deleted:
        raise ModelRunError("CANCEL_REQUIRES_CLEAN_SESSION")
    session.expire_all()
    run_id = _uuid(run_id)
    run = session.get(ModelRunRow, run_id)
    if not run or run.workspace_id != workspace_id:
        raise ModelRunError("RUN_NOT_FOUND")
    budget = lock_workspace_budget(session, workspace_id)
    if not budget:
        raise ModelRunError("RESERVATION_UNAVAILABLE")
    if reason not in {"RUN_CANCELLED", "RUN_PAUSED", "RESUME_REVIEW_REQUIRED", "TASK_NATIVE_CHANGED"}:
        raise ModelRunError("CANCEL_REASON_INVALID")
    session.refresh(run)
    from agentic_company.task_native_admission import task_native_run_bound
    task_native = task_native_run_bound(session, workspace_id, run_id)
    if reason in {"RESUME_REVIEW_REQUIRED", "TASK_NATIVE_CHANGED"}:
        if project_scope_revoked or (reason == "RESUME_REVIEW_REQUIRED" and not run.resume_from_run_id) or (
                reason == "TASK_NATIVE_CHANGED" and not task_native):
            raise ModelRunError("CANCEL_REASON_INVALID")
        if run.state != "queued":
            return False
    if (run.resume_from_run_id or task_native) and run.state == "queued":
        # Only an exact, unclaimed child with its own still-reserved
        # budget can be terminally withheld. Apply this guard to generic
        # worker recovery and cancellation too; neither may bypass it.
        from agentic_company.tool_models import ToolInvocationRow

        reservation = session.scalar(select(ModelBudgetReservationRow).where(
            ModelBudgetReservationRow.workspace_id == workspace_id,
            ModelBudgetReservationRow.run_id == run_id,
        ).execution_options(populate_existing=True))
        turn = session.scalar(select(ConversationTurnRow).where(
            ConversationTurnRow.workspace_id == workspace_id,
            ConversationTurnRow.run_id == run_id,
            ConversationTurnRow.state == "queued",
        ).with_for_update().execution_options(populate_existing=True))
        if (run.dispatch_protocol is not None or run.version != 1 or
                call_rows(session, run) or run.usage_steps_json is not None or
                run.input_tokens_used is not None or run.output_tokens_used is not None or
                session.scalar(select(ToolInvocationRow.id).where(
                    ToolInvocationRow.workspace_id == workspace_id,
                    ToolInvocationRow.run_id == run_id,
                ).limit(1)) is not None or
                not turn or turn.request_key != run.request_key or
                not reservation_matches(run, reservation) or reservation.state != "reserved"):
            raise ModelRunError("TASK_RELEASE_UNPROVED" if task_native else "RESUME_RELEASE_UNPROVED")
    if project_scope_revoked:
        reason = "PROJECT_SCOPE_INVALID"
    terminal_state = "paused" if reason == "RUN_PAUSED" else "cancelled"
    changed = session.execute(update(ModelRunRow).where(ModelRunRow.id == run_id,
        ModelRunRow.workspace_id == workspace_id, ModelRunRow.state == "queued")
        .values(state=terminal_state, version=ModelRunRow.version + 1,
                stop_requested=True, stop_reason=reason).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        session.expire(run)
        return run.state == terminal_state
    record_run_state(session, workspace_id, run_id, run.version + 1, terminal_state, reason)
    # CAS proves no dispatch was claimed. Settlement and run state commit together.
    settle_model_budget(session, workspace_id, run_id, 0)
    session.execute(update(ConversationTurnRow).where(ConversationTurnRow.workspace_id == workspace_id,
        ConversationTurnRow.run_id == run_id, ConversationTurnRow.state == "queued")
        .values(state="blocked", blocked_reason=reason)
        .execution_options(synchronize_session=False))
    return True
