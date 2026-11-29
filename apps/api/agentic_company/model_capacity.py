"""Immutable operator-attested model limits for conservative admission."""
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import ModelCapacityRevisionRow, ModelConnectionRow, ModelProfileRow
from agentic_company.model_prices import MAX_TOKENS


class CapacityUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected_revision: int = Field(ge=0)
    expected_connection_version: int = Field(ge=1)
    expected_model_version: int = Field(ge=1)
    context_tokens: int = Field(ge=1, le=MAX_TOKENS)
    output_tokens: int = Field(ge=1, le=MAX_TOKENS)
    source_kind: Literal["provider_documented", "operator_contract"]

    @model_validator(mode="after")
    def output_fits_context(self):
        if self.output_tokens > self.context_tokens:
            raise ValueError("Output limit exceeds context limit")
        return self


def latest_capacity(session: Session, workspace_id: str, profile_id: str) -> ModelCapacityRevisionRow | None:
    return session.scalar(select(ModelCapacityRevisionRow).where(
        ModelCapacityRevisionRow.workspace_id == workspace_id,
        ModelCapacityRevisionRow.model_profile_id == profile_id)
        .order_by(ModelCapacityRevisionRow.revision.desc()).limit(1))


def confirmed_capacity(session: Session, workspace_id: str, profile_id: str) -> ModelCapacityRevisionRow | None:
    capacity = latest_capacity(session, workspace_id, profile_id)
    profile = session.get(ModelProfileRow, profile_id)
    if (capacity and profile and profile.workspace_id == workspace_id
            and capacity.connection_id == profile.connection_id
            and capacity.revision >= (profile.minimum_capacity_revision or 1)):
        return capacity
    return None


def capacity_view(row: ModelCapacityRevisionRow | None) -> dict:
    return {"configured": row is not None, "revision": row.revision if row else 0,
            "context_tokens": row.context_tokens if row else None,
            "output_tokens": row.output_tokens if row else None,
            "source_kind": row.source_kind if row else None,
            "verified_by_provider": False}


def register_model_capacity_routes(app: FastAPI, factory: sessionmaker):
    route = "/api/workspaces/{workspace_id}/model-connections/{connection_id}/models/{profile_id}/capacity"

    def scoped(session: Session, workspace_id: str, connection_id: str, profile_id: str, *, lock: bool = False):
        query = select(ModelConnectionRow).where(ModelConnectionRow.id == connection_id,
                                                 ModelConnectionRow.workspace_id == workspace_id)
        connection = session.scalar(query.with_for_update() if lock else query)
        model = session.get(ModelProfileRow, profile_id)
        if (not connection or not model or model.workspace_id != workspace_id or
                model.connection_id != connection_id):
            raise HTTPException(404, "Model profile not found")
        return connection, model

    @app.get(route)
    def read_capacity(workspace_id: str, connection_id: str, profile_id: str):
        with factory() as session:
            _, model = scoped(session, workspace_id, connection_id, profile_id)
            row = latest_capacity(session, workspace_id, profile_id)
            if row and row.revision < (model.minimum_capacity_revision or 1):
                return {**capacity_view(None), "revision": row.revision}
            return capacity_view(row)

    @app.put(route)
    def update_capacity(workspace_id: str, connection_id: str, profile_id: str,
                        payload: CapacityUpdate, request: Request):
        actor = principal(request)
        with factory() as session:
            connection, model = scoped(session, workspace_id, connection_id, profile_id, lock=True)
            previous = latest_capacity(session, workspace_id, profile_id)
            if ((previous.revision if previous else 0) != payload.expected_revision or
                    connection.version != payload.expected_connection_version or
                    model.version != payload.expected_model_version or
                    not connection.enabled or not model.enabled):
                raise HTTPException(409, "Capacity, model or connection changed")
            row = ModelCapacityRevisionRow(workspace_id=workspace_id, connection_id=connection_id,
                model_profile_id=profile_id, revision=payload.expected_revision + 1,
                context_tokens=payload.context_tokens, output_tokens=payload.output_tokens,
                source_kind=payload.source_kind, confirmed_by_principal_id=actor)
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Capacity changed") from None
            return capacity_view(row)
