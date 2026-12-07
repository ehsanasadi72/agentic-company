"""Resolve exact eligible Mission contract inputs before approval or native admission.

The contract is shared work, not a capability grant. Only current, verified
local source types with a defined revision/digest contract are accepted.
Unresolved repository and decision references remain draft-only until their
own provenance contract is defined. Never fetch network or host content.
"""
from __future__ import annotations

import hashlib
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select

from agentic_company.db import (
    ActiveSkillRow, KnowledgeRevisionRow, KnowledgeSourceRow, ManagedArtifactRow,
    SkillRevisionRow, WorkspaceRow,
)


def _unavailable():
    return HTTPException(409, "Declared Mission input is unavailable or its exact revision changed")


def _identifier(value):
    try:
        if str(UUID(value)) != value:
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise _unavailable() from None
    return value


def _positive_revision(value):
    if not value.isascii() or not value.isdigit() or len(value) > 10:
        raise _unavailable()
    number = int(value)
    if not 1 <= number <= 2_147_483_647 or str(number) != value:
        raise _unavailable()
    return number


def _visible(row, actor, allow_private):
    # A shared Mission contract must not publish identifiers or digests of
    # another principal's private source. Local is a single-operator profile.
    return row.visibility == "workspace" or (
        allow_private and actor == "local-operator" and row.owner_principal_id == actor
        and row.visibility == "private"
    )


def _artifact(session, wid, artifact_id, actor, allow_private):
    from agentic_company.managed_artifacts import verified_content
    from agentic_company.mission_delivery_models import MissionDocumentOutputRow
    from agentic_company.mission_documents import _project_ids, authorize_document_artifact
    from agentic_company.project_scope import visible_project_scope

    row = session.scalar(select(ManagedArtifactRow).where(
        ManagedArtifactRow.workspace_id == wid, ManagedArtifactRow.id == _identifier(artifact_id),
    ).with_for_update().execution_options(populate_existing=True))
    if not row or row.status != "active" or not _visible(row, actor, allow_private):
        raise _unavailable()
    # Contract metadata is workspace-shared. Do not copy a narrower Project
    # document reference into it merely because the reviewer can read it.
    documents = session.scalars(select(MissionDocumentOutputRow).where(
        MissionDocumentOutputRow.workspace_id == wid, MissionDocumentOutputRow.artifact_id == row.id,
    )).all()
    if any(_project_ids(session, output) or
           visible_project_scope(session, wid, output.conversation_id) is not None
           for output in documents):
        raise _unavailable()
    authorize_document_artifact(session, row, actor)
    verified_content(row)
    return row


def _knowledge(session, wid, ref, actor, allow_private):
    source_id = _identifier(ref.object_id)
    number = _positive_revision(ref.revision)
    # Artifact revocation locks the backing artifact before its sources.
    # Discover the immutable revision, lock its artifact, then lock and
    # re-read the source pointer in the same order.
    query = select(KnowledgeRevisionRow).where(
        KnowledgeRevisionRow.workspace_id == wid, KnowledgeRevisionRow.source_id == source_id,
        KnowledgeRevisionRow.revision == number,
    ).execution_options(populate_existing=True)
    revision = session.scalar(query)
    if revision is None:
        raise _unavailable()
    artifact_id = revision.artifact_id
    if artifact_id is not None:
        _artifact(session, wid, artifact_id, actor, allow_private)
    source = session.scalar(select(KnowledgeSourceRow).where(
        KnowledgeSourceRow.workspace_id == wid, KnowledgeSourceRow.id == source_id,
    ).with_for_update().execution_options(populate_existing=True))
    revision = session.scalar(query)
    if (not source or not revision or source.status != "active" or
            not _visible(source, actor, allow_private) or source.current_revision != number or
            revision.artifact_id != artifact_id or revision.content_sha256 != ref.sha256 or
            not isinstance(revision.content, str) or not 1 <= len(revision.content) <= 60000 or
            "\x00" in revision.content or hashlib.sha256(revision.content.encode("utf-8")).hexdigest() != ref.sha256):
        raise _unavailable()


def _skill(session, wid, ref):
    from agentic_company.skills_api import SLUG, revision_integrity

    if not SLUG.fullmatch(ref.object_id):
        raise _unavailable()
    pointer = session.scalar(select(ActiveSkillRow).where(
        ActiveSkillRow.workspace_id == wid, ActiveSkillRow.slug == ref.object_id,
    ).with_for_update().execution_options(populate_existing=True))
    if pointer is None or pointer.revision_id is None:
        raise _unavailable()
    row = session.scalar(select(SkillRevisionRow).where(
        SkillRevisionRow.workspace_id == wid, SkillRevisionRow.slug == ref.object_id,
        SkillRevisionRow.id == pointer.revision_id,
    ).with_for_update().execution_options(populate_existing=True))
    if (not row or ref.revision not in {str(row.version), row.id} or
            row.evaluation_state != "schema_valid" or row.content_sha256 != ref.sha256 or
            not revision_integrity(row)):
        raise _unavailable()


def require_contract_sources(session, wid, mission, contract, actor, *, allow_private=False):
    """Validate all declared references while approval/admission is transactional.

    Missing, stale, corrupt, inaccessible or unsupported inputs fail closed.
    Do not return any private source content or infer execution permission.
    """
    workspace = session.get(WorkspaceRow, wid, populate_existing=True)
    if (not workspace or workspace.archived_at is not None or mission.workspace_id != wid or
            mission.state not in {"approved", "review_ready", "reviewed"}):
        raise HTTPException(409, "Current approved Mission required")
    # Keep a deterministic order across references. Artifact locks are also
    # taken before backing Knowledge source locks.
    order = {"artifact": 0, "knowledge": 1, "skill": 2, "repository": 3, "decision": 4}
    for ref in sorted(contract.source_refs, key=lambda item: (order[item.kind], item.object_id, item.revision)):
        try:
            if ref.kind == "artifact":
                if ref.revision != "1":
                    raise _unavailable()
                artifact = _artifact(session, wid, ref.object_id, actor, allow_private)
                if artifact.sha256 != ref.sha256:
                    raise _unavailable()
            elif ref.kind == "knowledge":
                _knowledge(session, wid, ref, actor, allow_private)
            elif ref.kind == "skill":
                _skill(session, wid, ref)
            else:
                raise HTTPException(409, "Declared input kind requires a supported exact provenance resolver")
        except HTTPException as error:
            if error.detail == "Declared input kind requires a supported exact provenance resolver":
                raise
            raise _unavailable() from None
        except (ValueError, TypeError, AttributeError, UnicodeError):
            raise _unavailable() from None
