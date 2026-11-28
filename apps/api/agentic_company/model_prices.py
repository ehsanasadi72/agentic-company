"""Versioned declared text-token rates and a conservative arithmetic estimate.

This is not a provider quote or proof of a token bound. It excludes unconfigured
fees, multimodal/cached token categories, taxes and currency conversion. Explicit
chat admission uses these declared rates with operator-attested model limits.
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from agentic_company.db import ModelConnectionRow, ModelPriceRevisionRow, ModelProfileRow
from agentic_company.model_budget_units import CODEX_CREDIT, budget_unit

MAX_RATE = 1_000_000_000_000
MAX_TOKENS = 10_000_000


class PriceUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=0)
    expected_connection_version: int = Field(ge=1)
    expected_model_version: int = Field(ge=1)
    input_microusd_per_million: int | None = Field(default=None, ge=0, le=MAX_RATE)
    output_microusd_per_million: int | None = Field(default=None, ge=0, le=MAX_RATE)
    input_microcredits_per_million: int | None = Field(default=None, ge=1, le=MAX_RATE)
    output_microcredits_per_million: int | None = Field(default=None, ge=1, le=MAX_RATE)

    @model_validator(mode="after")
    def one_complete_rate(self):
        dollars = (self.input_microusd_per_million, self.output_microusd_per_million)
        credits = (self.input_microcredits_per_million, self.output_microcredits_per_million)
        if not ((None not in dollars and credits == (None, None)) or
                (None not in credits and dollars == (None, None))):
            raise ValueError("Provide a complete price in one currency")
        return self


def estimate_text_cost(input_tokens_upper_bound: int, output_tokens_upper_bound: int,
                       input_rate: int, output_rate: int) -> int:
    values = (input_tokens_upper_bound, output_tokens_upper_bound, input_rate, output_rate)
    if any(type(value) is not int or value < 0 for value in values):
        raise ValueError("Invalid cost inputs")
    if max(input_tokens_upper_bound, output_tokens_upper_bound) > MAX_TOKENS or max(input_rate, output_rate) > MAX_RATE:
        raise ValueError("Cost inputs exceed configured bounds")
    # Rounding each component upward avoids under-reserving fractional microdollars.
    return ((input_tokens_upper_bound * input_rate + 999_999) // 1_000_000 +
            (output_tokens_upper_bound * output_rate + 999_999) // 1_000_000)


def estimate_revision_cost(row, input_tokens: int, output_tokens: int) -> int:
    if row.input_microcredits_per_million is not None:
        # The transport reports total input. Charging all of it at the uncached
        # rate produces a conservative application estimate.
        return estimate_text_cost(input_tokens, output_tokens, row.input_microcredits_per_million,
                                  row.output_microcredits_per_million)
    return estimate_text_cost(input_tokens, output_tokens, row.input_microusd_per_million,
                              row.output_microusd_per_million)


def view(row):
    if row and budget_unit(row.input_microcredits_per_million) == CODEX_CREDIT:
        return {**view(None), "configured": True, "revision": row.revision, "currency": CODEX_CREDIT,
                "input_microcredits_per_million": row.input_microcredits_per_million,
                "output_microcredits_per_million": row.output_microcredits_per_million}
    return {"configured": row is not None, "revision": row.revision if row else 0,
            "input_microusd_per_million": row.input_microusd_per_million if row else None,
            "output_microusd_per_million": row.output_microusd_per_million if row else None,
            "currency": "USD", "source": "administrator_declared", "verified": False,
            "estimation_available": False}


def latest_price(session, workspace_id, profile_id):
    return session.scalar(select(ModelPriceRevisionRow).where(ModelPriceRevisionRow.workspace_id == workspace_id,
        ModelPriceRevisionRow.model_profile_id == profile_id).order_by(ModelPriceRevisionRow.revision.desc()).limit(1))


def confirmed_price(session, workspace_id, profile_id):
    price = latest_price(session, workspace_id, profile_id)
    profile = session.get(ModelProfileRow, profile_id)
    if (price and profile and profile.workspace_id == workspace_id and price.connection_id == profile.connection_id
            and price.revision >= (profile.minimum_price_revision or 1)):
        return price
    return None


def register_model_price_routes(app: FastAPI, factory: sessionmaker):
    route = "/api/workspaces/{workspace_id}/model-connections/{connection_id}/models/{profile_id}/pricing"

    def scoped(session, workspace_id, connection_id, profile_id, *, lock=False):
        query = select(ModelConnectionRow).where(ModelConnectionRow.id == connection_id,
                                                ModelConnectionRow.workspace_id == workspace_id)
        connection = session.scalar(query.with_for_update() if lock else query)
        model = session.get(ModelProfileRow, profile_id)
        if not connection or not model or model.workspace_id != workspace_id or model.connection_id != connection_id:
            raise HTTPException(404, "Model profile not found")
        return connection, model

    @app.get(route)
    def read_price(workspace_id: str, connection_id: str, profile_id: str):
        with factory() as session:
            _, model = scoped(session, workspace_id, connection_id, profile_id)
            row = latest_price(session, workspace_id, profile_id)
            if row and row.revision < (model.minimum_price_revision or 1):
                return {**view(None), "revision": row.revision}
            return view(row)

    @app.put(route)
    def update_price(workspace_id: str, connection_id: str, profile_id: str, payload: PriceUpdate):
        with factory() as session:
            connection, model = scoped(session, workspace_id, connection_id, profile_id, lock=True)
            previous = latest_price(session, workspace_id, profile_id)
            if ((previous.revision if previous else 0) != payload.expected_revision or
                    connection.version != payload.expected_connection_version or model.version != payload.expected_model_version or
                    not connection.enabled or not model.enabled):
                raise HTTPException(409, "Pricing, model or connection changed")
            if payload.input_microcredits_per_million is not None and not (
                    connection.provider_kind == "nine_router" and model.model_id.startswith("cx/")):
                raise HTTPException(422, "Codex credit rates require a direct 9Router Codex model")
            revision = ModelPriceRevisionRow(workspace_id=workspace_id, connection_id=connection_id,
                model_profile_id=profile_id, revision=payload.expected_revision + 1,
                input_microusd_per_million=payload.input_microusd_per_million or 0,
                output_microusd_per_million=payload.output_microusd_per_million or 0,
                input_microcredits_per_million=payload.input_microcredits_per_million,
                output_microcredits_per_million=payload.output_microcredits_per_million)
            session.add(revision)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Pricing changed") from None
            return view(revision)
