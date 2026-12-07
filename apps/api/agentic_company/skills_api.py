"""Versioned prompt guidance for a specific execution scope.

No skill text can grant tools, filesystem access, model keys or production rights.
Human confirmation here is a local UI/API action, NOT authenticated RBAC.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from agentic_company.db import ActiveSkillRow, SkillActivationEventRow, SkillRevisionRow, WorkspaceRow

SLUG = re.compile(r"^[a-z][a-z0-9-]{2,63}$")


class SkillManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    slug: str = Field(pattern=r"^[a-z][a-z0-9-]{2,63}$")
    title: str = Field(min_length=3, max_length=100)
    description: str = Field(min_length=10, max_length=600)
    instructions: str = Field(min_length=20, max_length=4000)
    mode: Literal["advisory_prompt"] = "advisory_prompt"
    scope: Literal["consultation", "conversation", "planning"] = "consultation"


class CreateSkillRevision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    manifest: SkillManifest
    expected_latest_version: int = Field(ge=0, le=1000000)


class ActivateSkill(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision_id: str
    content_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    expected_generation: int = Field(ge=0)
    confirm: Literal[True]


class DeactivateSkill(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_generation: int = Field(ge=1)
    confirm: Literal[True]


def fingerprint(manifest: SkillManifest) -> str:
    canonical = json.dumps(manifest.model_dump(mode="json"), ensure_ascii=False,
                           sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def revision_integrity(row: SkillRevisionRow) -> bool:
    """Rehash immutable content at use time; old schema validation alone is insufficient."""
    try:
        manifest = SkillManifest.model_validate_json(row.manifest_json)
        return manifest.slug == row.slug and fingerprint(manifest) == row.content_sha256
    except (ValueError, TypeError):
        return False


def revision_view(row: SkillRevisionRow) -> dict:
    return {
        "id": row.id, "workspace_id": row.workspace_id, "slug": row.slug,
        "version": row.version, "content_sha256": row.content_sha256,
        "manifest": json.loads(row.manifest_json),
        "evaluation_state": row.evaluation_state,
        "evaluation": json.loads(row.evaluation_json) if row.evaluation_json else None,
    }


def pointer_view(row: ActiveSkillRow | None, slug: str) -> dict:
    return {
        "slug": slug,
        "generation": row.generation if row else 0,
        "revision_id": row.revision_id if row else None,
        "active": row is not None and row.revision_id is not None,
    }


def require_workspace(session, wid: str):
    if session.get(WorkspaceRow, wid) is None:
        raise HTTPException(404, "Workspace not found")


def require_slug(slug: str):
    if not SLUG.fullmatch(slug):
        raise HTTPException(404, "Skill not found")


def get_revision(session, wid: str, slug: str, revision_id: str) -> SkillRevisionRow:
    require_slug(slug)
    row = session.get(SkillRevisionRow, revision_id)
    if row is None or row.workspace_id != wid or row.slug != slug:
        raise HTTPException(404, "Skill revision not found")
    return row


def add_skill_revision(session, wid: str, manifest: SkillManifest, expected_latest_version: int):
    current = session.scalar(
        select(SkillRevisionRow).where(
            SkillRevisionRow.workspace_id == wid,
            SkillRevisionRow.slug == manifest.slug,
        ).order_by(SkillRevisionRow.version.desc()).limit(1)
    )
    version = current.version if current else 0
    if version != expected_latest_version:
        raise HTTPException(409, "Skill revision version conflict")
    row = SkillRevisionRow(
        workspace_id=wid, slug=manifest.slug, version=version + 1,
        manifest_json=json.dumps(manifest.model_dump(mode="json"),
                                 sort_keys=True, ensure_ascii=False),
        content_sha256=fingerprint(manifest), evaluation_state="pending",
    )
    session.add(row)
    return row


def evaluate_skill_schema(row: SkillRevisionRow) -> None:
    try:
        raw = json.loads(row.manifest_json)
        manifest = SkillManifest.model_validate(raw)
        checks = {
            "schema": manifest.slug == row.slug,
            "manifest_sha256": fingerprint(manifest) == row.content_sha256,
            "privileges": manifest.mode == "advisory_prompt",
        }
    except (ValueError, TypeError):
        checks = {"schema": False, "manifest_sha256": False, "privileges": False}
    state = "schema_valid" if all(checks.values()) else "rejected"
    # Evaluation is idempotent and cannot quietly revert rejection.
    if row.evaluation_state not in {"pending", state}:
        raise HTTPException(409, "Skill evaluation result changed")
    row.evaluation_state = state
    row.evaluation_json = json.dumps({
        "checks": checks, "kind": "deterministic_schema_only",
        "human_review_required": True,
        "functional_evaluation": "not_run",
    }, sort_keys=True)


def activate_skill_revision(session, wid: str, slug: str, payload: ActivateSkill, *, security=None) -> None:
    row = get_revision(session, wid, slug, payload.revision_id)
    if (row.evaluation_state != "schema_valid" or row.content_sha256 != payload.content_sha256
            or not revision_integrity(row)):
        raise HTTPException(409, "Exact untampered schema-checked revision and SHA required")
    from agentic_company.m7_improvement_changes import require_staged_skill_activation
    require_staged_skill_activation(session, wid, row, security)
    # No runtime tool/grant/code privileges are granted by this pointer.
    pointer = session.get(ActiveSkillRow, (wid, slug))
    generation = pointer.generation if pointer else 0
    if generation != payload.expected_generation:
        raise HTTPException(409, "Active skill changed; refresh first")
    previous_revision_id = pointer.revision_id if pointer else None
    if pointer is None:
        session.add(ActiveSkillRow(workspace_id=wid, slug=slug,
                                   revision_id=row.id, generation=1))
    else:
        moved = session.execute(
            update(ActiveSkillRow)
            .where(ActiveSkillRow.workspace_id == wid,
                   ActiveSkillRow.slug == slug,
                   ActiveSkillRow.generation == payload.expected_generation)
            .values(revision_id=row.id,
                    generation=ActiveSkillRow.generation + 1,
                    changed_at=datetime.now(timezone.utc))
        )
        if moved.rowcount != 1:
            raise HTTPException(409, "Concurrent skill activation")
    session.add(SkillActivationEventRow(
        workspace_id=wid, slug=slug,
        previous_revision_id=previous_revision_id, new_revision_id=row.id,
        previous_generation=generation, new_generation=generation + 1,
        event_kind="activate",
    ))


def register_skill_routes(app: FastAPI, factory: sessionmaker):
    base = "/api/workspaces/{wid}/skills"

    @app.get(base)
    def list_skills(wid: str):
        with factory() as session:
            require_workspace(session, wid)
            pointers = {p.slug: p for p in session.scalars(
                select(ActiveSkillRow).where(ActiveSkillRow.workspace_id == wid)
            )}
            active_ids = {pointer.revision_id for pointer in pointers.values() if pointer.revision_id}
            active_rows = {}
            latest = {}
            for row in session.scalars(
                select(SkillRevisionRow).where(SkillRevisionRow.workspace_id == wid)
                .order_by(SkillRevisionRow.slug, SkillRevisionRow.version.desc())
            ):
                if row.slug not in latest:
                    latest[row.slug] = row
                if (row.id in active_ids and row.evaluation_state == "schema_valid"
                        and revision_integrity(row)):
                    active_rows[row.id] = row
            summaries = []
            for slug, row in sorted(latest.items()):
                pointer = pointer_view(pointers.get(slug), slug)
                active = active_rows.get(pointer["revision_id"])
                if active and active.slug != slug:
                    active = None
                summaries.append({**pointer, "latest_version": row.version,
                    "latest_sha256": row.content_sha256, "latest_evaluation_state": row.evaluation_state,
                    "active_version": active.version if active else None,
                    "active_sha256": active.content_sha256 if active else None})
            return summaries

    @app.post(base + "/revisions", status_code=201)
    def create_revision(wid: str, payload: CreateSkillRevision, request: Request):
        manifest = payload.manifest
        with factory() as session:
            from agentic_company.config_repository import write_actor
            write_actor(session, request, wid, "edit")
            require_workspace(session, wid)
            row = add_skill_revision(session, wid, manifest, payload.expected_latest_version)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent skill revision; refresh") from None
            return revision_view(row)

    @app.get(base + "/{slug}/revisions")
    def revisions(wid: str, slug: str):
        with factory() as session:
            require_workspace(session, wid)
            require_slug(slug)
            rows = session.scalars(
                select(SkillRevisionRow).where(
                    SkillRevisionRow.workspace_id == wid, SkillRevisionRow.slug == slug
                ).order_by(SkillRevisionRow.version.desc())
            ).all()
            return [revision_view(row) for row in rows]

    @app.post(base + "/{slug}/revisions/{revision_id}/evaluate")
    def evaluate_revision(wid: str, slug: str, revision_id: str, request: Request):
        # Schema/checksum verification only; not a security audit or LLM eval.
        with factory() as session:
            from agentic_company.config_repository import write_actor
            write_actor(session, request, wid, "edit")
            require_workspace(session, wid)
            row = get_revision(session, wid, slug, revision_id)
            evaluate_skill_schema(row)
            session.commit()
            return revision_view(row)

    @app.get(base + "/{slug}/active")
    def active_skill(wid: str, slug: str):
        with factory() as session:
            require_workspace(session, wid)
            require_slug(slug)
            pointer = session.get(ActiveSkillRow, (wid, slug))
            if not pointer or not pointer.revision_id:
                return {**pointer_view(pointer, slug), "revision": None}
            revision = get_revision(session, wid, slug, pointer.revision_id)
            if revision.evaluation_state != "schema_valid" or not revision_integrity(revision):
                raise HTTPException(409, "Active skill no longer passes integrity checks")
            return {**pointer_view(pointer, slug), "revision": revision_view(revision)}

    @app.get(base + "/{slug}/history")
    def activation_history(wid: str, slug: str):
        with factory() as session:
            require_workspace(session, wid)
            require_slug(slug)
            rows = session.scalars(select(SkillActivationEventRow).where(
                SkillActivationEventRow.workspace_id == wid,
                SkillActivationEventRow.slug == slug,
            ).order_by(SkillActivationEventRow.created_at, SkillActivationEventRow.id)).all()
            return [{
                "kind": event.event_kind,
                "from_revision_id": event.previous_revision_id,
                "to_revision_id": event.new_revision_id,
                "from_generation": event.previous_generation,
                "to_generation": event.new_generation,
                "timestamp": event.created_at.isoformat(),
            } for event in rows]

    @app.post(base + "/{slug}/activate")
    def activate(wid: str, slug: str, payload: ActivateSkill, request: Request):
        from agentic_company.config_repository import write_actor
        with factory() as session:
            write_actor(session, request, wid, "admin")
            activate_skill_revision(session, wid, slug, payload, security=request.app.state.security)
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(409, "Concurrent skill activation") from None
            return pointer_view(session.get(ActiveSkillRow, (wid, slug)), slug)

    @app.post(base + "/{slug}/deactivate")
    def deactivate(wid: str, slug: str, payload: DeactivateSkill, request: Request):
        with factory() as session:
            from agentic_company.config_repository import write_actor
            write_actor(session, request, wid, "admin", active=False)
            require_workspace(session, wid)
            require_slug(slug)
            current = session.get(ActiveSkillRow, (wid, slug))
            previous_revision_id = current.revision_id if current else None
            changed = session.execute(
                update(ActiveSkillRow)
                .where(ActiveSkillRow.workspace_id == wid,
                       ActiveSkillRow.slug == slug,
                       ActiveSkillRow.revision_id.is_not(None),
                       ActiveSkillRow.generation == payload.expected_generation)
                .values(revision_id=None,
                        generation=ActiveSkillRow.generation + 1,
                        changed_at=datetime.now(timezone.utc))
            )
            if changed.rowcount != 1:
                raise HTTPException(409, "Active skill missing or generation changed")
            session.add(SkillActivationEventRow(
                workspace_id=wid, slug=slug,
                previous_revision_id=previous_revision_id, new_revision_id=None,
                previous_generation=payload.expected_generation,
                new_generation=payload.expected_generation + 1,
                event_kind="deactivate",
            ))
            session.commit()
            return pointer_view(session.get(ActiveSkillRow, (wid, slug)), slug)
