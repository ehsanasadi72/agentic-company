"""Workspace-admin provider registry; credentials are encrypted and never returned."""
import hmac
import ipaddress
import json
import os
from urllib.parse import unquote, urlsplit
from uuid import UUID, uuid4

from cryptography.fernet import Fernet, InvalidToken
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import ModelConnectionRow, WorkspaceRow
from agentic_company.secrets import read_secret


def validate_url(value: str) -> str:
    if any(c.isspace() or ord(c) < 33 or ord(c) == 127 or c == "\\" for c in value):
        raise ValueError("Invalid endpoint")
    try:
        parts = urlsplit(value)
        host = parts.hostname
        if (parts.scheme != "https" or not host or parts.username is not None or parts.password is not None
                or parts.query or parts.fragment or (parts.port is not None and parts.port != 443)
                or host.lower() == "localhost" or host.lower().endswith((".localhost", ".local", ".internal"))):
            raise ValueError("Invalid endpoint")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            raise ValueError("Invalid endpoint")
    except ValueError:
        raise ValueError("Endpoint must be a public HTTPS URL without credentials") from None
    return value.rstrip("/")


class ConnectionFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=120)
    provider_kind: str = Field(pattern=r"^(nine_router|openai_compatible)$")
    transport: str = Field(pattern=r"^openai_chat$")
    base_url: str = Field(min_length=9, max_length=500)
    api_key: SecretStr

    @field_validator("name")
    @classmethod
    def name_valid(cls, value):
        try:
            value.encode("utf-8")
        except UnicodeError:
            raise ValueError("Invalid name") from None
        if any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError("Invalid name")
        return value

    @field_validator("base_url")
    @classmethod
    def endpoint_valid(cls, value):
        return validate_url(value)

    @field_validator("api_key")
    @classmethod
    def key_valid(cls, value):
        raw = value.get_secret_value()
        if not 1 <= len(raw) <= 4096 or any(ord(c) < 33 or ord(c) == 127 for c in raw):
            raise ValueError("Invalid credential")
        try:
            raw.encode("utf-8")
        except UnicodeError:
            raise ValueError("Invalid credential") from None
        return value

    @model_validator(mode="after")
    def credential_not_in_metadata(self):
        key = self.api_key.get_secret_value()
        if len(key) >= 8 and (key in self.name or key in unquote(self.base_url)):
            raise ValueError("Credential must be supplied only in the API key field")
        return self


class ConnectionCreate(ConnectionFields):
    request_id: UUID


class ConnectionReplace(ConnectionFields):
    expected_version: int = Field(ge=1)


class ConnectionDisable(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)


def cipher() -> Fernet:
    if os.getenv("AGENTIC_COMPANY_PROVIDER_MASTER_KEY") or not os.getenv("AGENTIC_COMPANY_PROVIDER_MASTER_KEY_FILE"):
        raise HTTPException(503, "Provider credential storage is not configured")
    try:
        key = read_secret("AGENTIC_COMPANY_PROVIDER_MASTER_KEY")
        return Fernet(key.encode("ascii") if key else b"")
    except (RuntimeError, ValueError, UnicodeError, TypeError):
        raise HTTPException(503, "Provider credential storage is unavailable") from None


def seal(box: Fernet, wid: str, cid: str, payload: ConnectionFields) -> str:
    envelope = {"workspace_id": wid, "connection_id": cid, "base_url": payload.base_url,
                "provider_kind": payload.provider_kind, "transport": payload.transport,
                "api_key": payload.api_key.get_secret_value()}
    return box.encrypt(json.dumps(envelope, ensure_ascii=False, separators=(",", ":")).encode()).decode("ascii")


def matches(box: Fernet, row: ModelConnectionRow, payload: ConnectionFields) -> bool:
    try:
        saved = json.loads(box.decrypt(row.credential_envelope.encode("ascii")))
        return (saved["workspace_id"] == row.workspace_id and saved["connection_id"] == row.id
                and saved["base_url"] == row.base_url == payload.base_url
                and saved["provider_kind"] == row.provider_kind == payload.provider_kind
                and saved["transport"] == row.transport == payload.transport
                and row.name == payload.name and hmac.compare_digest(
                    saved["api_key"].encode("utf-8"), payload.api_key.get_secret_value().encode("utf-8")))
    except (InvalidToken, ValueError, KeyError, TypeError, UnicodeError):
        raise HTTPException(503, "Provider credential storage is unavailable") from None


def read_bound_envelope(box: Fernet, row: ModelConnectionRow) -> dict:
    try:
        old = json.loads(box.decrypt(row.credential_envelope.encode("ascii")))
        if (old["workspace_id"] != row.workspace_id or old["connection_id"] != row.id or
                old["base_url"] != row.base_url or old["provider_kind"] != row.provider_kind or
                old["transport"] != row.transport or not isinstance(old["api_key"], str) or not old["api_key"]):
            raise ValueError("Invalid envelope")
        return old
    except (InvalidToken, ValueError, KeyError, TypeError, UnicodeError):
        raise HTTPException(503, "Provider credential storage is unavailable") from None


def verify_envelope(box: Fernet, row: ModelConnectionRow) -> None:
    read_bound_envelope(box, row)


def connection_view(row):
    return {"id": row.id, "workspace_id": row.workspace_id, "name": row.name,
            "provider_kind": row.provider_kind, "transport": row.transport, "base_url": row.base_url,
            "enabled": row.enabled, "version": row.version, "credential_saved": True,
            "connectivity": "not_checked", "execution_available": False}


def register_model_connection_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/model-connections"

    def scoped(session, wid, cid):
        row = session.get(ModelConnectionRow, cid)
        if not row or row.workspace_id != wid:
            raise HTTPException(404, "Connection not found")
        return row

    @app.get(base)
    def list_connections(workspace_id: str):
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            rows = session.scalars(select(ModelConnectionRow).where(
                ModelConnectionRow.workspace_id == workspace_id).order_by(ModelConnectionRow.created_at)).all()
            return [connection_view(row) for row in rows]

    @app.post(base, status_code=201)
    def create_connection(workspace_id: str, payload: ConnectionCreate):
        box = cipher()
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            def existing():
                row = session.scalar(select(ModelConnectionRow).where(ModelConnectionRow.workspace_id == workspace_id,
                    ModelConnectionRow.request_key == str(payload.request_id)))
                if row and not matches(box, row, payload):
                    raise HTTPException(409, "Request ID already used for another connection")
                return row
            row = existing()
            if row:
                return connection_view(row)
            cid = str(uuid4())
            row = ModelConnectionRow(id=cid, workspace_id=workspace_id, request_key=str(payload.request_id),
                name=payload.name, provider_kind=payload.provider_kind, transport=payload.transport,
                base_url=payload.base_url, credential_envelope=seal(box, workspace_id, cid, payload))
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                row = existing()
                if not row:
                    raise HTTPException(409, "Concurrent connection creation") from None
            return connection_view(row)

    @app.put(base + "/{connection_id}")
    def replace_connection(workspace_id: str, connection_id: str, payload: ConnectionReplace):
        box = cipher()
        with factory() as session:
            row = scoped(session, workspace_id, connection_id)
            if row.version != payload.expected_version or not row.enabled:
                raise HTTPException(409, "Connection changed or disabled")
            verify_envelope(box, row)
            changed = session.execute(update(ModelConnectionRow).where(ModelConnectionRow.id == connection_id,
                ModelConnectionRow.workspace_id == workspace_id, ModelConnectionRow.version == payload.expected_version,
                ModelConnectionRow.enabled.is_(True)).values(name=payload.name, provider_kind=payload.provider_kind,
                transport=payload.transport, base_url=payload.base_url,
                credential_envelope=seal(box, workspace_id, connection_id, payload), version=ModelConnectionRow.version + 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "Connection changed or disabled")
            session.commit()
            session.refresh(row)
            return connection_view(row)

    @app.post(base + "/{connection_id}/enable")
    def enable_connection(workspace_id: str, connection_id: str, payload: ConnectionDisable):
        box = cipher()
        with factory() as session:
            row = scoped(session, workspace_id, connection_id)
            if row.enabled or row.version != payload.expected_version:
                raise HTTPException(409, "Connection changed or enabled")
            verify_envelope(box, row)
            changed = session.execute(update(ModelConnectionRow).where(ModelConnectionRow.id == connection_id,
                ModelConnectionRow.workspace_id == workspace_id, ModelConnectionRow.version == payload.expected_version,
                ModelConnectionRow.enabled.is_(False)).values(enabled=True, version=ModelConnectionRow.version + 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "Connection changed or enabled")
            session.commit()
            session.refresh(row)
            return connection_view(row)

    @app.post(base + "/{connection_id}/disable")
    def disable_connection(workspace_id: str, connection_id: str, payload: ConnectionDisable):
        with factory() as session:
            row = scoped(session, workspace_id, connection_id)
            if not row.enabled or row.version != payload.expected_version:
                raise HTTPException(409, "Connection changed or disabled")
            changed = session.execute(update(ModelConnectionRow).where(ModelConnectionRow.id == connection_id,
                ModelConnectionRow.workspace_id == workspace_id, ModelConnectionRow.version == payload.expected_version,
                ModelConnectionRow.enabled.is_(True)).values(enabled=False, version=ModelConnectionRow.version + 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "Connection changed or disabled")
            session.commit()
            session.refresh(row)
            return connection_view(row)
