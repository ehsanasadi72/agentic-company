"""Human acknowledgement of a permanently ambiguous paid model Run."""
from datetime import datetime, timezone
import json
import re
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKeyConstraint, Integer, String, Text, UniqueConstraint, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column, sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import Base, ModelBudgetReservationRow, ModelBudgetRow, ModelPriceRevisionRow, ModelRunCallRow, ModelRunRow
from agentic_company.model_budgets import ModelBudgetError, reservation_amounts, reservation_matches, settle_model_budget
from agentic_company.model_budget_units import CODEX_CREDIT, budget_unit
from agentic_company.model_prices import MAX_TOKENS, estimate_revision_cost
from agentic_company.model_run_calls import CALL_PROTOCOL, MAX_MODEL_CALLS, call_evidence, call_rows, run_call_limit
from agentic_company.model_runs import ModelRunError
from agentic_company.run_events import record_run_state


class ModelUnknownCloseRow(Base):
    __tablename__ = "model_unknown_closures"
    __table_args__ = (
        UniqueConstraint("workspace_id", "request_id", name="uq_unknown_close_request"),
        ForeignKeyConstraint(["workspace_id", "run_id"],
                             ["model_runs.workspace_id", "model_runs.id"],
                             name="fk_model_unknown_close_run_scope"),
        CheckConstraint("((charged_microcredits IS NULL AND charged_microusd >= 0) OR "
                        "(charged_microcredits >= 0 AND charged_microusd = 0)) AND "
                        "(receipt_json IS NOT NULL OR charged_microusd > 0 OR COALESCE(charged_microcredits, 0) > 0)",
                        name="ck_unknown_close_charge"),
    )
    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    request_id: Mapped[str] = mapped_column(String(36), nullable=False)
    actor_principal_id: Mapped[str] = mapped_column(String(64), nullable=False)
    charged_microusd: Mapped[int] = mapped_column(BigInteger, nullable=False)
    charged_microcredits: Mapped[int | None] = mapped_column(BigInteger)
    receipt_json: Mapped[str | None] = mapped_column(Text)
    run_version: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False,
                                                  default=lambda: datetime.now(timezone.utc))


class CloseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
    expected_run_version: int = Field(ge=1)


class CloseUnknownRequest(CloseRequest):
    confirm_charge_full_reservation: bool


class ReceiptCall(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    sequence: int = Field(ge=1, le=MAX_MODEL_CALLS)
    input_tokens: int = Field(ge=0, le=MAX_TOKENS)
    output_tokens: int = Field(ge=0, le=MAX_TOKENS)


class ReconcileUnknownRequest(CloseRequest):
    evidence_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    currency: Literal["USD", "codex_credit"]
    calls: list[ReceiptCall] = Field(min_length=1, max_length=MAX_MODEL_CALLS)
    confirm_reviewed_receipt: Literal[True]


def receipt_charge(session: Session, run: ModelRunRow, receipt: ReconcileUnknownRequest) -> int:
    price = session.get(ModelPriceRevisionRow, run.price_revision_id) if run.price_revision_id else None
    if (not price or price.workspace_id != run.workspace_id or
            budget_unit(price.input_microcredits_per_million) != receipt.currency or
            budget_unit(run.budget_microcredits) != receipt.currency):
        raise ModelRunError("RECEIPT_PRICE_UNAVAILABLE")
    usage = {call.sequence: (call.input_tokens, call.output_tokens) for call in receipt.calls}
    if len(usage) != len(receipt.calls) or sorted(usage) != list(range(1, len(usage) + 1)) or len(usage) > run_call_limit(run):
        raise ModelRunError("RECEIPT_CALL_MISMATCH")
    if run.dispatch_protocol == CALL_PROTOCOL:
        calls = [call for call in call_rows(session, run) if call.state in {"started", "recorded"}]
        if set(usage) != {call.sequence for call in calls} or any(
                usage[call.sequence] != (call.input_tokens, call.output_tokens)
                for call in calls if call.state == "recorded"):
            raise ModelRunError("RECEIPT_CALL_MISMATCH")
    if run.usage_steps_json and any(usage.get(index) != tuple(step)
            for index, step in enumerate(json.loads(run.usage_steps_json), start=1)):
        raise ModelRunError("RECEIPT_CALL_MISMATCH")
    return sum(estimate_revision_cost(price, *step) for step in usage.values())


def close_unknown_reservation(session: Session, workspace_id: str, run_id: str,
                              actor: str, request_id: str, expected_version: int, *,
                              receipt: ReconcileUnknownRequest | None = None) -> ModelUnknownCloseRow:
    """Settle the ledger under its existing locks without completing the Run or Turn."""
    receipt_json = None if receipt is None else json.dumps({
        "evidence_sha256": receipt.evidence_sha256, "currency": receipt.currency,
        "calls": [call.model_dump() for call in sorted(receipt.calls, key=lambda call: call.sequence)],
    }, separators=(",", ":"), sort_keys=True)
    if not session.scalar(select(ModelRunRow.id).where(
            ModelRunRow.id == run_id, ModelRunRow.workspace_id == workspace_id)):
        raise ModelRunError("RUN_NOT_FOUND")
    if not session.scalar(select(ModelBudgetRow).where(
            ModelBudgetRow.workspace_id == workspace_id).with_for_update()):
        raise ModelRunError("BUDGET_NOT_CONFIGURED")
    run = session.scalar(select(ModelRunRow).where(ModelRunRow.id == run_id,
        ModelRunRow.workspace_id == workspace_id).with_for_update())
    if not run:
        raise ModelRunError("RUN_NOT_FOUND")
    existing = session.get(ModelUnknownCloseRow, run_id)
    if existing:
        if (existing.workspace_id == workspace_id and existing.request_id == request_id and
                existing.actor_principal_id == actor and existing.run_version == expected_version + 1 and
                existing.receipt_json == receipt_json):
            return existing
        raise ModelRunError("UNKNOWN_CLOSE_CONFLICT")
    reused = session.scalar(select(ModelUnknownCloseRow.run_id).where(
        ModelUnknownCloseRow.workspace_id == workspace_id,
        ModelUnknownCloseRow.request_id == request_id))
    if reused:
        raise ModelRunError("UNKNOWN_CLOSE_CONFLICT")
    if run.state != "unknown" or run.version != expected_version:
        raise ModelRunError("UNKNOWN_CLOSE_NOT_ELIGIBLE")
    reservation = session.scalar(select(ModelBudgetReservationRow).where(
        ModelBudgetReservationRow.workspace_id == workspace_id,
        ModelBudgetReservationRow.run_id == run_id).with_for_update())
    if not reservation_matches(run, reservation) or reservation.state != "reserved":
        raise ModelRunError("RESERVATION_UNAVAILABLE")
    charge = (receipt_charge(session, run, receipt) if receipt is not None else
              reservation.reserved_microcredits or reservation.reserved_microusd)
    settle_model_budget(session, workspace_id, run_id, charge)
    run.version += 1
    record_run_state(session, workspace_id, run_id, run.version, "unknown",
                     "UNKNOWN_RESERVATION_RECONCILED" if receipt else "UNKNOWN_RESERVATION_CHARGED_FULL")
    credits = reservation.reserved_microcredits is not None
    row = ModelUnknownCloseRow(workspace_id=workspace_id, run_id=run_id,
        request_id=request_id, actor_principal_id=actor,
        charged_microusd=0 if credits else charge, charged_microcredits=charge if credits else None,
        receipt_json=receipt_json,
        run_version=run.version)
    session.add(row)
    session.flush()
    return row


def closure_amount(row: ModelUnknownCloseRow) -> dict:
    if row.charged_microcredits is not None:
        return {"currency": CODEX_CREDIT, "charged_microcredits": row.charged_microcredits}
    return {"charged_microusd": row.charged_microusd}


def closure_source(row: ModelUnknownCloseRow) -> str:
    return "operator_reviewed_usage" if row.receipt_json else "conservative_declared_max"


def close_view(row: ModelUnknownCloseRow) -> dict:
    created = row.created_at.replace(tzinfo=timezone.utc) if row.created_at.tzinfo is None else row.created_at
    return {"run_id": row.run_id, "state": "unknown", "reservation_state": "settled",
            **closure_amount(row),
            "source": closure_source(row), "version": row.run_version,
            "created_at": created}


def model_identity(run: ModelRunRow) -> dict | None:
    try:
        snapshot = json.loads(run.config_snapshot_json)
    except (ValueError, TypeError):
        return None
    if isinstance(snapshot, dict):
        provider = snapshot.get("provider_kind")
        model = snapshot.get("model_id")
        if (provider in ("nine_router", "openai_compatible") and isinstance(model, str)
                and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}", model)):
            return {"provider_kind": provider, "model_id": model}
    return None


def register_unknown_close_routes(app: FastAPI, factory: sessionmaker) -> None:
    @app.get("/api/workspaces/{workspace_id}/model-runs/unknown")
    def list_unknown(workspace_id: str, limit: int = Query(default=50, ge=1, le=100),
                     after: UUID | None = None):
        with factory() as session:
            query = (select(ModelRunRow, ModelBudgetReservationRow, ModelUnknownCloseRow)
                .join(ModelBudgetReservationRow,
                      (ModelBudgetReservationRow.workspace_id == ModelRunRow.workspace_id) &
                      (ModelBudgetReservationRow.run_id == ModelRunRow.id))
                .outerjoin(ModelUnknownCloseRow,
                    (ModelUnknownCloseRow.workspace_id == ModelRunRow.workspace_id) &
                    (ModelUnknownCloseRow.run_id == ModelRunRow.id))
                .where(ModelRunRow.workspace_id == workspace_id, ModelRunRow.state == "unknown")
                .order_by(ModelRunRow.id).limit(limit + 1))
            if after:
                query = query.where(ModelRunRow.id > str(after))
            rows = session.execute(query).all()
            page = rows[:limit]
            calls = {}
            if page:
                call_query = select(ModelRunCallRow).where(
                    ModelRunCallRow.workspace_id == workspace_id,
                    ModelRunCallRow.run_id.in_([run.id for run, _, _ in page])
                ).order_by(ModelRunCallRow.run_id, ModelRunCallRow.sequence)
                for call in session.scalars(call_query):
                    calls.setdefault(call.run_id, []).append(call)
            return {"items": [{"run_id": run.id, "run_version": run.version,
                "created_at": run.created_at,
                "reservation_state": reservation.state,
                **{key: value for key, value in reservation_amounts(reservation).items() if not key.startswith("actual_")},
                "charge_source": closure_source(closed) if closed else None,
                "receipt_call_limit": run_call_limit(run) if run.price_revision_id else 0,
                "receipt_has_call_fences": run.dispatch_protocol == CALL_PROTOCOL,
                **({"reviewed_receipt": json.loads(closed.receipt_json), **closure_amount(closed)}
                   if closed and closed.receipt_json else {}),
                "first_usage_recorded": run.usage_steps_json is not None,
                "model": model_identity(run), "model_calls": call_evidence(run, calls.get(run.id, []))}
                for run, reservation, closed in page],
                "next_cursor": rows[limit - 1][0].id if len(rows) > limit else None}

    @app.post("/api/workspaces/{workspace_id}/model-runs/{run_id}/close-unknown")
    def close_unknown(workspace_id: str, run_id: UUID, payload: CloseUnknownRequest,
                      request: Request):
        if payload.confirm_charge_full_reservation is not True:
            raise HTTPException(422, "Explicit full-reservation charge confirmation required")
        return settle(workspace_id, run_id, payload, request)

    @app.post("/api/workspaces/{workspace_id}/model-runs/{run_id}/reconcile-unknown")
    def reconcile_unknown(workspace_id: str, run_id: UUID, payload: ReconcileUnknownRequest, request: Request):
        return settle(workspace_id, run_id, payload, request, receipt=payload)

    def settle(workspace_id: str, run_id: UUID, payload: CloseRequest, request: Request, *,
               receipt: ReconcileUnknownRequest | None = None):
        try:
            with factory.begin() as session:
                try:
                    row = close_unknown_reservation(session, workspace_id, str(run_id),
                        principal(request), payload.request_id, payload.expected_run_version, receipt=receipt)
                except ModelRunError as error:
                    if error.code == "RUN_NOT_FOUND":
                        raise HTTPException(404, "Run not found") from None
                    if error.code == "RECEIPT_CALL_MISMATCH":
                        raise HTTPException(409, "Receipt does not match the recorded model calls") from None
                    if error.code == "RECEIPT_PRICE_UNAVAILABLE":
                        raise HTTPException(409, "Receipt currency does not match an available pinned price") from None
                    raise HTTPException(409, "Run or reservation changed; refresh before closing") from None
                return close_view(row)
        except IntegrityError:
            raise HTTPException(409, "Concurrent close request; refresh") from None
        except ModelBudgetError:
            raise HTTPException(409, "The reviewed usage could not be recorded in the budget") from None
