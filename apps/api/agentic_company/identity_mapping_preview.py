"""Non-authoritative preview of explicit IdP mapping proposals.

Preview never accepts a token or changes membership. Reviewed activation and
verified-login reconciliation are separate operations in managed_identity.py.
"""
import hashlib
import json
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal["viewer", "editor", "reviewer", "admin"]
Effect = Literal["grant", "deny"]


class MappingRule(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=False)
    kind: Literal["group", "client_role"]
    value: str = Field(min_length=1, max_length=255)
    client_id: str | None = Field(default=None, min_length=1, max_length=120)
    effect: Effect = "grant"
    role: Role | None = None

    @model_validator(mode="after")
    def check_rule(self):
        if self.value != self.value.strip() or "\x00" in self.value or "*" in self.value:
            raise ValueError("Use exact case-sensitive values without wildcards")
        if self.kind == "group":
            if self.client_id is not None or not self.value.startswith("/") or self.value == "/" or "//" in self.value:
                raise ValueError("Group rules require an exact full path and no client")
        elif not self.client_id or self.client_id != self.client_id.strip() or "*" in self.client_id:
            raise ValueError("Client-role rules require an exact client ID")
        if (self.effect == "grant") != (self.role is not None):
            raise ValueError("Only grant rules specify a role")
        return self


class MappingPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    issuer: str = Field(min_length=1, max_length=512)
    version: int = Field(ge=1, strict=True)
    rules: list[MappingRule] = Field(min_length=1, max_length=100)
    groups: list[str] = Field(default_factory=list, max_length=200)
    client_roles: dict[str, list[str]] = Field(default_factory=dict, max_length=30)

    @model_validator(mode="after")
    def bounded_claims(self):
        if any(not value or len(value) > 255 or "\x00" in value for value in self.groups):
            raise ValueError("Invalid sample group")
        if any(not client or len(client) > 120 or len(roles) > 100 or
                any(not role or len(role) > 255 or "\x00" in role for role in roles)
                for client, roles in self.client_roles.items()):
            raise ValueError("Invalid sample client roles")
        return self


def evaluate_mapping_preview(workspace_id: str, configured_issuer: str, proposal: MappingPreview) -> dict:
    if proposal.issuer != configured_issuer:
        raise HTTPException(422, "Issuer must exactly match the configured provider")
    canonical = json.dumps({"workspace_id": workspace_id, "issuer": configured_issuer,
        "version": proposal.version, "rules": [rule.model_dump(mode="json") for rule in proposal.rules]},
        sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    matched = [index for index, rule in enumerate(proposal.rules) if (
        rule.value in proposal.groups if rule.kind == "group" else
        rule.value in proposal.client_roles.get(rule.client_id, []))]
    roles = {proposal.rules[index].role for index in matched if proposal.rules[index].effect == "grant"}
    denied = any(proposal.rules[index].effect == "deny" for index in matched)
    role = next(iter(roles)) if len(roles) == 1 and not denied else None
    outcome = "denied" if denied else "conflict" if len(roles) > 1 else "matched" if role else "unmapped"
    return {"version": proposal.version, "proposal_sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
            "outcome": outcome, "proposed_role": role, "matched_rule_indexes": matched,
            "authoritative": False, "applied": False}


def register_identity_mapping_preview(app: FastAPI) -> None:
    @app.get("/api/workspaces/{workspace_id}/identity/mapping-preview")
    def mapping_configuration(workspace_id: str, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        security = request.app.state.security
        if not security.enabled:
            raise HTTPException(409, "OIDC is not configured")
        return {"issuer": security.settings.issuer, "mode": "preview_only", "managed_membership_enabled": False}

    @app.post("/api/workspaces/{workspace_id}/identity/mapping-preview")
    def mapping_preview(workspace_id: str, payload: MappingPreview, request: Request, response: Response):
        response.headers["Cache-Control"] = "no-store"
        security = request.app.state.security
        if not security.enabled:
            raise HTTPException(409, "OIDC is not configured")
        return evaluate_mapping_preview(workspace_id, security.settings.issuer, payload)
