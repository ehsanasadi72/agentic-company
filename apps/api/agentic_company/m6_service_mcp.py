"""Stateless, grant-scoped inbound MCP (2025-11-25 JSON response subset).

One endpoint exposes only the exact existing service grant. All discovery and
reads revalidate the service principal, audience, grant and native scope.
There is no arbitrary executor, human-token passthrough or remote write.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
from uuid import UUID

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from agentic_company.db import WorkspaceRow
from agentic_company.managed_identity import _audit
from agentic_company.mcp_registry import PROTOCOL
from agentic_company.release import API_VERSION
from agentic_company.service_identity import (
    SERVICE_MCP, _task_scope, current_service_intent, revalidate_credential_intent,
)
from agentic_company.service_identity_models import ServiceGrantRow
from agentic_company.workspace_invitations import lock_membership_workspace

MAX_REQUEST_BYTES = 32768
EMPTY_SCHEMA = {"type": "object", "additionalProperties": False}


class RpcError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code
        self.message = message


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON member")
        result[key] = value
    return result


def _bad_constant(value):
    raise ValueError("Invalid JSON constant")


def _rpc_id(value):
    return ((type(value) is int and -(2**53 - 1) <= value <= 2**53 - 1)
            or (isinstance(value, str) and 1 <= len(value) <= 128
                and all(32 <= ord(ch) <= 126 for ch in value)))


def _error(request_id, code, message, status=200):
    return JSONResponse({"jsonrpc": "2.0", "id": request_id,
                         "error": {"code": code, "message": message}},
                        status_code=status, headers={"Cache-Control": "no-store"})


def _result(request_id, result):
    return JSONResponse({"jsonrpc": "2.0", "id": request_id, "result": result},
                        headers={"Cache-Control": "no-store"})


def _parse(raw):
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs,
                           parse_constant=_bad_constant)
    except (ValueError, UnicodeError, RecursionError):
        raise RpcError(-32700, "Parse error") from None
    if (not isinstance(value, dict) or set(value) - {"jsonrpc", "id", "method", "params"}
            or value.get("jsonrpc") != "2.0"
            or not isinstance(value.get("method"), str) or not 1 <= len(value["method"]) <= 128
            or ("id" in value and not _rpc_id(value["id"]))):
        raise RpcError(-32600, "Invalid Request")
    params = value.get("params", {})
    if not isinstance(params, dict):
        raise RpcError(-32602, "Invalid params")
    # Optional protocol metadata cannot supply authority or new arguments.
    if "_meta" in params and not isinstance(params["_meta"], dict):
        raise RpcError(-32602, "Invalid params")
    params = {key: item for key, item in params.items() if key != "_meta"}
    return value.get("id"), value["method"], params


def _params(params, *, fields=(), required=()):
    if set(params) - set(fields) or set(required) - set(params):
        raise RpcError(-32602, "Invalid params")


def _empty_args(params):
    if params.get("arguments", {}) != {}:
        raise RpcError(-32602, "Invalid params")


def _bounded_info(value):
    return (isinstance(value, str) and 1 <= len(value) <= 120
            and not any(ord(ch) < 32 or ord(ch) == 127
                        or 0xD800 <= ord(ch) <= 0xDFFF for ch in value))


def _grant(session, security, request, wid, gid):
    lock_membership_workspace(session, wid)
    grant = session.get(ServiceGrantRow, gid, populate_existing=True)
    if not grant or grant.workspace_id != wid:
        raise HTTPException(404, "Service grant unavailable")
    operation = grant.operation
    if operation not in {"workspace.metadata.read", "project.task.read"}:
        raise HTTPException(404, "Service grant unavailable")
    who = request.state.service_principal
    intent = current_service_intent(session, who, wid, gid, operation,
                                    project_id=grant.project_id, task_id=grant.task_id)
    revalidate_credential_intent(session, intent, security.settings)
    if operation == "workspace.metadata.read":
        uri = "agentic-company://workspaces/" + wid
        title = "Read exact workspace status"
    else:
        uri = ("agentic-company://workspaces/" + wid + "/projects/" +
               grant.project_id + "/tasks/" + grant.task_id)
        title = "Read exact granted task status"
    return grant, intent, uri, title


def _read(session, request, security, grant, intent):
    revalidate_credential_intent(session, intent, security.settings)
    wid = grant.workspace_id
    if grant.operation == "workspace.metadata.read":
        workspace = session.get(WorkspaceRow, wid, populate_existing=True)
        value = {"id": workspace.id, "version": workspace.version, "status": "active"}
    else:
        task = _task_scope(session, wid, grant.project_id, grant.task_id)
        value = {"id": task.id, "project_id": grant.project_id,
                 "state": task.state, "version": task.version}
    _audit(session, request, wid, "mcp_service_read", intent.service_principal_id,
           {"grant_id": intent.grant_id, "version": intent.grant_version,
            "operation": grant.operation})
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class ReadExposure:
    grant: object
    intent: object
    name: str
    uri: str
    prompt: str
    title: str


def _single_catalog(session, security, request, wid, gid):
    grant, intent, uri, title = _grant(session, security, request, wid, gid)
    return [ReadExposure(grant, intent, grant.operation, uri, "summarize_snapshot", title)]


def _exact(exposures, field, value):
    for item in exposures:
        if getattr(item, field) == value:
            return item
    raise RpcError(-32602, "Capability unavailable")


def dispatch_catalog(security, request, wid, loader, server_name, request_id, method, params):
    """One bounded catalog; every entry originates from a current native grant."""
    try:
        with security.factory.begin() as session:
            exposures = loader(session, security, request, wid)
            if not exposures or len(exposures) > 16:
                raise HTTPException(404, "Service catalog unavailable")
            for key in ("name", "uri", "prompt"):
                if len({getattr(item, key) for item in exposures}) != len(exposures):
                    raise HTTPException(409, "Service catalog conflict")
            if method == "initialize":
                _params(params, fields=("protocolVersion", "capabilities", "clientInfo"),
                        required=("protocolVersion", "capabilities", "clientInfo"))
                info = params["clientInfo"]
                if (not _bounded_info(params["protocolVersion"])
                        or not isinstance(params["capabilities"], dict) or not isinstance(info, dict)
                        or not _bounded_info(info.get("name")) or not _bounded_info(info.get("version"))):
                    raise RpcError(-32602, "Invalid params")
                result = {"protocolVersion": PROTOCOL,
                          "capabilities": {"tools": {"listChanged": False},
                                           "resources": {"subscribe": False, "listChanged": False},
                                           "prompts": {"listChanged": False}},
                          "serverInfo": {"name": server_name, "version": API_VERSION}}
            elif method == "notifications/initialized":
                _params(params)
                if request_id is not None:
                    raise RpcError(-32600, "Expected notification")
                return Response(status_code=202, headers={"Cache-Control": "no-store"})
            elif method == "ping":
                _params(params)
                result = {}
            elif method == "tools/list":
                _params(params)
                result = {"tools": [{"name": item.name, "description": item.title,
                           "inputSchema": EMPTY_SCHEMA, "annotations": {
                               "readOnlyHint": True, "destructiveHint": False,
                               "idempotentHint": True, "openWorldHint": False}}
                           for item in exposures]}
            elif method == "resources/list":
                _params(params)
                result = {"resources": [{"uri": item.uri, "name": item.name,
                                          "description": item.title, "mimeType": "application/json"}
                                         for item in exposures]}
            elif method == "resources/templates/list":
                _params(params)
                result = {"resourceTemplates": []}
            elif method == "prompts/list":
                _params(params)
                result = {"prompts": [{"name": item.prompt,
                                       "description": "Summarize only the granted native status."}
                                      for item in exposures]}
            elif method == "tools/call":
                _params(params, fields=("name", "arguments"), required=("name",))
                _empty_args(params)
                item = _exact(exposures, "name", params["name"])
                result = {"content": [{"type": "text",
                           "text": _read(session, request, security, item.grant, item.intent)}], "isError": False}
            elif method == "resources/read":
                _params(params, fields=("uri",), required=("uri",))
                item = _exact(exposures, "uri", params["uri"])
                result = {"contents": [{"uri": item.uri, "mimeType": "application/json",
                            "text": _read(session, request, security, item.grant, item.intent)}]}
            elif method == "prompts/get":
                _params(params, fields=("name", "arguments"), required=("name",))
                _empty_args(params)
                item = _exact(exposures, "prompt", params["name"])
                snapshot = _read(session, request, security, item.grant, item.intent)
                result = {"messages": [{"role": "user", "content": {"type": "text",
                    "text": "Summarize the following native status without inferring completion or new authority.\n" + snapshot}}]}
            else:
                raise RpcError(-32601, "Method not found")
            for item in exposures:
                revalidate_credential_intent(session, item.intent, security.settings)
        return _result(request_id, result)
    except RpcError as exc:
        return _error(request_id, exc.code, exc.message, 400 if request_id is None else 200)


async def receive_rpc(request, dispatcher):
    if request.headers.getlist("mcp-session-id"):
        raise HTTPException(400, "Stateful sessions are not supported on this endpoint")
    content_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if content_type != "application/json" or request.headers.get("content-encoding", "identity").lower() != "identity":
        raise HTTPException(415, "Send one uncompressed JSON-RPC message")
    accepted = {part.split(";", 1)[0].strip().lower()
                for value in request.headers.getlist("accept") for part in value.split(",")}
    if not {"application/json", "text/event-stream"}.issubset(accepted):
        raise HTTPException(406, "MCP requires JSON and SSE Accept types")
    raw = bytearray()
    async for chunk in request.stream():
        if len(chunk) > MAX_REQUEST_BYTES - len(raw):
            raise HTTPException(413, "MCP request exceeds limit")
        raw.extend(chunk)
    try:
        request_id, method, params = _parse(bytes(raw))
    except RpcError as exc:
        return _error(None, exc.code, exc.message, 400)
    versions = request.headers.getlist("mcp-protocol-version")
    if (len(versions) > 1 or versions and versions[0] != PROTOCOL
            or method != "initialize" and versions != [PROTOCOL]):
        raise HTTPException(400, "Unsupported or missing MCP protocol version")
    if request_id is None and method != "notifications/initialized":
        return _error(None, -32600, "Unsupported notification", 400)
    return await run_in_threadpool(dispatcher, request_id, method, params)


async def receive_catalog(request, security, wid, loader, server_name):
    def dispatch(request_id, method, params):
        return dispatch_catalog(security, request, wid, loader, server_name, request_id, method, params)
    return await receive_rpc(request, dispatch)


def register_service_mcp_routes(app: FastAPI, security):
    @app.get(SERVICE_MCP)
    def no_server_stream(workspace_id: UUID, grant_id: UUID, request: Request):
        with security.factory() as session:
            _grant(session, security, request, str(workspace_id), str(grant_id))
        return Response(status_code=405, headers={"Allow": "POST", "Cache-Control": "no-store"})

    @app.post(SERVICE_MCP)
    async def receive(workspace_id: UUID, grant_id: UUID, request: Request):
        def loader(session, sec, req, wid):
            return _single_catalog(session, sec, req, wid, str(grant_id))
        return await receive_catalog(request, security, str(workspace_id), loader,
                                     "agentic-company-scoped-read")
