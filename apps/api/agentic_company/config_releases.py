"""Immutable reviewed configuration releases and reference-only portable manifests.

Channel events select validation candidates only. They neither mutate live domains
nor authorize production deployment. Existing run authority remains independent.
"""
import json
from typing import Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from agentic_company.agent_revision_codec import canonical_json
from agentic_company.config_changes import get_change, _reviewer_live
from agentic_company.config_repository import (
    Initialize, Identifier, Digest, branch_or_404, get_commit, read_tree,
    request_digest, write_actor, require_workspace, replay_event, require_head,
    create_commit, move_head, add_event, verified_tree, digest, tree_diff,
)
from agentic_company.config_resource_adapters import extended_refs
from agentic_company.config_git_bridge import GitProof, verify_git_proof
from agentic_company.version_control_models import (
    WorkspaceConfigReleaseRow, WorkspaceConfigChannelEventRow, WorkspaceConfigReviewRow,
)


class ReleaseCreate(Initialize):
    tag: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,79}$")
    change_id: Identifier
    commit_id: Identifier
    expected_commit_sha256: Digest


class ChannelSelect(Initialize):
    release_id: Identifier
    manifest_sha256: Digest
    expected_generation: int = Field(strict=True, ge=0)


class PortableManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["agentic-company/config-refs-v1"]
    workspace_id: Identifier
    tree: dict
    tree_sha256: Digest


class ImportCreate(Initialize):
    manifest: PortableManifest
    expected_manifest_sha256: Digest
    expected_generation: int = Field(strict=True, ge=1)
    expected_head: Identifier | None
    message: str = Field(min_length=3, max_length=500)


class GitImportCreate(Initialize):
    proof: GitProof
    expected_proof_sha256: Digest
    expected_generation: int = Field(strict=True, ge=1)
    expected_head: Identifier | None
    message: str = Field(min_length=3, max_length=150)


def _git_candidate(session, wid, proof):
    try:
        raw, provenance = verify_git_proof(proof.model_dump(mode="json"))
        manifest = PortableManifest.model_validate_json(raw)
        if canonical_json(manifest.model_dump(mode="json")) != raw:
            raise ValueError("Manifest must use exact canonical bytes")
    except (ValueError, TypeError, RecursionError, UnicodeError):
        raise HTTPException(422, "Invalid Git object proof or portable manifest") from None
    tree, manifest_sha = _portable(session, wid, manifest)
    return tree, manifest_sha, provenance


def _portable(session, wid, manifest):
    value = manifest.model_dump(mode="json")
    if manifest.workspace_id != wid:
        raise HTTPException(404, "Portable configuration unavailable")
    tree = verified_tree(session, wid, canonical_json(manifest.tree).decode(), manifest.tree_sha256)
    return tree, digest(value)


def _review(session, security, change, commit):
    review = session.get(WorkspaceConfigReviewRow, change.id, populate_existing=True)
    if (change.state != "merged" or change.target_name != "main" or change.merge_commit_id != commit.id
        or change.candidate_tree_sha256 != commit.tree_sha256 or not review
        or review.workspace_id != commit.workspace_id or review.decision != "accepted"
        or review.candidate_tree_sha256 != commit.tree_sha256 or review.preview_sha256 != change.preview_sha256
        or not _reviewer_live(session, security, review)):
        raise HTTPException(409, "Current reviewed protected merge required")
    return review


def _release(session, wid, rid, security=None):
    row = session.get(WorkspaceConfigReleaseRow, rid, populate_existing=True)
    if not row or row.workspace_id != wid:
        raise HTTPException(404, "Configuration release unavailable")
    commit = get_commit(session, wid, row.commit_id)
    try:
        value = json.loads(row.manifest_json)
        if not isinstance(value, dict) or set(value) != {"schema_version", "workspace_id", "tag", "commit_id", "commit_sha256", "change_id", "reviewer", "review_authority", "tree", "purpose"}:
            raise ValueError("Invalid manifest")
    except (ValueError, TypeError):
        raise HTTPException(409, "Release integrity failed") from None
    if (digest(value) != row.manifest_sha256 or canonical_json(value).decode() != row.manifest_json
        or value["workspace_id"] != wid or value["commit_id"] != commit.id
        or value["commit_sha256"] != commit.commit_sha256 or value["tag"] != row.tag
        or value["change_id"] != row.change_id or value["tree"] != read_tree(session, wid, commit.id)):
        raise HTTPException(409, "Release integrity failed")
    if security is not None:
        change = get_change(session, wid, row.change_id)
        review = _review(session, security, change, commit)
        from agentic_company.m7_evaluation_pipeline import require_evaluation_ready
        require_evaluation_ready(session, security, change)
        if value["reviewer"] != review.reviewer or value["review_authority"] != review.authority:
            raise HTTPException(409, "Release review changed")
    return row, value


def _release_view(row, value):
    return {"id": row.id, "tag": row.tag, "manifest_sha256": row.manifest_sha256,
            "manifest": value, "runtime_activated": False, "created_at": row.created_at}


def _current_channel(session, wid, channel):
    return session.scalar(select(WorkspaceConfigChannelEventRow).where(
        WorkspaceConfigChannelEventRow.workspace_id == wid, WorkspaceConfigChannelEventRow.channel == channel
    ).order_by(WorkspaceConfigChannelEventRow.generation.desc()).limit(1))


def _event_view(row):
    return {"id": row.id, "channel": row.channel, "generation": row.generation, "release_id": row.release_id,
            "runtime_activated": False, "created_at": row.created_at}


def register_release_routes(app: FastAPI, factory):
    base = "/api/workspaces/{wid}/version-control"

    @app.get(base + "/extended-resources")
    def resources(wid: str, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            require_workspace(session, wid)
            return extended_refs(session, wid)

    @app.get(base + "/commits/{commit_id}/portable")
    def portable(wid: str, commit_id: str, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            row = get_commit(session, wid, commit_id)
            value = {"format": "agentic-company/config-refs-v1", "workspace_id": wid,
                     "tree": read_tree(session, wid, row.id), "tree_sha256": row.tree_sha256}
            return {"manifest": value, "manifest_sha256": digest(value)}

    @app.post(base + "/branches/{name}/import-preview")
    def import_preview(wid: str, name: str, payload: PortableManifest):
        with factory() as session:
            branch = branch_or_404(session, wid, name)
            tree, sha = _portable(session, wid, payload)
            return {"manifest_sha256": sha, "generation": branch.generation,
                    "head_commit_id": branch.head_commit_id, "protected": branch.protected,
                    "changes": tree_diff(read_tree(session, wid, branch.head_commit_id), tree)}

    @app.post(base + "/branches/{name}/import", status_code=201)
    def import_commit(wid: str, name: str, payload: ImportCreate, request: Request):
        with factory.begin() as session:
            actor = write_actor(session, request, wid, "edit")
            sha = request_digest("portable-import", payload, workspace_id=wid, branch=name)
            prior = replay_event(session, wid, actor, payload.request_id, sha)
            if prior is not None:
                return prior
            branch = branch_or_404(session, wid, name)
            if branch.protected:
                raise HTTPException(403, "Import requires an unprotected branch")
            require_head(branch, payload.expected_generation, payload.expected_head)
            tree, manifest_sha = _portable(session, wid, payload.manifest)
            if manifest_sha != payload.expected_manifest_sha256:
                raise HTTPException(409, "Preview the current portable manifest")
            old = branch.head_commit_id
            if tree == read_tree(session, wid, old):
                raise HTTPException(409, "No configuration tree change")
            row = create_commit(session, wid, actor, payload.message, tree, [old] if old else [])
            move_head(session, branch, row.id, payload.expected_generation, payload.expected_head)
            return add_event(session, branch, previous=old, kind="commit", actor=actor,
                             request_id=payload.request_id, request_sha=sha)

    @app.post(base + "/branches/{name}/git-import-preview")
    def git_import_preview(wid: str, name: str, payload: GitProof):
        with factory() as session:
            branch = branch_or_404(session, wid, name)
            tree, manifest_sha, provenance = _git_candidate(session, wid, payload)
            return {"proof_sha256": digest(payload.model_dump(mode="json")),
                    "manifest_sha256": manifest_sha, "git_source": provenance,
                    "generation": branch.generation, "head_commit_id": branch.head_commit_id,
                    "protected": branch.protected,
                    "changes": tree_diff(read_tree(session, wid, branch.head_commit_id), tree),
                    "runtime_activated": False}

    @app.post(base + "/branches/{name}/git-import", status_code=201)
    def git_import(wid: str, name: str, payload: GitImportCreate, request: Request):
        with factory.begin() as session:
            actor = write_actor(session, request, wid, "edit")
            sha = request_digest("git-import", payload, workspace_id=wid, branch=name)
            prior = replay_event(session, wid, actor, payload.request_id, sha)
            if prior is not None:
                return prior
            branch = branch_or_404(session, wid, name)
            if branch.protected:
                raise HTTPException(403, "Git import requires an unprotected branch")
            require_head(branch, payload.expected_generation, payload.expected_head)
            if digest(payload.proof.model_dump(mode="json")) != payload.expected_proof_sha256:
                raise HTTPException(409, "Review the exact Git object proof")
            tree, _, provenance = _git_candidate(session, wid, payload.proof)
            old = branch.head_commit_id
            if tree == read_tree(session, wid, old):
                raise HTTPException(409, "No configuration tree change")
            # Bind external object identity to the immutable native commit. This
            # proves object consistency, not a remote host, signature or permission.
            message = (payload.message.strip() + "\nGit source " + provenance["object_format"]
                       + ":" + provenance["commit_sha"] + "\nGit blob " + provenance["blob_sha"]
                       + "\nGit proof " + payload.expected_proof_sha256)
            row = create_commit(session, wid, actor, message, tree, [old] if old else [])
            move_head(session, branch, row.id, payload.expected_generation, payload.expected_head)
            return add_event(session, branch, previous=old, kind="commit", actor=actor,
                             request_id=payload.request_id, request_sha=sha)

    @app.get(base + "/releases")
    def releases(wid: str, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            require_workspace(session, wid)
            rows = session.scalars(select(WorkspaceConfigReleaseRow).where(
                WorkspaceConfigReleaseRow.workspace_id == wid
            ).order_by(WorkspaceConfigReleaseRow.created_at.desc(), WorkspaceConfigReleaseRow.id).limit(65)).all()
            return {"items": [{"id": row.id, "tag": row.tag, "manifest_sha256": row.manifest_sha256,
                               "commit_id": row.commit_id} for row in rows[:64]], "truncated": len(rows) > 64}

    @app.get(base + "/releases/{rid}")
    def inspect(wid: str, rid: Identifier, response: Response):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            return _release_view(*_release(session, wid, rid))

    @app.post(base + "/releases", status_code=201)
    def release(wid: str, payload: ReleaseCreate, request: Request):
        with factory.begin() as session:
            actor = write_actor(session, request, wid, "review")
            sha = request_digest("release", payload, workspace_id=wid)
            prior = session.scalar(select(WorkspaceConfigReleaseRow).where(
                WorkspaceConfigReleaseRow.workspace_id == wid, WorkspaceConfigReleaseRow.request_id == payload.request_id))
            if prior:
                if prior.actor != actor or prior.request_sha256 != sha:
                    raise HTTPException(409, "Release request identity changed")
                return _release_view(*_release(session, wid, prior.id))
            main = branch_or_404(session, wid, "main")
            commit = get_commit(session, wid, payload.commit_id)
            if not main.protected or main.head_commit_id != commit.id or commit.commit_sha256 != payload.expected_commit_sha256:
                raise HTTPException(409, "Release requires exact current protected head")
            change = get_change(session, wid, payload.change_id)
            review = _review(session, request.app.state.security, change, commit)
            from agentic_company.m7_evaluation_pipeline import require_evaluation_ready
            require_evaluation_ready(session, request.app.state.security, change)
            if session.scalar(select(WorkspaceConfigReleaseRow.id).where(
                WorkspaceConfigReleaseRow.workspace_id == wid, WorkspaceConfigReleaseRow.tag == payload.tag)):
                raise HTTPException(409, "Release tag already exists")
            value = {"schema_version": 1, "workspace_id": wid, "tag": payload.tag, "commit_id": commit.id,
                     "commit_sha256": commit.commit_sha256, "change_id": payload.change_id,
                     "reviewer": review.reviewer, "review_authority": review.authority,
                     "tree": read_tree(session, wid, commit.id), "purpose": "validation_candidate"}
            row = WorkspaceConfigReleaseRow(id=str(uuid4()), workspace_id=wid, tag=payload.tag,
                commit_id=commit.id, change_id=payload.change_id, manifest_json=canonical_json(value).decode(),
                manifest_sha256=digest(value), actor=actor, request_id=payload.request_id, request_sha256=sha)
            session.add(row)
            session.flush()
            return _release_view(row, value)

    @app.get(base + "/channels/{channel}")
    def channel(wid: str, channel: Literal["sandbox", "staging"], response: Response):
        response.headers["Cache-Control"] = "no-store"
        with factory() as session:
            require_workspace(session, wid)
            row = _current_channel(session, wid, channel)
            return _event_view(row) if row else {"channel": channel, "generation": 0, "release_id": None,
                                                   "runtime_activated": False}

    @app.post(base + "/channels/{channel}", status_code=201)
    def select_channel(wid: str, channel: Literal["sandbox", "staging"], payload: ChannelSelect, request: Request):
        with factory.begin() as session:
            actor = write_actor(session, request, wid, "admin")
            sha = request_digest("channel-select", payload, workspace_id=wid, channel=channel)
            prior = session.scalar(select(WorkspaceConfigChannelEventRow).where(
                WorkspaceConfigChannelEventRow.workspace_id == wid, WorkspaceConfigChannelEventRow.request_id == payload.request_id))
            if prior:
                if prior.actor != actor or prior.request_sha256 != sha:
                    raise HTTPException(409, "Channel request identity changed")
                return _event_view(prior)
            current = _current_channel(session, wid, channel)
            generation = current.generation if current else 0
            if generation != payload.expected_generation:
                raise HTTPException(409, "Channel selection changed")
            row, _ = _release(session, wid, payload.release_id, request.app.state.security)
            if row.manifest_sha256 != payload.manifest_sha256:
                raise HTTPException(409, "Inspect exact release manifest")
            if current and current.release_id == row.id:
                raise HTTPException(409, "Release already selected")
            event = WorkspaceConfigChannelEventRow(id=str(uuid4()), workspace_id=wid, channel=channel,
                generation=generation + 1, release_id=row.id, actor=actor, request_id=payload.request_id, request_sha256=sha)
            session.add(event)
            session.flush()
            return _event_view(event)
