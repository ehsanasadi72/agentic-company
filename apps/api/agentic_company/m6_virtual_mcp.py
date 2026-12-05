"""Explicit operator bindings for a private virtual native-read MCP gateway.

Aliases select existing grants, never create permission. No downstream network,
credential issuance, remote tools, writes, or shared session is enabled here.
"""
from __future__ import annotations

import json
import os
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, model_validator

from agentic_company.m6_service_mcp import ReadExposure, _grant, _pairs, receive_catalog
from agentic_company.service_identity import SERVICE_VIRTUAL_MCP
from agentic_company.workspace_invitations import lock_membership_workspace

ENV = "AGENTIC_COMPANY_MCP_VIRTUAL_SERVERS"


class Binding(BaseModel):
    model_config = ConfigDict(extra="forbid")
    alias: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,31}$")
    grant_id: UUID


class Gateway(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workspace_id: UUID
    name: str = Field(pattern=r"^[a-z][a-z0-9_-]{0,31}$")
    bindings: list[Binding] = Field(min_length=1, max_length=16)

    @model_validator(mode="after")
    def distinct(self):
        if (len({item.alias for item in self.bindings}) != len(self.bindings)
                or len({item.grant_id for item in self.bindings}) != len(self.bindings)):
            raise ValueError("Duplicate gateway binding")
        return self


def configured_gateway(wid, name):
    raw = os.getenv(ENV, "[]")
    try:
        if len(raw.encode("utf-8")) > 65536:
            raise ValueError("Gateway configuration exceeds limit")
        value = json.loads(raw, object_pairs_hook=_pairs)
        if not isinstance(value, list) or len(value) > 32:
            raise ValueError("Invalid gateway configuration")
        gateways = [Gateway.model_validate(item) for item in value]
        index = {(str(item.workspace_id), item.name): item for item in gateways}
        if len(index) != len(gateways):
            raise ValueError("Duplicate gateway")
    except (ValueError, UnicodeError, RecursionError):
        raise HTTPException(503, "Virtual MCP configuration unavailable") from None
    gateway = index.get((wid, name))
    if gateway is None:
        raise HTTPException(404, "Virtual MCP unavailable")
    return gateway


def _catalog(session, security, request, wid, name):
    gateway = configured_gateway(wid, name)
    lock_membership_workspace(session, wid)
    items = []
    for binding in sorted(gateway.bindings, key=lambda item: item.alias):
        try:
            grant, intent, _, title = _grant(session, security, request, wid, str(binding.grant_id))
        except HTTPException as exc:
            if exc.status_code not in (403, 404):
                raise
            continue
        prefix = "native." + binding.alias
        items.append(ReadExposure(
            grant, intent, prefix + "." + grant.operation,
            "agentic-company://virtual/" + wid + "/" + name + "/" + binding.alias,
            prefix + ".summarize_snapshot", title))
    if not items:
        raise HTTPException(404, "Virtual MCP unavailable")
    return items


def register_virtual_mcp_routes(app: FastAPI, security):
    @app.get(SERVICE_VIRTUAL_MCP)
    def no_server_stream(workspace_id: UUID, server_name: str, request: Request):
        with security.factory() as session:
            _catalog(session, security, request, str(workspace_id), server_name)
        return Response(status_code=405, headers={"Allow": "POST", "Cache-Control": "no-store"})

    @app.post(SERVICE_VIRTUAL_MCP)
    async def receive(workspace_id: UUID, server_name: str, request: Request):
        await run_in_threadpool(security.rate_limit, request.state.service_principal.id, "virtual-mcp", 60)
        def loader(session, sec, req, wid):
            return _catalog(session, sec, req, wid, server_name)
        return await receive_catalog(request, security, str(workspace_id), loader,
                                     "agentic-company-virtual-read")
