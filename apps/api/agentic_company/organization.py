"""Data-driven agent organization, collaboration and mission accountability.

Local single-owner control-plane API. Registry profiles are NOT running agents.
Handoffs change accountability only when the recipient explicitly accepts.
Consultations never transfer mission ownership or launch an LLM implicitly.
"""
from __future__ import annotations

import hashlib
import json
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.advisory_attempt import PRE_SEND_TRACE, advisory_dispatch_phase, advisory_retry_is_proven_unsent
from agentic_company.advisory_model_bridge import close_before_send
from agentic_company.db import (
    AgentProfileRow, CollaborationRequestRow, CollaborationRunRow, MissionOwnerRow, MissionRow,
    OrganizationMembershipRow, OrganizationRelationRow, OrganizationTeamRow,
    OrganizationTemplateRow, WorkspaceRow,
)
from agentic_company.organization_templates import (
    BUILTINS, CollaborationKind, OrganizationTemplate, PortableOrganizationTemplate,
    RelationKind, TeamTemplateApplication, reporting_conflict, template_changes,
)
from agentic_company.project_advisory import pin_advisory_project
from agentic_company.project_scope_models import AdvisoryProjectScopeRow
from agentic_company.security import request_principal as principal
from agentic_company.resource_history import record_profile_revision
from agentic_company.team_template_upgrade import review_team_template_upgrade


class AgentCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    role: str = Field(min_length=2, max_length=120)
    capabilities: list[str] = Field(default_factory=list, max_length=15)
    skills: list[str] = Field(default_factory=list, max_length=15)
    model_profile: str | None = Field(default=None, max_length=120)
    enabled: bool = True


class AgentUpdate(BaseModel):
    expected_version: int = Field(ge=1)
    role: str = Field(min_length=2, max_length=120)
    capabilities: list[str] = Field(default_factory=list, max_length=15)
    skills: list[str] = Field(default_factory=list, max_length=15)
    model_profile: str | None = Field(default=None, max_length=120)
    enabled: bool = True


class TeamCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class RelationCreate(BaseModel):
    source_id: str
    target_id: str
    kind: RelationKind


class TemplateCreate(BaseModel):
    definition: OrganizationTemplate

    @model_validator(mode="before")
    @classmethod
    def require_plain_definition(cls, data):
        if isinstance(data, dict) and "portable" in data:
            raise ValueError("Portable templates require preview and confirmation")
        return data


class TemplateImport(BaseModel):
    model_config = ConfigDict(extra="forbid")
    portable: PortableOrganizationTemplate
    expected_plan_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class TemplateRevision(BaseModel):
    expected_version: int = Field(ge=1)
    definition: OrganizationTemplate


class TemplateApply(BaseModel):
    team_name: str | None = Field(default=None, min_length=2, max_length=90)
    upgrade_team_id: str | None = Field(default=None, min_length=1, max_length=36)
    dry_run: bool = False
    expected_plan_sha256: str | None = Field(default=None, pattern=r"^[0-9a-f]{64}$")


class MissionOwnerCreate(BaseModel):
    agent_id: str


class CollaborationCreate(BaseModel):
    request_key: str = Field(min_length=6, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    mission_id: str | None = None
    parent_id: str | None = None
    from_agent_id: str
    to_agent_id: str
    kind: CollaborationKind
    purpose: str = Field(min_length=10, max_length=800)
    expected_result: str = Field(min_length=10, max_length=800)


class AutoConsultCreate(BaseModel):
    """Choose a specialist by declared capabilities; never change ownership."""

    request_key: str = Field(min_length=6, max_length=120, pattern=r"^[a-zA-Z0-9_-]+$")
    from_agent_id: str
    mission_id: str | None = None
    parent_id: str | None = None
    required_capabilities: list[str] = Field(min_length=1, max_length=5)
    purpose: str = Field(min_length=10, max_length=800)
    expected_result: str = Field(min_length=10, max_length=800)


class CollaborationRespond(BaseModel):
    actor_agent_id: str
    accepted: bool
    result: str = Field(min_length=8, max_length=2000)


def agent_out(row: AgentProfileRow):
    return {
        "id": row.id, "workspace_id": row.workspace_id, "name": row.name,
        "role": row.role, "capabilities": json.loads(row.capabilities_json),
        "skills": json.loads(row.skill_ids_json), "model_profile": row.model_profile,
        "enabled": row.enabled, "version": row.version,
    }


def collaboration_out(row: CollaborationRequestRow):
    return {
        "id": row.id, "workspace_id": row.workspace_id, "mission_id": row.mission_id,
        "parent_id": row.parent_id, "from_agent_id": row.from_agent_id,
        "to_agent_id": row.to_agent_id, "kind": row.kind,
        "request_key": row.request_key, "purpose": row.purpose,
        "expected_result": row.expected_result, "hops": row.hops,
        "state": row.state, "response": row.response,
    }


def ensure_workspace(session: Session, wid: str):
    if session.get(WorkspaceRow, wid) is None:
        raise HTTPException(404, "Workspace not found")


def get_agent(session: Session, wid: str, aid: str, *, enabled=False, lock=False):
    agent = session.scalar(select(AgentProfileRow).where(
        AgentProfileRow.id == aid, AgentProfileRow.workspace_id == wid,
    ).with_for_update()) if lock else session.get(AgentProfileRow, aid)
    if agent is None or agent.workspace_id != wid:
        raise HTTPException(404, "Agent not found in workspace")
    if enabled and not agent.enabled:
        raise HTTPException(409, "Agent profile is disabled")
    return agent


def _would_cycle(session: Session, wid: str, source_id: str, target_id: str) -> bool:
    """A reporting tree must be acyclic, other collaboration edges may be graphs."""
    seen = set()
    cursor = target_id
    while cursor:
        if cursor == source_id:
            return True
        if cursor in seen:
            return True
        seen.add(cursor)
        cursor = session.scalar(
            select(OrganizationRelationRow.target_id).where(
                OrganizationRelationRow.workspace_id == wid,
                OrganizationRelationRow.source_id == cursor,
                OrganizationRelationRow.kind == "reports_to",
            ).limit(1)
        )
    return False


def add_relation(session: Session, wid: str, source_id: str, target_id: str, kind: str):
    get_agent(session, wid, source_id)
    get_agent(session, wid, target_id)
    if source_id == target_id:
        raise HTTPException(422, "Self-links are not allowed")
    existing = session.scalar(select(OrganizationRelationRow).where(
        OrganizationRelationRow.workspace_id == wid,
        OrganizationRelationRow.source_id == source_id,
        OrganizationRelationRow.target_id == target_id,
        OrganizationRelationRow.kind == kind,
    ))
    if existing:
        return existing
    if kind == "reports_to":
        manager = session.scalar(select(OrganizationRelationRow).where(
            OrganizationRelationRow.workspace_id == wid,
            OrganizationRelationRow.source_id == source_id,
            OrganizationRelationRow.kind == "reports_to",
        ))
        if manager:
            raise HTTPException(409, "An Agent can have only one reporting manager")
        if _would_cycle(session, wid, source_id, target_id):
            raise HTTPException(409, "Reporting hierarchy cycle")
    row = OrganizationRelationRow(workspace_id=wid, source_id=source_id, target_id=target_id, kind=kind)
    session.add(row)
    session.flush()
    return row


def scoped_team(session: Session, wid: str, team_id: str, *, lock=False):
    query = select(OrganizationTeamRow).where(
        OrganizationTeamRow.id == team_id, OrganizationTeamRow.workspace_id == wid,
    )
    return session.scalar(query.with_for_update() if lock else query)


def template_origin(team: OrganizationTeamRow) -> TeamTemplateApplication | None:
    if team.template_application_json:
        try:
            return TeamTemplateApplication.model_validate_json(team.template_application_json)
        except ValidationError:
            raise HTTPException(409, "Stored Team template provenance is invalid") from None
    return None


def apply_team_upgrade(session: Session, wid: str, template_id: str, version: int,
                       template: OrganizationTemplate, payload: TemplateApply, team_id: str, *, actor: str | None = None):
    if payload.team_name is not None:
        raise HTTPException(422, "Review the incoming template to change the Team name")
    team = scoped_team(session, wid, team_id, lock=not payload.dry_run)
    if team is None:
        raise HTTPException(404, "Team not found")
    origin = template_origin(team)
    if (origin is None or origin.template_id in BUILTINS or template_id in BUILTINS
            or origin.definition.name != template.name or version < origin.version):
        raise HTTPException(409, "Choose a newer version from the Team's recorded custom template")
    if origin.template_id == template_id:
        if payload.dry_run:
            raise HTTPException(409, "This Team already uses the selected template version")
        return JSONResponse({"team_id": team.id, "team_name": team.name, "agent_ids": origin.role_agents,
                             "template_id": template_id, "version": version}, status_code=200)
    if version == origin.version:
        raise HTTPException(409, "Choose a newer version of the same template")

    if not payload.dry_run:
        if payload.expected_plan_sha256 is None:
            raise HTTPException(409, "Review the Team upgrade before applying it")
        # Also reserves the SQLite writer before reading profile and membership state.
        locked = session.execute(update(OrganizationTeamRow).where(
            OrganizationTeamRow.id == team.id, OrganizationTeamRow.workspace_id == wid,
            OrganizationTeamRow.template_application_json == team.template_application_json,
            OrganizationTeamRow.name == team.name,
        ).values(template_application_json=team.template_application_json))
        if locked.rowcount != 1:
            raise HTTPException(409, "The Team changed; preview the upgrade again")

    plan = review_team_template_upgrade(session, team, origin, template, lock_profiles=not payload.dry_run)
    response = plan.response(team, template_id, version, origin, template)
    if payload.dry_run:
        return JSONResponse(response, status_code=200)
    if response["plan_sha256"] != payload.expected_plan_sha256 or plan.conflicts:
        raise HTTPException(409, "The upgrade has conflicts or changed; preview it again")

    role_agents = {role.key: origin.role_agents[role.key] for role in template.roles if role.key in origin.role_agents}
    try:
        for agent_id, changes in plan.role_updates.items():
            previous = get_agent(session, wid, agent_id, lock=True)
            record_profile_revision(session, previous, actor=None, reason="baseline")
            changed = session.execute(update(AgentProfileRow).where(
                AgentProfileRow.workspace_id == wid, AgentProfileRow.id == agent_id,
                AgentProfileRow.version == plan.versions[agent_id],
            ).values(**changes, version=AgentProfileRow.version + 1))
            if changed.rowcount != 1:
                raise HTTPException(409, "An Agent changed; preview the upgrade again")
            session.refresh(previous)
            record_profile_revision(session, previous, actor=actor, reason="template_upgrade")
        for key, details in plan.new_roles.items():
            profile = AgentProfileRow(workspace_id=wid, **details)
            session.add(profile)
            session.flush()
            record_profile_revision(session, profile, actor=actor, reason="template_created")
            role_agents[key] = profile.id
            session.add(OrganizationMembershipRow(workspace_id=wid, team_id=team.id, agent_id=profile.id))
        for source, target, kind in plan.added_edges:
            add_relation(session, wid, role_agents[source], role_agents[target], kind)
        team.name = plan.team_name
        team.template_application_json = TeamTemplateApplication(
            template_id=template_id, version=version, definition=template, role_agents=role_agents,
        ).model_dump_json()
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "The Team configuration changed; preview the upgrade again") from None
    return JSONResponse({"team_id": team.id, "team_name": team.name, "agent_ids": role_agents,
                         "template_id": template_id, "version": version}, status_code=200)


def register_organization_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{wid}/organization"

    @app.get(base + "/agents")
    def list_agents(wid: str):
        with factory() as session:
            ensure_workspace(session, wid)
            return [agent_out(row) for row in session.scalars(
                select(AgentProfileRow).where(AgentProfileRow.workspace_id == wid)
                .order_by(AgentProfileRow.name)
            ).all()]

    @app.post(base + "/agents", status_code=201)
    def create_agent(wid: str, payload: AgentCreate, request: Request):
        with factory() as session:
            ensure_workspace(session, wid)
            row = AgentProfileRow(
                workspace_id=wid, name=payload.name.strip(), role=payload.role.strip(),
                capabilities_json=json.dumps(payload.capabilities),
                skill_ids_json=json.dumps(payload.skills),
                model_profile=payload.model_profile,
                enabled=payload.enabled,
            )
            session.add(row)
            try:
                session.flush()
                record_profile_revision(session, row, actor=principal(request), reason="created")
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Agent name already exists") from None
            return agent_out(row)

    @app.put(base + "/agents/{agent_id}")
    def update_agent(wid: str, agent_id: str, payload: AgentUpdate, request: Request):
        with factory() as session:
            ensure_workspace(session, wid)
            if session.get_bind().dialect.name == "sqlite":
                reserved = session.execute(update(AgentProfileRow).where(
                    AgentProfileRow.id == agent_id, AgentProfileRow.workspace_id == wid,
                    AgentProfileRow.version == payload.expected_version,
                ).values(version=AgentProfileRow.version))
                if reserved.rowcount != 1:
                    get_agent(session, wid, agent_id)
                    raise HTTPException(409, "Agent profile version changed; reload and retry")
            previous = get_agent(session, wid, agent_id, lock=True)
            if previous.version != payload.expected_version:
                raise HTTPException(409, "Agent profile version changed; reload and retry")
            record_profile_revision(session, previous, actor=None, reason="baseline")
            modified = session.execute(
                update(AgentProfileRow)
                .where(AgentProfileRow.id == agent_id, AgentProfileRow.workspace_id == wid,
                       AgentProfileRow.version == payload.expected_version)
                .values(role=payload.role.strip(), model_profile=payload.model_profile,
                        capabilities_json=json.dumps(payload.capabilities),
                        skill_ids_json=json.dumps(payload.skills),
                        enabled=payload.enabled, version=AgentProfileRow.version + 1)
            )
            if modified.rowcount != 1:
                session.rollback()
                raise HTTPException(409, "Agent profile version changed; reload and retry")
            session.refresh(previous)
            record_profile_revision(session, previous, actor=principal(request), reason="edited")
            session.commit()
            return agent_out(previous)

    @app.get(base + "/teams")
    def teams(wid: str):
        with factory() as session:
            ensure_workspace(session, wid)
            rows = session.scalars(select(OrganizationTeamRow).where(
                OrganizationTeamRow.workspace_id == wid).order_by(OrganizationTeamRow.name)).all()
            result = []
            for row in rows:
                origin = template_origin(row)
                item = {"id": row.id, "name": row.name, "workspace_id": row.workspace_id,
                        "member_ids": session.scalars(select(OrganizationMembershipRow.agent_id).where(
                            OrganizationMembershipRow.team_id == row.id)).all()}
                if origin and origin.template_id not in BUILTINS:
                    item["template"] = {"name": origin.definition.name, "version": origin.version}
                result.append(item)
            return result

    @app.post(base + "/teams", status_code=201)
    def create_team(wid: str, payload: TeamCreate):
        with factory() as session:
            ensure_workspace(session, wid)
            row = OrganizationTeamRow(workspace_id=wid, name=payload.name.strip())
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Team name already exists") from None
            return {"id": row.id, "name": row.name, "workspace_id": wid, "member_ids": []}

    @app.post(base + "/teams/{team_id}/members", status_code=201)
    def add_team_member(wid: str, team_id: str, payload: MissionOwnerCreate):
        with factory() as session:
            ensure_workspace(session, wid)
            team = scoped_team(session, wid, team_id, lock=True)
            if not team:
                raise HTTPException(404, "Team not found")
            get_agent(session, wid, payload.agent_id, enabled=True, lock=True)
            existing = session.scalar(select(OrganizationMembershipRow).where(
                OrganizationMembershipRow.team_id == team_id,
                OrganizationMembershipRow.agent_id == payload.agent_id,
            ))
            if existing:
                return {"team_id": team_id, "agent_id": payload.agent_id, "already_member": True}
            session.add(OrganizationMembershipRow(workspace_id=wid, team_id=team_id, agent_id=payload.agent_id))
            session.commit()
            return {"team_id": team_id, "agent_id": payload.agent_id, "already_member": False}

    @app.get(base + "/relations")
    def relations(wid: str):
        with factory() as session:
            ensure_workspace(session, wid)
            rows = session.scalars(select(OrganizationRelationRow).where(
                OrganizationRelationRow.workspace_id == wid)).all()
            return [{"id": row.id, "source_id": row.source_id, "target_id": row.target_id,
                     "kind": row.kind} for row in rows]

    @app.post(base + "/relations", status_code=201)
    def create_relation(wid: str, payload: RelationCreate):
        with factory() as session:
            ensure_workspace(session, wid)
            row = add_relation(session, wid, payload.source_id, payload.target_id, payload.kind)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Conflicting relation") from None
            return {"id": row.id, "source_id": row.source_id,
                    "target_id": row.target_id, "kind": row.kind}

    @app.get(base + "/templates")
    def list_templates(wid: str):
        with factory() as session:
            ensure_workspace(session, wid)
            custom = session.scalars(select(OrganizationTemplateRow).where(
                OrganizationTemplateRow.workspace_id == wid)).all()
            return [
                {"id": key, "builtin": True, "version": 1, "definition": definition.model_dump()}
                for key, definition in BUILTINS.items()
            ] + [{"id": t.id, "builtin": False, "version": t.version,
                   "definition": json.loads(t.definition_json)} for t in custom]

    def template_versions(session: Session, wid: str, name: str):
        return session.scalars(select(OrganizationTemplateRow).where(
            OrganizationTemplateRow.workspace_id == wid, OrganizationTemplateRow.name == name,
        ).order_by(OrganizationTemplateRow.version.desc()))

    def import_template(session: Session, wid: str, payload: TemplateImport):
        definition = payload.portable.definition
        latest = None
        previous = None
        for row in template_versions(session, wid, definition.name):
            stored = OrganizationTemplate.model_validate_json(row.definition_json)
            if definition == stored:
                return JSONResponse({"action": "existing", "template_id": row.id, "version": row.version})
            if latest is None:
                latest, previous = row, stored

        conflict = reporting_conflict([(edge.source, edge.target, edge.kind) for edge in definition.edges])
        if conflict:
            raise HTTPException(422, conflict)
        version = latest.version + 1 if latest else 1
        content = json.dumps({
            "workspace_id": wid,
            "latest_id": latest.id if latest else None,
            "portable": payload.portable.model_dump(exclude_none=True),
        }, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        if payload.expected_plan_sha256 is None:
            return JSONResponse({
                "action": "revise" if latest else "create",
                "version": version,
                "definition": definition.model_dump(),
                **({"manifest": payload.portable.manifest.model_dump()} if payload.portable.manifest else {}),
                "changes": template_changes(previous, definition) if previous else [],
                "plan_sha256": digest,
            })
        if payload.expected_plan_sha256 != digest:
            raise HTTPException(409, "Template import changed; preview it again")

        new = OrganizationTemplateRow(workspace_id=wid, name=definition.name, version=version,
                                      definition_json=definition.model_dump_json())
        session.add(new)
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            for row in template_versions(session, wid, definition.name):
                if definition == OrganizationTemplate.model_validate_json(row.definition_json):
                    return JSONResponse({"action": "existing", "template_id": row.id, "version": row.version})
            raise HTTPException(409, "Concurrent template import; preview it again") from None
        return JSONResponse({"action": "saved", "template_id": new.id, "version": new.version}, status_code=201)

    @app.post(base + "/templates", status_code=201)
    def create_template(wid: str, payload: TemplateCreate | TemplateImport):
        with factory() as session:
            ensure_workspace(session, wid)
            if isinstance(payload, TemplateImport):
                return import_template(session, wid, payload)
            row = OrganizationTemplateRow(workspace_id=wid, name=payload.definition.name,
                                          version=1, definition_json=payload.definition.model_dump_json())
            session.add(row)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Template name already exists") from None
            return {"id": row.id, "builtin": False, "version": row.version,
                    "definition": payload.definition.model_dump()}

    @app.post(base + "/templates/{template_id}/apply", status_code=201)
    def apply_template(wid: str, template_id: str, payload: TemplateApply, request: Request):
        with factory() as session:
            ensure_workspace(session, wid)
            if template_id in BUILTINS:
                template = BUILTINS[template_id]
                version = 1
            else:
                row = session.get(OrganizationTemplateRow, template_id)
                if not row or row.workspace_id != wid:
                    raise HTTPException(404, "Template not found")
                template = OrganizationTemplate.model_validate_json(row.definition_json)
                version = row.version
            if payload.upgrade_team_id:
                return apply_team_upgrade(session, wid, template_id, version, template, payload, payload.upgrade_team_id, actor=principal(request))
            name = (payload.team_name or template.team_name).strip()
            if not name or len(name) > 90:
                raise HTTPException(422, "Invalid team name")
            from agentic_company.organization_templates import native_preset_guidance
            agents = [{**role.model_dump(), "name": f"{name}: {role.title}"[:120],
                       **native_preset_guidance(template_id, role.key)} for role in template.roles]
            from agentic_company.template_skill_setup import unavailable_skill_warnings
            for role in agents:
                warnings = unavailable_skill_warnings(session, wid, role["skills"])
                if warnings:
                    role["setup_required"] = [*role.get("setup_required", []), *warnings]
            edges = list(dict.fromkeys((edge.source, edge.target, edge.kind) for edge in template.edges))
            plan = {"template_id": template_id, "version": version, "team_name": name, "agents": agents,
                    "relations": [{"source": source, "target": target, "kind": kind}
                                  for source, target, kind in edges]}
            canonical = json.dumps({"workspace_id": wid, **plan}, sort_keys=True,
                                   ensure_ascii=False, separators=(",", ":"))
            digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
            conflicts = []
            if session.scalar(select(OrganizationTeamRow.id).where(
                    OrganizationTeamRow.workspace_id == wid, OrganizationTeamRow.name == name)):
                conflicts.append("Team already exists; no duplicate Agent creation")
            names = [agent["name"] for agent in agents]
            if len(set(names)) != len(names):
                conflicts.append("Template generates duplicate Agent names")
            if names and session.scalar(select(AgentProfileRow.id).where(
                    AgentProfileRow.workspace_id == wid, AgentProfileRow.name.in_(names)).limit(1)):
                conflicts.append("Agent name already exists")
            relation_conflict = reporting_conflict(edges)
            if relation_conflict:
                conflicts.append(relation_conflict)
            if payload.dry_run:
                return JSONResponse({**plan, "plan_sha256": digest, "conflicts": conflicts}, status_code=200)
            if payload.expected_plan_sha256 and payload.expected_plan_sha256 != digest:
                raise HTTPException(409, "Template plan changed; preview it again")
            if conflicts:
                from agentic_company.organization_templates import NATIVE_PRESET_GUIDANCE
                if template_id in NATIVE_PRESET_GUIDANCE and payload.expected_plan_sha256 == digest:
                    existing_team = session.scalar(select(OrganizationTeamRow).where(
                        OrganizationTeamRow.workspace_id == wid, OrganizationTeamRow.name == name))
                    origin = template_origin(existing_team) if existing_team else None
                    if (origin and origin.template_id == template_id and origin.version == version and
                            origin.definition == template):
                        members = set(session.scalars(select(OrganizationMembershipRow.agent_id).where(
                            OrganizationMembershipRow.workspace_id == wid,
                            OrganizationMembershipRow.team_id == existing_team.id)))
                        profiles = set(session.scalars(select(AgentProfileRow.id).where(
                            AgentProfileRow.workspace_id == wid,
                            AgentProfileRow.id.in_(list(origin.role_agents.values())))))
                        if set(origin.role_agents.values()).issubset(members & profiles):
                            return JSONResponse({"team_id": existing_team.id, "team_name": existing_team.name,
                                                 "agent_ids": origin.role_agents, "template_id": template_id,
                                                 "version": version}, status_code=200)
                raise HTTPException(409, conflicts[0])
            role_to_id: dict[str, str] = {}
            team = OrganizationTeamRow(workspace_id=wid, name=name)
            try:
                session.add(team)
                session.flush()
                for role in agents:
                    agent = AgentProfileRow(
                        workspace_id=wid, name=role["name"], role=role["title"],
                        capabilities_json=json.dumps(role["capabilities"]),
                        skill_ids_json=json.dumps(role["skills"]),
                    )
                    session.add(agent)
                    session.flush()
                    record_profile_revision(session, agent, actor=principal(request), reason="template_created")
                    role_to_id[role["key"]] = agent.id
                    session.add(OrganizationMembershipRow(workspace_id=wid, team_id=team.id, agent_id=agent.id))
                for source, target, kind in edges:
                    add_relation(session, wid, role_to_id[source], role_to_id[target], kind)
                team.template_application_json = TeamTemplateApplication(
                    template_id=template_id, version=version, definition=template, role_agents=role_to_id,
                ).model_dump_json()
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent template instantiation; reload") from None
            return {"team_id": team.id, "team_name": team.name, "agent_ids": role_to_id,
                    "template_id": template_id, "version": version}

    @app.put(base + "/teams/{team_id}")
    def rename_team(wid: str, team_id: str, payload: TeamCreate):
        with factory() as session:
            ensure_workspace(session, wid)
            team = scoped_team(session, wid, team_id, lock=True)
            if not team:
                raise HTTPException(404, "Team not found")
            team.name = payload.name.strip()
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Team name already used") from None
            return {"id": team.id, "name": team.name}

    @app.delete(base + "/teams/{team_id}/members/{agent_id}", status_code=204)
    def remove_team_member(wid: str, team_id: str, agent_id: str):
        with factory() as session:
            ensure_workspace(session, wid)
            team = scoped_team(session, wid, team_id, lock=True)
            if not team:
                raise HTTPException(404, "Team not found")
            membership = session.scalar(select(OrganizationMembershipRow).where(
                OrganizationMembershipRow.workspace_id == wid,
                OrganizationMembershipRow.team_id == team_id,
                OrganizationMembershipRow.agent_id == agent_id,
            ))
            if not membership:
                raise HTTPException(404, "Membership not found")
            session.delete(membership)
            session.commit()

    @app.delete(base + "/relations/{relation_id}", status_code=204)
    def remove_relation(wid: str, relation_id: str):
        with factory() as session:
            ensure_workspace(session, wid)
            relation = session.get(OrganizationRelationRow, relation_id)
            if not relation or relation.workspace_id != wid:
                raise HTTPException(404, "Relation not found")
            session.delete(relation)
            session.commit()

    @app.post(base + "/templates/{template_id}/revise", status_code=201)
    def revise_template(wid: str, template_id: str, payload: TemplateRevision):
        with factory() as session:
            ensure_workspace(session, wid)
            previous = session.get(OrganizationTemplateRow, template_id)
            if not previous or previous.workspace_id != wid:
                raise HTTPException(404, "Custom template version not found")
            if previous.version != payload.expected_version or previous.name != payload.definition.name:
                raise HTTPException(409, "Template revision or name mismatch")
            latest = session.scalar(select(OrganizationTemplateRow.version).where(
                OrganizationTemplateRow.workspace_id == wid,
                OrganizationTemplateRow.name == previous.name
            ).order_by(OrganizationTemplateRow.version.desc()).limit(1))
            if latest != previous.version:
                raise HTTPException(409, "Cannot revise an outdated template version")
            new = OrganizationTemplateRow(
                workspace_id=wid, name=previous.name, version=previous.version + 1,
                definition_json=payload.definition.model_dump_json(),
            )
            session.add(new)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent template revision") from None
            return {"id": new.id, "builtin": False, "version": new.version,
                    "definition": payload.definition.model_dump()}

    @app.get("/api/workspaces/{wid}/missions/{mid}/owner")
    def mission_owner(wid: str, mid: str):
        with factory() as session:
            ensure_workspace(session, wid)
            mission = session.get(MissionRow, mid)
            if not mission or mission.workspace_id != wid:
                raise HTTPException(404, "Mission not found")
            owner = session.get(MissionOwnerRow, mid)
            return {"mission_id": mid, "agent_id": owner.agent_id, "version": owner.version} if owner else None

    @app.post("/api/workspaces/{wid}/missions/{mid}/owner")
    def assign_mission_owner(wid: str, mid: str, payload: MissionOwnerCreate):
        with factory() as session:
            ensure_workspace(session, wid)
            mission = session.get(MissionRow, mid)
            if not mission or mission.workspace_id != wid:
                raise HTTPException(404, "Mission not found")
            get_agent(session, wid, payload.agent_id, enabled=True)
            existing = session.get(MissionOwnerRow, mid)
            if existing:
                if existing.agent_id != payload.agent_id:
                    raise HTTPException(409, "Ownership changes require an accepted handoff")
                return {"mission_id": mid, "agent_id": existing.agent_id, "version": existing.version}
            owner = MissionOwnerRow(mission_id=mid, workspace_id=wid, agent_id=payload.agent_id)
            session.add(owner)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Mission owner assigned concurrently") from None
            return {"mission_id": mid, "agent_id": owner.agent_id, "version": owner.version}

    @app.get(base + "/collaborations")
    def list_collaborations(wid: str, mission_id: str | None = None):
        with factory() as session:
            ensure_workspace(session, wid)
            query = select(CollaborationRequestRow).where(CollaborationRequestRow.workspace_id == wid)
            if mission_id:
                mission = session.get(MissionRow, mission_id)
                if mission is None or mission.workspace_id != wid:
                    raise HTTPException(404, "Mission not found")
                query = query.where(CollaborationRequestRow.mission_id == mission_id)
            return [collaboration_out(row) for row in session.scalars(
                query.order_by(CollaborationRequestRow.created_at.desc())).all()]

    @app.post(base + "/collaborations", status_code=201)
    def create_collaboration(wid: str, payload: CollaborationCreate, http_request: Request):
        with factory() as session:
            ensure_workspace(session, wid)
            get_agent(session, wid, payload.from_agent_id, enabled=True)
            get_agent(session, wid, payload.to_agent_id, enabled=True)
            if payload.from_agent_id == payload.to_agent_id:
                raise HTTPException(422, "Self-consultation is not allowed")
            if payload.mission_id:
                mission = session.get(MissionRow, payload.mission_id)
                if mission is None or mission.workspace_id != wid:
                    raise HTTPException(404, "Mission not found")
            if payload.kind == "handoff" and not payload.mission_id:
                raise HTTPException(422, "Handoff requires a Mission")
            existing = session.scalar(select(CollaborationRequestRow).where(
                CollaborationRequestRow.workspace_id == wid,
                CollaborationRequestRow.request_key == payload.request_key,
            ))
            if existing:
                fields = ("mission_id", "parent_id", "from_agent_id", "to_agent_id",
                          "kind", "purpose", "expected_result")
                if any(getattr(existing, f) != getattr(payload, f) for f in fields):
                    raise HTTPException(409, "Idempotency key already used for a different interaction")
                return collaboration_out(existing)

            hops = 1
            if payload.parent_id:
                parent = session.get(CollaborationRequestRow, payload.parent_id)
                if (not parent or parent.workspace_id != wid or
                        parent.mission_id != payload.mission_id or
                        parent.to_agent_id != payload.from_agent_id):
                    raise HTTPException(409, "Parent consultation does not match actor and Mission")
                hops = parent.hops + 1
                if hops > 3:
                    raise HTTPException(409, "Collaboration hop budget exceeded")
                visited = {payload.from_agent_id}
                cursor = parent
                while cursor:
                    visited.add(cursor.from_agent_id)
                    visited.add(cursor.to_agent_id)
                    cursor = session.get(CollaborationRequestRow, cursor.parent_id) if cursor.parent_id else None
                if payload.to_agent_id in visited:
                    raise HTTPException(409, "Collaboration cycle detected")

            if payload.kind == "handoff":
                owner = session.get(MissionOwnerRow, payload.mission_id)
                if not owner or owner.agent_id != payload.from_agent_id:
                    raise HTTPException(409, "Handoff must originate from current accountable owner")
            if payload.kind == "escalate":
                allowed = session.scalar(select(OrganizationRelationRow.id).where(
                    OrganizationRelationRow.workspace_id == wid,
                    OrganizationRelationRow.source_id == payload.from_agent_id,
                    OrganizationRelationRow.target_id == payload.to_agent_id,
                    OrganizationRelationRow.kind.in_(["reports_to", "escalates_to"]),
                ))
                if not allowed:
                    raise HTTPException(409, "Escalation target is not a configured manager")
            row = CollaborationRequestRow(
                workspace_id=wid, mission_id=payload.mission_id, parent_id=payload.parent_id,
                from_agent_id=payload.from_agent_id, to_agent_id=payload.to_agent_id,
                kind=payload.kind, request_key=payload.request_key,
                purpose=payload.purpose, expected_result=payload.expected_result, hops=hops,
            )
            session.add(row)
            try:
                session.flush()
                if payload.kind == "consult":
                    pin_advisory_project(session, row, None, principal(http_request),
                                         secured=http_request.app.state.security.enabled)
                    session.add(CollaborationRunRow(
                        collaboration_id=row.id, workspace_id=wid, state="queued", attempts=0,
                    ))
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent collaboration key conflict") from None
            return collaboration_out(row)

    @app.post(base + "/collaborations/auto-consult", status_code=201)
    def auto_route_consultation(wid: str, payload: AutoConsultCreate, http_request: Request):
        """Select an eligible specialist deterministically, then use the ordinary
        durable collaboration creation/queue path. A route is NOT a permission
        escalation or automatic transfer of Mission ownership.
        """
        import re
        required = {cap.casefold() for cap in payload.required_capabilities}
        if len(required) != len(payload.required_capabilities) or any(
            not re.fullmatch(r"[A-Za-z][A-Za-z0-9_.:-]{1,59}", cap)
            for cap in payload.required_capabilities
        ):
            raise HTTPException(422, "Invalid or duplicate capability names")

        with factory() as session:
            ensure_workspace(session, wid)
            get_agent(session, wid, payload.from_agent_id, enabled=True)
            if payload.mission_id:
                mission = session.get(MissionRow, payload.mission_id)
                if mission is None or mission.workspace_id != wid:
                    raise HTTPException(404, "Mission not found")

            previous = session.scalar(select(CollaborationRequestRow).where(
                CollaborationRequestRow.workspace_id == wid,
                CollaborationRequestRow.request_key == payload.request_key,
            ))
            if previous is not None:
                # The request key preserves the first selected specialist. A
                # retry must not spawn another worker after organization edits.
                same_request = (
                    previous.kind == "consult"
                    and previous.from_agent_id == payload.from_agent_id
                    and previous.mission_id == payload.mission_id
                    and previous.parent_id == payload.parent_id
                    and previous.purpose == payload.purpose
                    and previous.expected_result == payload.expected_result
                )
                if not same_request:
                    raise HTTPException(409, "Idempotency key belongs to another request")
                return collaboration_out(previous)

            visited = {payload.from_agent_id}
            if payload.parent_id:
                parent = session.get(CollaborationRequestRow, payload.parent_id)
                if not parent or parent.workspace_id != wid or (
                    parent.mission_id != payload.mission_id
                ) or parent.to_agent_id != payload.from_agent_id:
                    raise HTTPException(409, "Parent consultation does not match")
                if parent.hops >= 3:
                    raise HTTPException(409, "Collaboration hop budget exceeded")
                seen_requests = set()
                while parent:
                    if parent.id in seen_requests:
                        raise HTTPException(409, "Corrupt consultation ancestry")
                    seen_requests.add(parent.id)
                    visited.update((parent.from_agent_id, parent.to_agent_id))
                    parent = session.get(CollaborationRequestRow, parent.parent_id) if parent.parent_id else None

            # Affinity is preferred, but specialist capability is mandatory.
            directed = set(session.scalars(select(OrganizationRelationRow.target_id).where(
                OrganizationRelationRow.workspace_id == wid,
                OrganizationRelationRow.source_id == payload.from_agent_id,
                OrganizationRelationRow.kind == "consults",
            )).all())
            source_teams = set(session.scalars(select(OrganizationMembershipRow.team_id).where(
                OrganizationMembershipRow.workspace_id == wid,
                OrganizationMembershipRow.agent_id == payload.from_agent_id,
            )).all())
            members = session.scalars(select(OrganizationMembershipRow).where(
                OrganizationMembershipRow.workspace_id == wid
            )).all()
            teams_by_agent: dict[str, set[str]] = {}
            for member in members:
                teams_by_agent.setdefault(member.agent_id, set()).add(member.team_id)

            candidates = []
            for agent in session.scalars(select(AgentProfileRow).where(
                AgentProfileRow.workspace_id == wid,
                AgentProfileRow.enabled.is_(True),
            )).all():
                if agent.id in visited:
                    continue
                capabilities = {c.casefold() for c in json.loads(agent.capabilities_json)}
                if not required.issubset(capabilities):
                    continue
                affinity = 0 if agent.id in directed else (
                    1 if source_teams.intersection(teams_by_agent.get(agent.id, set())) else 2
                )
                candidates.append((affinity, agent.name.casefold(), agent.id))

            if not candidates:
                raise HTTPException(409, "No eligible specialist for required capabilities")
            selected_id = min(candidates)[2]

        # Re-use all normal scope, lineage, cycle, retry and queue guards.
        # The second transaction rechecks actor/target validity.
        return create_collaboration(wid, CollaborationCreate(
            request_key=payload.request_key,
            mission_id=payload.mission_id,
            parent_id=payload.parent_id,
            from_agent_id=payload.from_agent_id,
            to_agent_id=selected_id,
            kind="consult",
            purpose=payload.purpose,
            expected_result=payload.expected_result,
        ), http_request)

    @app.get(base + "/collaborations/{collaboration_id}/run")
    def read_consultation_run(wid: str, collaboration_id: str):
        with factory() as session:
            ensure_workspace(session, wid)
            collaboration = session.get(CollaborationRequestRow, collaboration_id)
            if not collaboration or collaboration.workspace_id != wid:
                raise HTTPException(404, "Collaboration not found")
            run = session.get(CollaborationRunRow, collaboration_id)
            return {"collaboration_id": collaboration_id, "state": run.state,
                    "attempts": run.attempts, "error_code": run.error_code} if run else None

    @app.post(base + "/collaborations/{collaboration_id}/retry", status_code=202)
    def retry_consultation(wid: str, collaboration_id: str, http_request: Request):
        with factory() as session:
            ensure_workspace(session, wid)
            run = session.scalar(select(CollaborationRunRow).where(
                CollaborationRunRow.workspace_id == wid,
                CollaborationRunRow.collaboration_id == collaboration_id).with_for_update())
            request = session.get(CollaborationRequestRow, collaboration_id)
            if (not request or request.workspace_id != wid or
                    not run):
                raise HTTPException(404, "Consultation not found")
            if run.state == "unknown" or (run.state in {"blocked", "failed", "interrupted"} and
                    not advisory_retry_is_proven_unsent(run.state, run.error_code, run.trace_json)):
                raise HTTPException(409, "Provider outcome unknown; consultation cannot be retried")
            if request.kind != "consult" or run.state not in {"blocked", "failed", "interrupted"}:
                raise HTTPException(409, "No failed consultation to retry")
            if run.attempts >= 2:
                raise HTTPException(409, "Consultation retry budget exhausted")
            scope = session.get(AdvisoryProjectScopeRow, (wid, collaboration_id))
            if scope and scope.principal_id != principal(http_request):
                raise HTTPException(403, "Project consultation retry requires the original requester")
            get_agent(session, wid, request.to_agent_id, enabled=True)
            changed = session.execute(update(CollaborationRunRow).where(
                CollaborationRunRow.collaboration_id == collaboration_id,
                CollaborationRunRow.workspace_id == wid,
                CollaborationRunRow.state == run.state,
                CollaborationRunRow.trace_json == run.trace_json,
                CollaborationRunRow.attempts == run.attempts,
            ).values(state="queued", claim_token=None, lease_until=None,
                     error_code=None, trace_json=PRE_SEND_TRACE))
            if changed.rowcount != 1:
                raise HTTPException(409, "Consultation changed; refresh its status")
            request.state = "pending"
            request.response = None
            session.commit()
            return {"collaboration_id": collaboration_id, "state": "queued",
                    "attempts": run.attempts}

    @app.post(base + "/collaborations/{collaboration_id}/stop")
    def stop_consultation(wid: str, collaboration_id: str):
        with factory.begin() as session:
            run = session.scalar(select(CollaborationRunRow).where(
                CollaborationRunRow.workspace_id == wid,
                CollaborationRunRow.collaboration_id == collaboration_id).with_for_update())
            request = session.get(CollaborationRequestRow, collaboration_id)
            if not run or not request or request.workspace_id != wid or request.kind != "consult":
                raise HTTPException(404, "Consultation not found")
            result = {"collaboration_id": collaboration_id, "state": "cancelled",
                      "attempts": run.attempts}
            if run.state == request.state == "cancelled":
                return result
            phase = advisory_dispatch_phase(run.trace_json)
            queued_unsent = run.state == "queued" and (phase == "prepared" or (
                run.attempts == 0 and run.trace_json is None))
            proven_unsent = (run.state in {"running", "blocked", "interrupted"} and
                advisory_retry_is_proven_unsent(run.state, run.error_code, run.trace_json))
            if request.state not in {"pending", "blocked", "interrupted"} or not (queued_unsent or proven_unsent):
                raise HTTPException(409, "Consultation is no longer eligible for a stop before send")
            if not close_before_send(session, wid, collaboration_id, run.claim_token):
                raise HTTPException(409, "The Model Worker has claimed this consultation")
            changed = session.execute(update(CollaborationRunRow).where(
                CollaborationRunRow.workspace_id == wid,
                CollaborationRunRow.collaboration_id == collaboration_id,
                CollaborationRunRow.state == run.state,
                CollaborationRunRow.claim_token == run.claim_token,
                CollaborationRunRow.trace_json == run.trace_json,
            ).values(state="cancelled", claim_token=None, lease_until=None,
                     error_code="ADVISORY_STOPPED_BEFORE_SEND"))
            if changed.rowcount != 1:
                raise HTTPException(409, "Consultation changed; refresh its status")
            request.state = "cancelled"
            return result

    @app.post(base + "/collaborations/{collaboration_id}/respond")
    def respond_collaboration(wid: str, collaboration_id: str, payload: CollaborationRespond):
        with factory() as session:
            ensure_workspace(session, wid)
            row = session.get(CollaborationRequestRow, collaboration_id)
            if row is None or row.workspace_id != wid:
                raise HTTPException(404, "Collaboration not found")
            get_agent(session, wid, payload.actor_agent_id, enabled=True)
            if row.to_agent_id != payload.actor_agent_id:
                raise HTTPException(403, "Only the recipient can respond")
            if row.state != "pending":
                raise HTTPException(409, "Collaboration already has a response")
            if row.kind == "consult" and session.get(CollaborationRunRow, row.id):
                raise HTTPException(409, "Consultation is handled by the advisory worker")

            if row.kind == "handoff" and payload.accepted:
                owner = session.get(MissionOwnerRow, row.mission_id)
                if owner is None or owner.agent_id != row.from_agent_id:
                    raise HTTPException(409, "Mission owner changed; handoff is stale")
                owner.agent_id = row.to_agent_id
                owner.version += 1
            row.state = "accepted" if payload.accepted else "declined"
            row.response = payload.result
            session.commit()
            return collaboration_out(row)
