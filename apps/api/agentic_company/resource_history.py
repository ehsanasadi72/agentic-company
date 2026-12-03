"""Scoped immutable Agent/Skill history and exact typed comparisons.

The current AgentProfileRow and SkillRevisionRow remain authoritative.
Neither a snapshot nor an inactive historical Skill grants execution.
"""
from __future__ import annotations

import json

from fastapi import FastAPI, HTTPException, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from agentic_company.agent_revision_codec import FIELDS, profile_snapshot, verified_snapshot
from agentic_company.db import ActiveSkillRow, AgentProfileRow, SkillRevisionRow, WorkspaceRow
from agentic_company.skills_api import SLUG, revision_integrity
from agentic_company.version_control_models import AgentProfileRevisionRow


def _snapshot(agent):
    try:
        return profile_snapshot(agent.workspace_id, agent.id, agent.version,
            agent.name, agent.role, agent.capabilities_json, agent.skill_ids_json,
            agent.model_profile, agent.enabled)
    except (ValueError, TypeError, UnicodeError):
        raise HTTPException(409, "Agent profile cannot be captured in version history") from None


def record_profile_revision(session: Session, agent: AgentProfileRow, *, actor: str | None,
                            reason: str) -> AgentProfileRevisionRow:
    """Capture only the actual locked/current profile inside its write transaction."""
    raw, digest = _snapshot(agent)
    existing = session.scalar(select(AgentProfileRevisionRow).where(
        AgentProfileRevisionRow.workspace_id == agent.workspace_id,
        AgentProfileRevisionRow.agent_id == agent.id,
        AgentProfileRevisionRow.profile_version == agent.version,
    ))
    if existing is not None:
        if existing.content_sha256 != digest or existing.content_json != raw:
            raise HTTPException(409, "Current Agent generation conflicts with recorded history")
        return existing
    row = AgentProfileRevisionRow(
        workspace_id=agent.workspace_id, agent_id=agent.id, profile_version=agent.version,
        content_json=raw, content_sha256=digest, created_by=actor, reason=reason,
    )
    session.add(row)
    session.flush()
    return row


def _agent(session, wid, aid):
    row = session.get(AgentProfileRow, aid, populate_existing=True)
    if not row or row.workspace_id != wid:
        raise HTTPException(404, "Agent not found")
    return row


def _agent_content(row):
    try:
        return verified_snapshot(row.content_json, row.content_sha256,
            row.workspace_id, row.agent_id, row.profile_version)
    except (ValueError, TypeError, UnicodeError):
        raise HTTPException(409, "Agent revision integrity check failed") from None


def agent_ref(row):
    _agent_content(row)
    return {
        "schema_version": 1, "workspace_id": row.workspace_id, "resource_kind": "agent",
        "resource_id": row.agent_id, "revision_id": row.id,
        "revision_number": row.profile_version, "content_sha256": row.content_sha256,
    }


def _revision(session, wid, aid, number):
    row = session.scalar(select(AgentProfileRevisionRow).where(
        AgentProfileRevisionRow.workspace_id == wid, AgentProfileRevisionRow.agent_id == aid,
        AgentProfileRevisionRow.profile_version == number,
    ))
    if row is None:
        raise HTTPException(404, "Agent revision not recorded")
    return row


def _agent_view(row, current_version):
    return {**agent_ref(row), "recorded_at": row.recorded_at,
        "reason": row.reason, "current": row.profile_version == current_version}


def skill_ref(row):
    if row.evaluation_state == "rejected" or not revision_integrity(row):
        raise HTTPException(409, "Skill revision integrity or evaluation rejected")
    return {
        "schema_version": 1, "workspace_id": row.workspace_id, "resource_kind": "skill",
        "resource_id": row.slug, "revision_id": row.id,
        "revision_number": row.version, "content_sha256": row.content_sha256,
    }


def _skill(session, wid, slug, rid):
    row = session.get(SkillRevisionRow, rid, populate_existing=True)
    if row is None or row.workspace_id != wid or row.slug != slug:
        raise HTTPException(404, "Skill revision not found")
    skill_ref(row)
    return row


def _skill_pointer(session, wid, slug):
    return session.get(ActiveSkillRow, (wid, slug), populate_existing=True)


def _skill_view(row, pointer):
    try:
        ref = skill_ref(row)
    except HTTPException:
        return {"revision_number": row.version, "available": False,
                "evaluation_state": row.evaluation_state, "active": False}
    return {**ref, "available": True, "evaluation_state": row.evaluation_state,
        "active": bool(pointer and pointer.revision_id == row.id
                       and row.evaluation_state == "schema_valid")}


def _changes(before, after, fields):
    return [{"field": field, "before": before.get(field), "after": after.get(field)}
            for field in fields if before.get(field) != after.get(field)]


def register_resource_history_routes(app: FastAPI, factory: sessionmaker):
    agents = "/api/workspaces/{wid}/organization/agents/{aid}"
    skills = "/api/workspaces/{wid}/version-control/skills/{slug}"

    @app.get(agents + "/revisions")
    def agent_history(wid: str, aid: str, response: Response,
                      before_version: int | None = Query(None, ge=1),
                      limit: int = Query(20, ge=1, le=50)):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            agent = _agent(session, wid, aid)
            statement = select(AgentProfileRevisionRow).where(
                AgentProfileRevisionRow.workspace_id == wid,
                AgentProfileRevisionRow.agent_id == aid)
            if before_version is not None:
                statement = statement.where(AgentProfileRevisionRow.profile_version < before_version)
            rows = session.scalars(statement.order_by(
                AgentProfileRevisionRow.profile_version.desc()).limit(limit + 1)).all()
            current = session.scalar(select(AgentProfileRevisionRow).where(
                AgentProfileRevisionRow.workspace_id == wid, AgentProfileRevisionRow.agent_id == aid,
                AgentProfileRevisionRow.profile_version == agent.version))
            current_recorded = False
            if current is not None:
                _agent_content(current)
                if (current.content_json, current.content_sha256) != _snapshot(agent):
                    raise HTTPException(409, "Current Agent profile does not match recorded generation")
                current_recorded = True
            return {"items": [_agent_view(row, agent.version) for row in rows[:limit]],
                    "current_profile_version": agent.version, "current_recorded": current_recorded,
                    "next_before_version": rows[limit - 1].profile_version if len(rows) > limit else None}

    @app.get(agents + "/revisions/{version}")
    def agent_revision(wid: str, aid: str, version: int, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            agent = _agent(session, wid, aid)
            row = _revision(session, wid, aid, version)
            return {**_agent_view(row, agent.version), "definition": _agent_content(row)["definition"]}

    @app.get(agents + "/revision-diff")
    def agent_diff(wid: str, aid: str, response: Response,
                   from_version: int = Query(ge=1), to_version: int = Query(ge=1)):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            _agent(session, wid, aid)
            left, right = (_revision(session, wid, aid, v) for v in (from_version, to_version))
            return {"from": agent_ref(left), "to": agent_ref(right),
                    "changes": _changes(_agent_content(left)["definition"],
                                        _agent_content(right)["definition"], FIELDS)}

    @app.get(skills + "/revisions")
    def skill_history(wid: str, slug: str, response: Response,
                      before_version: int | None = Query(None, ge=1),
                      limit: int = Query(20, ge=1, le=50)):
        response.headers["Cache-Control"] = "no-store"
        if not SLUG.fullmatch(slug):
            raise HTTPException(404, "Skill not found")
        with factory() as session:
            if session.get(WorkspaceRow, wid) is None:
                raise HTTPException(404, "Workspace not found")
            statement = select(SkillRevisionRow).where(
                SkillRevisionRow.workspace_id == wid, SkillRevisionRow.slug == slug)
            if before_version is not None:
                statement = statement.where(SkillRevisionRow.version < before_version)
            rows = session.scalars(statement.order_by(SkillRevisionRow.version.desc())
                                   .limit(limit + 1)).all()
            pointer = _skill_pointer(session, wid, slug)
            return {"items": [_skill_view(row, pointer) for row in rows[:limit]],
                    "next_before_version": rows[limit - 1].version if len(rows) > limit else None}

    @app.get(skills + "/revision-diff")
    def skill_diff(wid: str, slug: str, response: Response,
                   from_revision: str = Query(min_length=36, max_length=36),
                   to_revision: str = Query(min_length=36, max_length=36)):
        response.headers["Cache-Control"] = "no-store"
        if not SLUG.fullmatch(slug):
            raise HTTPException(404, "Skill not found")
        with factory() as session:
            left, right = (_skill(session, wid, slug, rid) for rid in (from_revision, to_revision))
            before, after = json.loads(left.manifest_json), json.loads(right.manifest_json)
            return {"from": skill_ref(left), "to": skill_ref(right),
                    "changes": _changes(before, after,
                        ("title", "description", "instructions", "mode", "scope"))}

    @app.get(agents + "/revision-dependencies")
    def agent_dependencies(wid: str, aid: str, response: Response, version: int = Query(ge=1)):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            _agent(session, wid, aid)
            row = _revision(session, wid, aid, version)
            slugs = _agent_content(row)["definition"]["skills"]
            items = []
            for slug in dict.fromkeys(slugs):
                if not SLUG.fullmatch(slug):
                    items.append({"slug": slug, "state": "unavailable", "revision": None})
                    continue
                pointer = _skill_pointer(session, wid, slug)
                skill = session.get(SkillRevisionRow, pointer.revision_id) if pointer and pointer.revision_id else None
                if (skill and skill.workspace_id == wid and skill.slug == slug
                        and skill.evaluation_state == "schema_valid" and revision_integrity(skill)):
                    items.append({"slug": slug, "state": "active", "revision": skill_ref(skill)})
                else:
                    items.append({"slug": slug, "state": "unavailable", "revision": None})
            return {"agent_revision": agent_ref(row), "resolution": "current_not_historical_lock", "items": items}
