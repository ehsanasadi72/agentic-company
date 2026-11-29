"""Admin-only policy for the transaction-bound model budget ledger."""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import ModelBudgetRow, WorkspaceRow
from agentic_company.model_budgets import MAX_MICROUSD
from agentic_company.model_budget_units import BudgetUnit, USD, budget_fields, budget_unit


class BudgetPolicyUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_version: int = Field(ge=0)
    limit_microusd: int | None = Field(default=None, ge=0, le=MAX_MICROUSD)
    limit_microcredits: int | None = Field(default=None, ge=0, le=MAX_MICROUSD)

    @model_validator(mode="after")
    def one_limit(self):
        if (self.limit_microusd is None) == (self.limit_microcredits is None):
            raise ValueError("Provide a budget limit in one currency")
        return self

    @property
    def unit(self) -> BudgetUnit:
        return budget_unit(self.limit_microcredits)

    @property
    def amount(self) -> int:
        return self.limit_microcredits if self.limit_microcredits is not None else self.limit_microusd


def budget_view(row, currency: BudgetUnit = USD):
    limit, reserved, spent = budget_fields(currency)
    maximum = getattr(row, limit) if row else None
    return {"configured": maximum is not None, "currency": currency, "period": "fixed",
            limit: maximum, reserved: getattr(row, reserved) if row else 0,
            spent: getattr(row, spent) if row else 0,
            "version": row.version if row else 0, "enforcement_available": False}


def register_model_budget_policy_routes(app: FastAPI, factory: sessionmaker):
    route = "/api/workspaces/{workspace_id}/model-connections/budget-policy/current"

    @app.get(route)
    def read_policy(workspace_id: str, currency: BudgetUnit = USD):
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            return budget_view(session.get(ModelBudgetRow, workspace_id), currency)

    @app.put(route)
    def update_policy(workspace_id: str, payload: BudgetPolicyUpdate):
        limit, reserved, spent = budget_fields(payload.unit)
        amount = payload.amount
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            row = session.scalar(select(ModelBudgetRow).where(ModelBudgetRow.workspace_id == workspace_id).with_for_update())
            if row is None:
                if payload.expected_version != 0:
                    raise HTTPException(409, "Budget policy changed")
                row = ModelBudgetRow(workspace_id=workspace_id, **{"limit_microusd": 0, limit: amount}, version=1)
                session.add(row)
                try:
                    session.commit()
                except IntegrityError:
                    session.rollback()
                    raise HTTPException(409, "Budget policy changed") from None
            else:
                if row.version != payload.expected_version:
                    raise HTTPException(409, "Budget policy changed")
                if amount < getattr(row, reserved) + getattr(row, spent):
                    raise HTTPException(409, "Limit is below recorded and reserved spending")
                changed = session.execute(update(ModelBudgetRow).where(ModelBudgetRow.workspace_id == workspace_id,
                    ModelBudgetRow.version == payload.expected_version,
                    getattr(ModelBudgetRow, reserved) + getattr(ModelBudgetRow, spent) <= amount)
                    .values({limit: amount, "version": ModelBudgetRow.version + 1}))
                if changed.rowcount != 1:
                    raise HTTPException(409, "Budget policy changed")
                session.commit()
                session.refresh(row)
            return budget_view(row, payload.unit)
