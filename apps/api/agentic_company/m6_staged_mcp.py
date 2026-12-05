"""Human-authorized MCP proposal-only adapter for one native staging effect.

Approval, effect dispatch, idempotency, exact version fencing and unknown
outcome reconciliation stay with the native ExternalOperation owner.
"""
from __future__ import annotations

import json
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, Request, Response
from pydantic import ValidationError

from agentic_company.conversations import principal
from agentic_company.db import ProjectRow, WorkspaceRow
from agentic_company.external_operations import Propose, OperationError, actor_version, propose_operation
from agentic_company.m6_service_mcp import RpcError, _params, _bounded_info, _error, _result, receive_rpc
from agentic_company.mcp_registry import PROTOCOL
from agentic_company.release import API_VERSION
from agentic_company.security import allowed

ROUTE = "/api/workspaces/{workspace_id}/projects/{project_id}/mcp-staged"
TOOL = "native.propose_draft_label"


class DraftProposal(Propose):
    tool_key: Literal["draft.label.set"] = "draft.label.set"


def _authorized(request, factory, wid, pid):
    security = request.app.state.security
    # This route accepts human credentials only, never service grants or an
    # unauthenticated local deployment. Native browser CSRF remains mandatory.
    if not security.enabled:
        raise HTTPException(403, "Human OIDC authorization required")
    origins = request.headers.getlist("origin")
    if origins and origins != [security.settings.public_url]:
        raise HTTPException(403, "MCP Origin unavailable")
    who = security.resolve(request)
    if who is None or who.id != principal(request) or not allowed(security.role(wid, who), request.method, ROUTE):
        raise HTTPException(403, "Current proposal authority required")
    with factory() as session:
        workspace = session.get(WorkspaceRow, wid, populate_existing=True)
        project = session.get(ProjectRow, pid, populate_existing=True)
        if (not workspace or workspace.archived_at is not None or not project
                or project.workspace_id != wid or project.status != 'active'):
            raise HTTPException(404, 'Project unavailable')
        try:
            actor_version(session, wid, pid, who.id, "edit", secured=True)
        except OperationError:
            raise HTTPException(403, "Current Project execution authority required") from None


def _dispatch(factory, request, wid, pid, request_id, method, params):
    _authorized(request, factory, wid, pid)
    try:
        if method == "initialize":
            _params(params, fields=("protocolVersion", "capabilities", "clientInfo"),
                    required=("protocolVersion", "capabilities", "clientInfo"))
            info = params["clientInfo"]
            if (not _bounded_info(params["protocolVersion"]) or not isinstance(params["capabilities"], dict)
                    or not isinstance(info, dict) or not _bounded_info(info.get("name"))
                    or not _bounded_info(info.get("version"))):
                raise RpcError(-32602, "Invalid params")
            result = {"protocolVersion": PROTOCOL, "capabilities": {"tools": {"listChanged": False}},
                      "serverInfo": {"name": "agentic-company-staged-proposals", "version": API_VERSION}}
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
            result = {"tools": [{"name": TOOL, "description": "Create a version-bound staging draft label proposal. Independent native review is required; this call cannot approve or dispatch.",
                "inputSchema": DraftProposal.model_json_schema(),
                "annotations": {"readOnlyHint": False, "destructiveHint": False,
                                "idempotentHint": True, "openWorldHint": False}}]}
        elif method == "tools/call":
            _params(params, fields=("name", "arguments"), required=("name", "arguments"))
            if params["name"] != TOOL:
                raise RpcError(-32602, "Capability unavailable")
            try:
                payload = DraftProposal.model_validate(params["arguments"])
            except (ValidationError, ValueError, UnicodeError):
                raise RpcError(-32602, "Invalid proposal arguments") from None
            receipt = propose_operation(factory, wid, pid, payload, request)
            # Replay can refer to an already reviewed or reconciled operation.
            # Report its exact current state, not a new successful effect.
            output = {"operation_id": receipt["id"], "version": receipt["version"],
                      "proposal_sha256": receipt["proposal_sha256"], "state": receipt["state"],
                      "approved_or_dispatched_by_this_call": False}
            result = {"content": [{"type": "text", "text": json.dumps(output, separators=(",", ":"))}],
                      "isError": False}
        else:
            raise RpcError(-32601, "Method not found")
        return _result(request_id, result)
    except RpcError as exc:
        return _error(request_id, exc.code, exc.message, 400 if request_id is None else 200)


def register_staged_mcp_routes(app, factory):
    @app.get(ROUTE)
    def no_server_stream(workspace_id: str, project_id: UUID, request: Request):
        _authorized(request, factory, workspace_id, str(project_id))
        return Response(status_code=405, headers={"Allow": "POST", "Cache-Control": "no-store"})

    @app.post(ROUTE)
    async def receive(workspace_id: str, project_id: UUID, request: Request):
        def dispatch(request_id, method, params):
            return _dispatch(factory, request, workspace_id, str(project_id), request_id, method, params)
        return await receive_rpc(request, dispatch)
