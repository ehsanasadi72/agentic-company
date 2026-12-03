"""Manually registered model selections; no discovery or model execution."""
import hashlib
import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import ModelConnectionRow, ModelProfileRow
from agentic_company.model_capacity import latest_capacity
from agentic_company.model_connections import cipher, read_bound_envelope
from agentic_company.model_prices import latest_price

ModelIdentifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}$")]


class ModelProfileCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    request_id: UUID
    expected_connection_version: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=120)
    model_id: ModelIdentifier
    reasoning_effort: Literal["none", "low", "medium", "high", "xhigh"] = "medium"
    timeout_seconds: int = Field(default=60, ge=5, le=300)
    image_input_enabled: StrictBool = False
    tool_calling_enabled: StrictBool = True
    structured_output_enabled: StrictBool = False
    response_model_id: ModelIdentifier | None = None

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise ValueError("Invalid name") from None
        if any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Invalid name")
        return value


class ModelProfileState(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)
    expected_connection_version: int = Field(ge=1)


class ModelProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    expected_version: int = Field(ge=1)
    expected_connection_version: int = Field(ge=1)
    name: str = Field(min_length=2, max_length=120)
    reasoning_effort: Literal["none", "low", "medium", "high", "xhigh"]
    timeout_seconds: int = Field(ge=5, le=300)
    image_input_enabled: StrictBool | None = None
    tool_calling_enabled: StrictBool | None = None
    structured_output_enabled: StrictBool | None = None
    response_model_id: ModelIdentifier | None = None

    _valid_name = field_validator("name")(ModelProfileCreate.valid_name.__func__)


class ModelProfileConfirmation(ModelProfileState):
    confirm: Literal[True]


def request_digest(connection_id: str, payload: ModelProfileCreate) -> str:
    values = [connection_id, payload.expected_connection_version, payload.name, payload.model_id,
              payload.reasoning_effort, payload.timeout_seconds, payload.image_input_enabled,
              payload.tool_calling_enabled, payload.structured_output_enabled, payload.response_model_id]
    return hashlib.sha256(json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def model_view(row, connection):
    return {"id": row.id, "workspace_id": row.workspace_id, "connection_id": row.connection_id,
            "name": row.name, "model_id": row.model_id, "reasoning_effort": row.reasoning_effort,
            "image_input_enabled": row.image_input_enabled,
            "tool_calling_enabled": row.tool_calling_enabled,
            "structured_output_enabled": row.structured_output_enabled,
            "response_model_id": row.response_model_id,
            "timeout_seconds": row.timeout_seconds, "enabled": row.enabled, "version": row.version,
            "connection_enabled": connection.enabled, "connection_version": connection.version,
            "connection_version_at_registration": row.connection_version,
            "availability": "not_checked", "execution_available": False}


def register_model_profile_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/model-connections/{connection_id}/models"

    def connection(session, wid, cid, lock=False):
        statement = select(ModelConnectionRow).where(ModelConnectionRow.id == cid,
            ModelConnectionRow.workspace_id == wid)
        row = session.scalar(statement.with_for_update() if lock else statement)
        if not row:
            raise HTTPException(404, "Connection not found")
        return row

    @app.get(base)
    def list_models(workspace_id: str, connection_id: str,
                    limit: int = Query(default=50, ge=1, le=100), after: str | None = Query(default=None, max_length=36)):
        with factory() as session:
            provider = connection(session, workspace_id, connection_id)
            query = select(ModelProfileRow).where(ModelProfileRow.workspace_id == workspace_id,
                ModelProfileRow.connection_id == connection_id).order_by(ModelProfileRow.id).limit(limit + 1)
            if after:
                try:
                    query = query.where(ModelProfileRow.id > str(UUID(after)))
                except ValueError:
                    raise HTTPException(422, "Invalid cursor") from None
            rows = list(session.scalars(query))
            return {"items": [model_view(row, provider) for row in rows[:limit]],
                    "next_cursor": rows[limit - 1].id if len(rows) > limit else None}

    @app.post(base, status_code=201)
    def create_model(workspace_id: str, connection_id: str, payload: ModelProfileCreate):
        digest = request_digest(connection_id, payload)
        with factory() as session:
            provider = connection(session, workspace_id, connection_id, lock=True)
            def existing():
                row = session.scalar(select(ModelProfileRow).where(ModelProfileRow.workspace_id == workspace_id,
                    ModelProfileRow.request_key == str(payload.request_id)))
                if row and (row.connection_id != connection_id or row.request_sha256 != digest):
                    raise HTTPException(409, "Request ID already used for another model")
                return row
            row = existing()
            if row:
                return model_view(row, provider)
            if not provider.enabled or provider.version != payload.expected_connection_version:
                raise HTTPException(409, "Connection changed or disabled")
            secret = read_bound_envelope(cipher(), provider)["api_key"]
            if len(secret) >= 8 and any(secret in value for value in
                                        (payload.name, payload.model_id, payload.response_model_id or "")):
                raise HTTPException(422, "Credential must not be supplied as model metadata")
            row = ModelProfileRow(workspace_id=workspace_id, connection_id=connection_id,
                request_key=str(payload.request_id), request_sha256=digest, connection_version=provider.version,
                name=payload.name, model_id=payload.model_id, reasoning_effort=payload.reasoning_effort,
                timeout_seconds=payload.timeout_seconds, image_input_enabled=payload.image_input_enabled,
                tool_calling_enabled=payload.tool_calling_enabled,
                structured_output_enabled=payload.structured_output_enabled,
                response_model_id=payload.response_model_id)
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                row = existing()
                if not row:
                    raise HTTPException(409, "Model already registered or conflicting request") from None
            return model_view(row, provider)

    @app.put(base + "/{profile_id}")
    def update_model(workspace_id: str, connection_id: str, profile_id: str, payload: ModelProfileUpdate):
        with factory() as session:
            provider = connection(session, workspace_id, connection_id, lock=True)
            row = session.get(ModelProfileRow, profile_id)
            if not row or row.workspace_id != workspace_id or row.connection_id != connection_id:
                raise HTTPException(404, "Model profile not found")
            if (not provider.enabled or not row.enabled or provider.version != payload.expected_connection_version
                    or row.version != payload.expected_version):
                raise HTTPException(409, "Model or connection changed")
            secret = read_bound_envelope(cipher(), provider)["api_key"]
            if len(secret) >= 8 and (secret in payload.name or secret in (payload.response_model_id or "")):
                raise HTTPException(422, "Credential must not be supplied as model metadata")
            compatibility = {
                key: value for key, value in payload.model_dump(
                    exclude_unset=True,
                    include={"image_input_enabled", "tool_calling_enabled",
                             "structured_output_enabled", "response_model_id"},
                ).items()
                if value is not None or key == "response_model_id"
            }
            if compatibility and row.connection_version != provider.version:
                raise HTTPException(409, "Confirm the current connection before editing model compatibility")
            changed = session.execute(update(ModelProfileRow).where(ModelProfileRow.id == profile_id,
                ModelProfileRow.workspace_id == workspace_id, ModelProfileRow.connection_id == connection_id,
                ModelProfileRow.version == payload.expected_version, ModelProfileRow.enabled.is_(True))
                .values(name=payload.name, reasoning_effort=payload.reasoning_effort,
                        timeout_seconds=payload.timeout_seconds, version=ModelProfileRow.version + 1, **compatibility))
            if changed.rowcount != 1:
                raise HTTPException(409, "Model or connection changed")
            session.commit()
            session.refresh(row)
            return model_view(row, provider)

    def change_state(workspace_id, connection_id, profile_id, payload, desired):
        with factory() as session:
            provider = connection(session, workspace_id, connection_id, lock=True)
            row = session.get(ModelProfileRow, profile_id)
            if not row or row.workspace_id != workspace_id or row.connection_id != connection_id:
                raise HTTPException(404, "Model profile not found")
            if (row.version != payload.expected_version or provider.version != payload.expected_connection_version
                    or row.enabled == desired or (desired and not provider.enabled)):
                raise HTTPException(409, "Model or connection changed")
            if desired:
                read_bound_envelope(cipher(), provider)
            changed = session.execute(update(ModelProfileRow).where(ModelProfileRow.id == profile_id,
                ModelProfileRow.workspace_id == workspace_id, ModelProfileRow.connection_id == connection_id,
                ModelProfileRow.version == payload.expected_version, ModelProfileRow.enabled.is_(not desired))
                .values(enabled=desired, version=ModelProfileRow.version + 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "Model or connection changed")
            session.commit()
            session.refresh(row)
            return model_view(row, provider)

    @app.post(base + "/{profile_id}/disable")
    def disable_model(workspace_id: str, connection_id: str, profile_id: str, payload: ModelProfileState):
        return change_state(workspace_id, connection_id, profile_id, payload, False)

    @app.post(base + "/{profile_id}/enable")
    def enable_model(workspace_id: str, connection_id: str, profile_id: str, payload: ModelProfileState):
        return change_state(workspace_id, connection_id, profile_id, payload, True)

    @app.post(base + "/{profile_id}/reconfirm")
    def reconfirm_model(workspace_id: str, connection_id: str, profile_id: str, payload: ModelProfileConfirmation):
        with factory.begin() as session:
            provider = connection(session, workspace_id, connection_id, lock=True)
            row = session.get(ModelProfileRow, profile_id)
            if not row or row.workspace_id != workspace_id or row.connection_id != connection_id:
                raise HTTPException(404, "Model profile not found")
            if not provider.enabled or not row.enabled or provider.version != payload.expected_connection_version:
                raise HTTPException(409, "Model or connection changed")
            if (row.connection_version == provider.version and
                    row.version in (payload.expected_version, payload.expected_version + 1)):
                return model_view(row, provider)
            if row.version != payload.expected_version:
                raise HTTPException(409, "Model or connection changed")
            read_bound_envelope(cipher(), provider)
            price = latest_price(session, workspace_id, profile_id)
            capacity = latest_capacity(session, workspace_id, profile_id)
            changed = session.execute(update(ModelProfileRow).where(
                ModelProfileRow.id == profile_id, ModelProfileRow.version == payload.expected_version,
                ModelProfileRow.connection_version == row.connection_version,
            ).values(connection_version=provider.version, version=row.version + 1,
                     image_input_enabled=False, response_model_id=None,
                     minimum_price_revision=price.revision + 1 if price else 1,
                     minimum_capacity_revision=capacity.revision + 1 if capacity else 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "Model or connection changed")
            session.refresh(row)
            return model_view(row, provider)
