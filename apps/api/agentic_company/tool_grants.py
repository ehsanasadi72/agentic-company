"""Human-controlled grants for the built-in read tool; no model can issue grants."""
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Literal
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.conversations import principal
from agentic_company.db import AgentProfileRow, ProjectRow, RepositoryCheckoutRow, WorkspaceRow
from agentic_company.knowledge_search import shared_source_ids
from agentic_company.tool_models import ToolGrantRow
from agentic_company.tool_registry import (APPROVED_HTTP_READ, KNOWLEDGE_READ_KEYS, REPOSITORY_INSPECT, TOOLS, WOO_CATALOG_READ,
                                    WORKSPACE_READ_SCOPE, CheckoutSnapshot, KnowledgeReadScope,
                                    approved_http_urls, granted_checkout_snapshot, public_tools)
from agentic_company.woo_catalog import CatalogTarget, agent_catalog_origin
from agentic_company.mcp_read_invocation import McpReadTarget, current_mcp_target
from agentic_company.workbench_contract import WorkbenchTarget, checked_source, checked_runner
from agentic_company.interop_provenance import reviewed_import, add_grant_provenance, grant_provenance
from agentic_company.config_repository import write_actor


class GrantCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    tool_key: Literal["knowledge.search", "knowledge.artifact_excerpt", "http.read", "repository.inspect",
                      "woocommerce.catalog_read", "mcp.read", "workbench.fixed"]
    max_calls: int = Field(ge=1, le=20)
    expires_in_minutes: int = Field(ge=1, le=1440)
    confirm_workspace_data_to_agent: Literal[True]
    approved_url: str | None = Field(default=None, min_length=9, max_length=500)
    openapi_operation_id: UUID | None = None
    openapi_preview_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    approved_checkout_id: UUID | None = None
    expected_checkout_sha: str | None = Field(default=None, pattern=r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")
    knowledge_scope: KnowledgeReadScope | None = None
    catalog_target: CatalogTarget | None = None
    mcp_target: McpReadTarget | None = None
    workbench_target: WorkbenchTarget | None = None

    @model_validator(mode="after")
    def validate_tool_scope(self):
        if (self.tool_key == "workbench.fixed") != (self.workbench_target is not None):
            raise ValueError("An exact offline Workbench source and approved image are required")
        if (self.tool_key == "mcp.read") != (self.mcp_target is not None):
            raise ValueError("An exact operator-approved MCP tool and catalog pin are required")
        if (self.tool_key == WOO_CATALOG_READ.key) != (self.catalog_target is not None):
            raise ValueError("Approve a versioned Project, Site and Staging environment for catalog reads")
        if self.knowledge_scope is not None and self.tool_key not in KNOWLEDGE_READ_KEYS:
            raise ValueError("Source restrictions apply only to knowledge reads")
        if (self.tool_key == APPROVED_HTTP_READ.key) != (self.approved_url is not None):
            raise ValueError("An exact approved URL is required for the HTTPS read tool")
        if ((self.openapi_operation_id is None) != (self.openapi_preview_sha256 is None)
                or self.openapi_operation_id is not None and self.tool_key != APPROVED_HTTP_READ.key):
            raise ValueError("An exact imported GET operation pin is required")
        checkout_pinned = self.approved_checkout_id is not None and self.expected_checkout_sha is not None
        if ((self.tool_key == REPOSITORY_INSPECT.key and not checkout_pinned) or
                (self.tool_key != REPOSITORY_INSPECT.key and
                 (self.approved_checkout_id is not None or self.expected_checkout_sha is not None))):
            raise ValueError("A checkout and its reviewed commit are required for repository inspection")
        return self


class GrantRevoke(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_version: int = Field(ge=1)


def grant_view(row: ToolGrantRow, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    expiry = row.expires_at.replace(tzinfo=timezone.utc) if row.expires_at.tzinfo is None else row.expires_at
    scope = json.loads(row.scope_json)
    if row.tool_key == REPOSITORY_INSPECT.key:
        scope = {key: scope[key] for key in ("checkout_id", "revision_sha") if key in scope}
    return {"id": row.id, "agent_id": row.agent_id, "tool_key": row.tool_key,
            "tool_version": row.tool_version, "scope": scope,
            "max_calls": row.max_calls, "used_calls": row.used_calls,
            "status": "expired" if row.state == "active" and expiry <= now else row.state,
            "version": row.version, "expires_at": row.expires_at,
            "created_at": row.created_at}


def register_tool_grant_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{workspace_id}/organization/agents/{agent_id}/tool-grants"

    def agent(session, workspace_id: str, agent_id: str) -> AgentProfileRow:
        row = session.get(AgentProfileRow, agent_id)
        if not row or row.workspace_id != workspace_id:
            raise HTTPException(404, "Agent not found")
        return row

    @app.get("/api/workspaces/{workspace_id}/tool-catalog")
    def catalog(workspace_id: str):
        with factory() as session:
            if not session.get(WorkspaceRow, workspace_id):
                raise HTTPException(404, "Workspace not found")
            return {"items": public_tools()}

    @app.get(base)
    def list_grants(workspace_id: str, agent_id: str):
        with factory() as session:
            agent(session, workspace_id, agent_id)
            rows = session.scalars(select(ToolGrantRow).where(
                ToolGrantRow.workspace_id == workspace_id,
                ToolGrantRow.agent_id == agent_id).order_by(ToolGrantRow.created_at, ToolGrantRow.id)).all()
            items = []
            for row in rows:
                provenance = grant_provenance(session, row)
                items.append({**grant_view(row), **({"openapi_provenance": provenance} if provenance else {})})
            return {"items": items}

    @app.post(base, status_code=201)
    def create_grant(workspace_id: str, agent_id: str, request: Request, payload: GrantCreate):
        actor = principal(request)
        key = str(payload.request_id)
        spec = TOOLS[payload.tool_key]
        values = [agent_id, payload.tool_key, payload.max_calls,
                  payload.expires_in_minutes, payload.confirm_workspace_data_to_agent]
        scope = WORKSPACE_READ_SCOPE
        if payload.approved_url:
            if payload.approved_url not in approved_http_urls():
                raise HTTPException(422, "This exact HTTPS URL is not approved")
            values.append(payload.approved_url)
            scope = json.dumps({"url": payload.approved_url}, separators=(",", ":"))
        if payload.openapi_operation_id is not None:
            values.extend((str(payload.openapi_operation_id), payload.openapi_preview_sha256))
        if payload.approved_checkout_id is not None:
            values.extend((str(payload.approved_checkout_id), payload.expected_checkout_sha))
        if payload.knowledge_scope is not None:
            scope = payload.knowledge_scope.model_dump_json(exclude_none=True)
            values.append(scope)
        if payload.catalog_target is not None:
            scope = payload.catalog_target.model_dump_json()
            values.append(scope)
        if payload.mcp_target is not None:
            scope = payload.mcp_target.model_dump_json()
            values.append(scope)
        if payload.workbench_target is not None:
            scope = payload.workbench_target.model_dump_json()
            values.append(scope)
        request_sha = hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()
        with factory() as session:
            if payload.openapi_operation_id is not None:
                write_actor(session, request, workspace_id, "admin")
            imported = reviewed_import(session, workspace_id, str(payload.openapi_operation_id),
                        payload.openapi_preview_sha256, payload.approved_url) if payload.openapi_operation_id else None
            profile = agent(session, workspace_id, agent_id)
            if not profile.enabled:
                raise HTTPException(409, "Agent is disabled")
            existing = session.scalar(select(ToolGrantRow).where(
                ToolGrantRow.workspace_id == workspace_id, ToolGrantRow.request_key == key))
            if existing:
                if existing.request_sha256 != request_sha or existing.granted_by_principal_id != actor:
                    raise HTTPException(409, "Grant request conflicts")
                provenance = grant_provenance(session, existing)
                if imported is not None and (not provenance or provenance["operation_id"] != imported.id
                        or provenance["preview_sha256"] != imported.preview_sha256):
                    raise HTTPException(409, "Grant import identity changed")
                return {**grant_view(existing), **({"openapi_provenance": provenance} if provenance else {})}
            if payload.knowledge_scope:
                knowledge = payload.knowledge_scope
                if knowledge.project_id:
                    project = session.get(ProjectRow, str(knowledge.project_id))
                    if not project or project.workspace_id != workspace_id or project.status != "active":
                        raise HTTPException(404, "Project not found")
                sources = {str(source) for source in knowledge.source_ids}
                if shared_source_ids(session, workspace_id, sources) != sources:
                    raise HTTPException(404, "One or more knowledge sources are unavailable")
            if payload.workbench_target:
                checked_runner(payload.workbench_target)
                checked_source(session, workspace_id, actor, payload.workbench_target)
            if payload.mcp_target and not current_mcp_target(session, workspace_id, payload.mcp_target):
                raise HTTPException(409, "MCP catalog or read approval changed")
            if payload.catalog_target and not agent_catalog_origin(session, workspace_id, payload.catalog_target):
                raise HTTPException(409, "Choose a current Staging environment linked to this Project")
            if payload.approved_checkout_id is not None:
                checkout = session.scalar(select(RepositoryCheckoutRow).where(
                    RepositoryCheckoutRow.workspace_id == workspace_id,
                    RepositoryCheckoutRow.id == str(payload.approved_checkout_id)).with_for_update(read=True))
                if checkout is None:
                    raise HTTPException(404, "Checkout not found")
                if checkout.state != "ready" or checkout.revision_sha != payload.expected_checkout_sha:
                    raise HTTPException(409, "Checkout changed; review the current commit")
                try:
                    stack = json.loads(checkout.stack_json or "{}")
                    if stack.get("method") != "static_file_inspection":
                        raise ValueError("Checkout evidence is unavailable")
                    evidence = {name: paths[:4] for name, paths in stack["evidence"].items()}
                    scope = CheckoutSnapshot(checkout_id=checkout.id, repository_source_id=checkout.source_id,
                        revision_sha=checkout.revision_sha, technologies=stack["technologies"],
                        marker_paths=evidence, scanned_entries=stack["scanned_entries"],
                        truncated=stack["truncated"]).model_dump_json()
                    if not granted_checkout_snapshot(scope):
                        raise ValueError("Checkout evidence is too large")
                except (AttributeError, KeyError, ValueError, TypeError, ValidationError):
                    raise HTTPException(409, "Checkout inspection evidence is unavailable") from None
            now = datetime.now(timezone.utc)
            row = ToolGrantRow(id=str(uuid4()), workspace_id=workspace_id, agent_id=agent_id,
                request_key=key, request_sha256=request_sha, tool_key=spec.key,
                tool_version=spec.version,
                scope_json=scope, max_calls=payload.max_calls,
                used_calls=0, state="active", version=1,
                granted_by_principal_id=actor,
                expires_at=now + timedelta(minutes=payload.expires_in_minutes), created_at=now)
            session.add(row)
            try:
                if imported is not None:
                    session.flush()
                    add_grant_provenance(session, row, imported)
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent grant request; refresh") from None
            provenance = grant_provenance(session, row)
            return {**grant_view(row, now), **({"openapi_provenance": provenance} if provenance else {})}

    @app.post(base + "/{grant_id}/revoke")
    def revoke_grant(workspace_id: str, agent_id: str, grant_id: str, payload: GrantRevoke):
        with factory.begin() as session:
            agent(session, workspace_id, agent_id)
            row = session.scalar(select(ToolGrantRow).where(
                ToolGrantRow.id == grant_id, ToolGrantRow.workspace_id == workspace_id,
                ToolGrantRow.agent_id == agent_id).with_for_update())
            if not row:
                raise HTTPException(404, "Grant not found")
            if row.state == "revoked" and row.version == payload.expected_version + 1:
                return grant_view(row)
            if row.state != "active" or row.version != payload.expected_version:
                raise HTTPException(409, "Grant changed; refresh")
            row.state = "revoked"
            row.version += 1
            session.flush()
            return grant_view(row)
