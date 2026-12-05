"""Workspace-admin registry and bounded discovery of approved MCP tools."""
import hashlib
import json
import re
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from agentic_company.db import McpServerRow, WorkspaceRow
from agentic_company.provider_egress import ProviderEgressError, _request_https
from agentic_company.release import API_VERSION
from agentic_company.tool_registry import approved_https_urls

BASE = '/api/workspaces/{workspace_id}/mcp-servers'
PROTOCOL = '2025-11-25'
RESPONSE_LIMIT = 64 * 1024
TOOL_NAME = re.compile(r'^[A-Za-z0-9_.-]{1,128}$')


class NewServer(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=2, max_length=120)
    endpoint: str = Field(min_length=9, max_length=500)


class Revision(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    expected_version: int = Field(ge=1)


class ServerState(Revision):
    enabled: bool


def approved_endpoints():
    return approved_https_urls('AGENTIC_COMPANY_APPROVED_MCP_URLS')


def mcp_request(endpoint, method, params, request_id, *, initialized=False):
    if endpoint not in approved_endpoints():
        raise ValueError('MCP_ENDPOINT_UNAPPROVED')
    target = urlsplit(endpoint)
    payload = {'jsonrpc':'2.0', 'method':method, 'params':params}
    if request_id is not None:
        payload['id'] = request_id
    headers = {'Accept':'application/json, text/event-stream', 'Content-Type':'application/json',
               'Accept-Encoding':'identity'}
    if initialized:
        headers['MCP-Protocol-Version'] = PROTOCOL
    metadata = {}
    raw, _ = _request_https(target.hostname, target.path or '/', 'POST', json.dumps(payload).encode(),
        headers, 5, RESPONSE_LIMIT, None if request_id is None else frozenset({'application/json'}), metadata=metadata)
    if metadata.get('session_id') is not None:
        raise ValueError('MCP_STATEFUL_SESSION_UNSUPPORTED')
    if request_id is None:
        if raw or metadata.get('status') != 202:
            raise ValueError('MCP_NOTIFICATION_REJECTED')
        return None
    response = json.loads(raw)
    if (not isinstance(response, dict) or response.get('jsonrpc') != '2.0' or
            type(response.get('id')) is not int or response['id'] != request_id or
            not isinstance(response.get('result'), dict) or 'error' in response):
        raise ValueError('MCP_RESPONSE_INVALID')
    return response['result']


def discover_catalog(endpoint):
    from agentic_company.m6_mcp_session import stateful_endpoint, stateful_catalog
    if stateful_endpoint(endpoint):
        with stateful_catalog(endpoint) as (catalog, _client):
            return catalog
    initial = mcp_request(endpoint, 'initialize', {'protocolVersion':PROTOCOL, 'capabilities':{},
        'clientInfo':{'name':'Agentic Company','version':API_VERSION}}, 1)
    if (initial.get('protocolVersion') != PROTOCOL or not isinstance(initial.get('capabilities'), dict)
            or not isinstance(initial['capabilities'].get('tools'), dict)):
        raise ValueError('MCP_CAPABILITIES_UNSUPPORTED')
    mcp_request(endpoint, 'notifications/initialized', {}, None, initialized=True)
    return catalog_json(mcp_request(endpoint, 'tools/list', {}, 2, initialized=True))


def catalog_json(found):
    tools = found.get('tools')
    if found.get('nextCursor') or not isinstance(tools, list) or len(tools) > 32:
        raise ValueError('MCP_CATALOG_LIMIT')
    catalog = {}
    for tool in tools:
        if not isinstance(tool, dict):
            raise ValueError('MCP_CATALOG_INVALID')
        name, description, schema = tool.get('name'), tool.get('description', ''), tool.get('inputSchema')
        if (not isinstance(name, str) or not TOOL_NAME.fullmatch(name) or name in catalog
                or not isinstance(description, str) or len(description) > 1000 or
                not isinstance(schema, dict) or schema.get('type') != 'object'):
            raise ValueError('MCP_CATALOG_INVALID')
        catalog[name] = {'name':name, 'description':description, 'input_schema':schema}
    return json.dumps([catalog[name] for name in sorted(catalog)], sort_keys=True, separators=(',', ':'), allow_nan=False)


def server_view(server):
    return {'id': server.id, 'name': server.name, 'endpoint': server.endpoint, 'enabled': server.enabled,
        'approved': server.endpoint in approved_endpoints(), 'version': server.version,
        'catalog_sha256': server.catalog_sha256, 'tools': json.loads(server.catalog_json) if server.catalog_json else []}


def register_mcp_routes(app, factory):
    def current(session, workspace_id, server_id, expected_version, *, lock=False):
        query = select(McpServerRow).where(McpServerRow.workspace_id == workspace_id, McpServerRow.id == str(server_id))
        row = session.scalar(query.with_for_update() if lock else query)
        if not row:
            raise HTTPException(404, 'MCP server not found')
        if row.version != expected_version:
            raise HTTPException(409, 'MCP registration changed. Refresh before retrying.')
        return row

    @app.get(BASE)
    def list_servers(workspace_id: str, response: Response):
        response.headers['Cache-Control'] = 'no-store'
        with factory() as session:
            return [server_view(server) for server in session.scalars(select(McpServerRow).where(
                McpServerRow.workspace_id == workspace_id).order_by(McpServerRow.name, McpServerRow.id))]

    @app.post(BASE, status_code=201)
    def add_server(workspace_id: str, payload: NewServer):
        if payload.endpoint not in approved_endpoints():
            raise HTTPException(422, 'An operator must approve this exact HTTPS MCP endpoint')
        try:
            with factory.begin() as session:
                if not session.get(WorkspaceRow, workspace_id):
                    raise HTTPException(404, 'Workspace not found')
                server = McpServerRow(workspace_id=workspace_id, name=payload.name, endpoint=payload.endpoint)
                session.add(server)
                session.flush()
                return server_view(server)
        except IntegrityError:
            raise HTTPException(409, 'This MCP endpoint is already registered') from None

    @app.patch(BASE + '/{server_id}')
    def set_state(workspace_id: str, server_id: UUID, payload: ServerState):
        with factory.begin() as session:
            server = current(session, workspace_id, server_id, payload.expected_version, lock=True)
            if payload.enabled and server.endpoint not in approved_endpoints():
                raise HTTPException(409, 'The endpoint approval expired')
            if server.enabled != payload.enabled:
                server.enabled = payload.enabled
                server.version += 1
            return server_view(server)

    @app.post(BASE + '/{server_id}/discover')
    def refresh_catalog(workspace_id: str, server_id: UUID, payload: Revision, request: Request):
        with factory() as session:
            server = current(session, workspace_id, server_id, payload.expected_version)
            if not server.enabled or server.endpoint not in approved_endpoints():
                raise HTTPException(409, 'Enable an approved endpoint before discovery')
            endpoint = server.endpoint
        try:
            catalog = discover_catalog(endpoint)
        except (ProviderEgressError, ValueError, TypeError, RecursionError):
            raise HTTPException(502, 'The MCP server did not provide a supported approved JSON tool catalog') from None
        security = request.app.state.security
        if security.enabled and security.role(workspace_id, request.state.principal) != 'admin':
            raise HTTPException(403, 'MCP administration access changed')
        with factory.begin() as session:
            workspace = session.get(WorkspaceRow, workspace_id, with_for_update=True)
            server = current(session, workspace_id, server_id, payload.expected_version, lock=True)
            if (not workspace or workspace.archived_at is not None or not server.enabled
                    or endpoint != server.endpoint or endpoint not in approved_endpoints()):
                raise HTTPException(409, 'MCP endpoint changed during discovery')
            digest = hashlib.sha256(catalog.encode()).hexdigest()
            if server.catalog_sha256 != digest:
                server.catalog_json = catalog
                server.catalog_sha256 = digest
                server.version += 1
            return server_view(server)
