"""RFC 9728 metadata for the exact existing service MCP resource paths.

Discovery describes the configured issuer and scope only. It deliberately
does not reveal whether an unauthenticated Workspace, grant or alias exists.
The identity provider owns OAuth client registration and token issuance.
"""
from uuid import UUID
import re

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse

from agentic_company.service_identity import SERVICE_MCP, SERVICE_VIRTUAL_MCP, SERVICE_SCOPE

PREFIX = "/.well-known/oauth-protected-resource"
METADATA_ROUTES = frozenset({PREFIX + SERVICE_MCP, PREFIX + SERVICE_VIRTUAL_MCP})
MCP_ROUTES = frozenset({SERVICE_MCP, SERVICE_VIRTUAL_MCP})
ALIAS = re.compile(r"[a-z][a-z0-9_-]{0,31}")


def _path(route, values):
    try:
        wid = str(UUID(str(values["workspace_id"])))
        if route == SERVICE_MCP:
            return route.format(workspace_id=wid, grant_id=str(UUID(str(values["grant_id"]))))
        if route == SERVICE_VIRTUAL_MCP:
            name = values["server_name"]
            if isinstance(name, str) and ALIAS.fullmatch(name):
                return route.format(workspace_id=wid, server_name=name)
    except (ValueError, KeyError, TypeError):
        pass
    raise HTTPException(404, "MCP resource unavailable")


def _configured(security):
    return bool(security.enabled and security.settings.service_audience)


def _public_url(security):
    # Use operator-owned configuration, never the incoming Host/forwarded
    # headers, for both the challenge and advertised resource.
    url = security.settings.public_url
    if not url.isascii() or any(ord(ch) <= 32 or ord(ch) >= 127 or ch in '"\\' for ch in url):
        raise HTTPException(503, "MCP discovery unavailable")
    return url


def add_discovery_challenge(security, request: Request, error: HTTPException):
    route = request.scope["route"].path
    if error.status_code != 401 or route not in MCP_ROUTES or not _configured(security):
        return
    try:
        resource = _path(route, request.path_params)
        url = _public_url(security) + PREFIX + resource
    except HTTPException:
        return
    headers = dict(error.headers or {})
    headers["WWW-Authenticate"] = (
        'Bearer resource_metadata="' + url + '", scope="' + SERVICE_SCOPE + '"'
        + (', error="invalid_token"' if request.headers.get("authorization") else "")
    )
    error.headers = headers


def _metadata(security, route, values):
    if not _configured(security):
        raise HTTPException(404, "MCP discovery unavailable")
    resource = _public_url(security) + _path(route, values)
    return JSONResponse({
        "resource": resource,
        "authorization_servers": [security.settings.issuer],
        "scopes_supported": [SERVICE_SCOPE],
        "bearer_methods_supported": ["header"],
    }, headers={"Cache-Control": "no-store"})


def register_mcp_discovery(app, security):
    @app.get(PREFIX + SERVICE_MCP)
    def grant_metadata(workspace_id: UUID, grant_id: UUID):
        return _metadata(security, SERVICE_MCP, {"workspace_id": workspace_id, "grant_id": grant_id})

    @app.get(PREFIX + SERVICE_VIRTUAL_MCP)
    def virtual_metadata(workspace_id: UUID, server_name: str):
        return _metadata(security, SERVICE_VIRTUAL_MCP, {"workspace_id": workspace_id, "server_name": server_name})
