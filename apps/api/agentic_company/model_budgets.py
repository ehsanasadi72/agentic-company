"""Transaction-bound reservation primitives; no billing estimates or inference.

Callers own the session transaction and must commit or roll it back together with
run state. PostgreSQL row locks serialize operations within one workspace; SQLite
takes a writer lock before reading budget versions. Unknown provider outcomes
retain their reservation until trusted reconciliation. A returned
existing reservation is not permission to execute or retry a provider request;
the run state machine must separately enforce single dispatch and unknown outcomes.
"""
from uuid import UUID
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from agentic_company.db import ModelBudgetReservationRow, ModelBudgetRow, ModelRunRow
from agentic_company.model_budget_units import BudgetUnit, CODEX_CREDIT, USD, budget_fields, budget_unit
from agentic_company.project_scope_models import ProjectBudgetRow, ProjectConversationRow, ProjectRunRow
from agentic_company.workload_quotas import model_admission_blocker

MAX_MICROUSD = 1_000_000_000_000


class ModelBudgetError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def _amount(value: int, *, allow_zero: bool) -> int:
    if type(value) is not int or value < (0 if allow_zero else 1) or value > MAX_MICROUSD:
        raise ModelBudgetError("INVALID_AMOUNT")
    return value


def _run_id(value: str) -> str:
    try:
        return str(UUID(value))
    except (ValueError, TypeError, AttributeError):
        raise ModelBudgetError("INVALID_RUN_ID") from None


def _select_locked_budget(session: Session, model, key: dict):
    """Serialize the budget snapshot with its later CAS and settlement.

    SQLite ignores FOR UPDATE, and a SELECT in its legacy transaction mode
    may not even start a database transaction. A scoped no-op UPDATE acquires
    the database writer lock before reading the current counters/version.
    Keep the lock in the caller's transaction through the reservation, Run
    state and receipt commit. It never advances the budget version or charges
    funds. Busy/stale-snapshot errors must roll back, not reuse old counters.
    PostgreSQL continues using its original scoped row lock.
    """
    if session.get_bind().dialect.name == "sqlite":
        session.execute(update(model).filter_by(**key)
                        .values(version=model.version)
                        .execution_options(synchronize_session=False))
    return session.scalar(select(model).filter_by(**key)
                          .with_for_update().execution_options(populate_existing=True))


def lock_workspace_budget(session: Session, workspace_id: str) -> ModelBudgetRow | None:
    """Take the Workspace budget fence before any dependent Run/Turn locks."""
    return _select_locked_budget(session, ModelBudgetRow, {"workspace_id": workspace_id})


def _lock_budget(session: Session, model, key: dict):
    row = _select_locked_budget(session, model, key)
    if not row:
        raise ModelBudgetError("PROJECT_BUDGET_NOT_CONFIGURED" if model == ProjectBudgetRow else "BUDGET_NOT_CONFIGURED")
    return row


def budget_remaining(row, unit: BudgetUnit) -> int | None:
    if row is None:
        return None
    limit, reserved, spent = (getattr(row, name) for name in budget_fields(unit))
    if limit is None:
        return None
    if not 0 <= limit <= MAX_MICROUSD or min(reserved, spent) < 0:
        raise ModelBudgetError("BUDGET_INVALID")
    return limit - reserved - spent


def reservation_matches(run, reservation) -> bool:
    return bool(reservation and reservation.reserved_microusd == run.budget_microusd and
                reservation.reserved_microcredits == run.budget_microcredits)


def reservation_amounts(row) -> dict:
    if row.reserved_microcredits is not None:
        return {"currency": CODEX_CREDIT, "reserved_microcredits": row.reserved_microcredits,
                "actual_microcredits": row.actual_microcredits}
    return {"reserved_microusd": row.reserved_microusd, "actual_microusd": row.actual_microusd}


def _additional_budget_key(session: Session, workspace_id: str, run_id: str) -> dict | None:
    binding = session.get(ProjectRunRow, run_id)
    if not binding:
        return None
    if binding.workspace_id != workspace_id:
        raise ModelBudgetError("PROJECT_BUDGET_SCOPE_INVALID")
    if binding.advisory_project_id is not None:
        return {"workspace_id": workspace_id, "project_id": binding.advisory_project_id}
    scope = session.get(ProjectConversationRow, binding.conversation_id)
    if not scope or scope.workspace_id != workspace_id:
        raise ModelBudgetError("PROJECT_BUDGET_SCOPE_INVALID")
    return {"workspace_id": workspace_id, "project_id": scope.project_id}


def _budgets_for_run(session: Session, workspace_id: str, run_id: str):
    workspace_key = {"workspace_id": workspace_id}
    yield ModelBudgetRow, workspace_key, _lock_budget(session, ModelBudgetRow, workspace_key)
    project_key = _additional_budget_key(session, workspace_id, run_id)
    if project_key:
        yield ProjectBudgetRow, project_key, _lock_budget(session, ProjectBudgetRow, project_key)


def require_project_reservation(session: Session, workspace_id: str, run_id: str,
                                amount: int, unit: BudgetUnit = USD) -> None:
    key = _additional_budget_key(session, workspace_id, run_id)
    if key:
        row = session.get(ProjectBudgetRow, key, populate_existing=True)
        _, reserved, _ = budget_fields(unit)
        if budget_remaining(row, unit) is None or getattr(row, reserved) < amount:
            raise ModelBudgetError("PROJECT_RESERVATION_UNAVAILABLE")


def reserve_model_budget(session: Session, workspace_id: str, run_id: str, amount_microusd: int,
                         *, unit: BudgetUnit = USD, agent_id: str | None = None) -> ModelBudgetReservationRow:
    amount = _amount(amount_microusd, allow_zero=False)
    is_credit = unit == CODEX_CREDIT
    dollar_amount, credit_amount = (0, amount) if is_credit else (amount, None)
    run_id = _run_id(run_id)
    budgets = list(_budgets_for_run(session, workspace_id, run_id))
    run = session.get(ModelRunRow, run_id, populate_existing=True)
    if run is not None:
        if run.workspace_id != workspace_id or (agent_id is not None and run.agent_id != agent_id):
            raise ModelBudgetError("RESERVATION_SCOPE_INVALID")
        agent_id = run.agent_id
    existing = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == workspace_id, ModelBudgetReservationRow.run_id == run_id)
        .execution_options(populate_existing=True))
    if existing:
        if (existing.reserved_microusd, existing.reserved_microcredits) != (dollar_amount, credit_amount):
            raise ModelBudgetError("RESERVATION_CONFLICT")
        if existing.state != "reserved":
            raise ModelBudgetError("RESERVATION_FINALIZED")
        return existing
    # The Workspace budget fence serializes all scoped counts with
    # admission and settlement. Prepared Runs supply their actual Agent
    # even when the reservation precedes the insertion of the Run row.
    project_id = next((key["project_id"] for model, key, _ in budgets if model == ProjectBudgetRow), None)
    blocker = model_admission_blocker(session, workspace_id, agent_id=agent_id, project_id=project_id)
    if blocker is not None:
        raise ModelBudgetError(blocker)
    limit, reserved, spent = budget_fields(unit)
    for model, _, budget in budgets:
        remaining = budget_remaining(budget, unit)
        if remaining is None:
            raise ModelBudgetError("PROJECT_BUDGET_NOT_CONFIGURED" if model == ProjectBudgetRow else "BUDGET_NOT_CONFIGURED")
        if remaining < amount:
            raise ModelBudgetError("PROJECT_BUDGET_EXCEEDED" if model == ProjectBudgetRow else "BUDGET_EXCEEDED")
    for model, key, budget in budgets:
        changed = session.execute(update(model).filter_by(**key, version=budget.version).where(
            getattr(model, spent) + getattr(model, reserved) + amount <= getattr(model, limit))
            .values({reserved: getattr(model, reserved) + amount, "version": model.version + 1})
            .execution_options(synchronize_session=False))
        if changed.rowcount != 1:
            raise ModelBudgetError("BUDGET_CHANGED")
        session.expire(budget)
    row = ModelBudgetReservationRow(workspace_id=workspace_id, run_id=run_id,
                                     reserved_microusd=dollar_amount, reserved_microcredits=credit_amount,
                                     state="reserved")
    session.add(row)
    session.flush()
    return row


def settle_model_budget(session: Session, workspace_id: str, run_id: str, actual_microusd: int) -> ModelBudgetReservationRow:
    """Record an application charge; callers label reported usage or a conservative maximum."""
    actual = _amount(actual_microusd, allow_zero=True)
    run_id = _run_id(run_id)
    budgets = list(_budgets_for_run(session, workspace_id, run_id))
    row = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == workspace_id, ModelBudgetReservationRow.run_id == run_id)
        .execution_options(populate_existing=True))
    if not row:
        raise ModelBudgetError("RESERVATION_NOT_FOUND")
    unit = budget_unit(row.reserved_microcredits)
    _, reserved, spent = budget_fields(unit)
    amount = getattr(row, reserved)
    actual_field = "actual_microcredits" if unit == CODEX_CREDIT else "actual_microusd"
    if row.state == "settled":
        if getattr(row, actual_field) != actual:
            raise ModelBudgetError("SETTLEMENT_CONFLICT")
        return row
    if row.state != "reserved" or any(budget_remaining(budget, unit) is None or
            getattr(budget, reserved) < amount for _, _, budget in budgets):
        raise ModelBudgetError("RESERVATION_INVALID")
    for model, key, budget in budgets:
        changed = session.execute(update(model).filter_by(**key, version=budget.version).where(
            getattr(model, reserved) >= amount)
            .values({reserved: getattr(model, reserved) - amount,
                     spent: getattr(model, spent) + actual, "version": model.version + 1})
            .execution_options(synchronize_session=False))
        if changed.rowcount != 1:
            raise ModelBudgetError("BUDGET_CHANGED")
        session.expire(budget)
    setattr(row, actual_field, actual)
    row.state = "settled"
    session.flush()
    return row
