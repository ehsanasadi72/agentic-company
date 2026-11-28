"""Isolated local MVP executor: one exact, owner-approved file replacement.

This container has worktree access but NO Git credentials or model credentials.
It never runs repository code, shell, package managers, hooks, tests or deployment.
Verification is deliberately called byte-integrity evidence, not functional QA.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
from agentic_company.secrets import database_url as resolve_database_url
import stat
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import sessionmaker

from agentic_company.db import (
    GitWorktreeRow, MissionApprovalRow, MissionExecutionRow, MissionPatchDraftRow, MissionRow,
    RepositoryCheckoutRow, make_session_factory,
)
from agentic_company.git_workspace import worktree_location
from agentic_company.mission_delivery import validate_target

LOG = logging.getLogger(__name__)
LEASE_SECONDS = 90
MAX_ATTEMPTS = 2
MAX_INPUT_SIZE = 1048576


class EditFailure(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _read_exact(path: Path) -> tuple[bytes, int]:
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        try:
            metadata = os.fstat(descriptor)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > MAX_INPUT_SIZE:
                raise EditFailure("INVALID_TARGET_TYPE")
            with os.fdopen(descriptor, "rb", closefd=False) as handle:
                data = handle.read(MAX_INPUT_SIZE + 1)
            if len(data) > MAX_INPUT_SIZE:
                raise EditFailure("FILE_SIZE_LIMIT")
            return data, stat.S_IMODE(metadata.st_mode) & 0o777
        finally:
            os.close(descriptor)
    except FileNotFoundError:
        raise EditFailure("FILE_NOT_FOUND") from None
    except OSError:
        raise EditFailure("UNSAFE_TARGET") from None


def apply_approved_edit(root: Path, execution: MissionExecutionRow, source_id: str,
                        *, inspect_only: bool = False) -> dict:
    """No-create, no-traversal replacement bound to an existing managed worktree."""
    try:
        relative = validate_target(execution.file_path)
    except ValueError:
        raise EditFailure("UNSAFE_TARGET") from None
    root = root.resolve(strict=True)
    tree = worktree_location(root, execution.workspace_id, source_id, execution.worktree_id)
    if not tree.is_dir() or tree.is_symlink() or not tree.resolve().is_relative_to(root):
        raise EditFailure("WORKTREE_MISSING")
    target = tree
    for part in relative.split("/"):
        target = target / part
        if target.is_symlink():
            raise EditFailure("UNSAFE_TARGET")
    if not target.resolve().is_relative_to(tree.resolve()):
        raise EditFailure("UNSAFE_TARGET")
    replacement = execution.replacement.encode("utf-8")
    if len(replacement) > 65536 or sha256(replacement) != execution.replacement_sha256:
        raise EditFailure("REPLACEMENT_MISMATCH")

    original, mode = _read_exact(target)
    original_sha = sha256(original)
    if original_sha not in {execution.expected_sha256, execution.replacement_sha256}:
        raise EditFailure("PREIMAGE_MISMATCH")
    replayed = original_sha == execution.replacement_sha256
    if inspect_only and not replayed:
        return {"verification": "preimage_present", "before_sha256": original_sha}
    if not replayed:
        temporary: str | None = None
        try:
            fd, temporary = tempfile.mkstemp(prefix=".agentic-company-edit-", dir=target.parent)
            os.fchmod(fd, mode)
            with os.fdopen(fd, "wb") as dest:
                dest.write(replacement)
                dest.flush()
                os.fsync(dest.fileno())
            # Do not follow target symlinks, including a late symlink mutation.
            if target.is_symlink():
                raise EditFailure("UNSAFE_TARGET")
            existing, _ = _read_exact(target)
            if sha256(existing) != execution.expected_sha256:
                raise EditFailure("PREIMAGE_MISMATCH")
            os.replace(temporary, target)
            temporary = None
        finally:
            if temporary:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass

    actual, _ = _read_exact(target)
    if sha256(actual) != execution.replacement_sha256:
        raise EditFailure("POSTIMAGE_MISMATCH")
    return {
        "verification": "byte_integrity_only",
        "functional_tests": "not_run",
        "approval_sha256": execution.plan_sha256,
        "file_path": execution.file_path,
        "before_sha256": execution.expected_sha256,
        "after_sha256": execution.replacement_sha256,
        "recovered_prior_write": replayed,
        "worktree_id": execution.worktree_id,
        "review_required": True,
    }


def reconcile_interrupted(factory: sessionmaker, root: Path) -> bool:
    """Read one interrupted exact edit; never issue a replacement or retry.

    A matching postimage is evidence of bytes only, with unknown attribution.
    The parent Mission still needs independent human review.
    """
    with factory.begin() as session:
        row = session.scalar(select(MissionExecutionRow).where(
            MissionExecutionRow.state == "interrupted",
            MissionExecutionRow.error_code == "EXECUTION_INTERRUPTED",
        ).order_by(MissionExecutionRow.created_at, MissionExecutionRow.id)
         .with_for_update(skip_locked=True).limit(1))
        if row is None:
            return False
        mission = session.get(MissionRow, row.mission_id)
        approval = session.get(MissionApprovalRow, row.mission_id)
        worktree = session.get(GitWorktreeRow, row.worktree_id)
        checkout = session.get(RepositoryCheckoutRow, worktree.checkout_id) if worktree else None
        patch = session.scalar(select(MissionPatchDraftRow).where(
            MissionPatchDraftRow.mission_id == row.mission_id))
        valid = (mission is not None and mission.workspace_id == row.workspace_id and
            mission.state == "execution_interrupted" and approval is not None and
            approval.workspace_id == row.workspace_id and approval.plan_sha256 == row.plan_sha256 and
            worktree is not None and worktree.workspace_id == row.workspace_id and worktree.state == "ready" and
            checkout is not None and checkout.workspace_id == row.workspace_id and checkout.state == "ready" and
            (patch is None or (patch.state == "accepted" and patch.workspace_id == row.workspace_id and
                patch.worktree_id == row.worktree_id and patch.file_path == row.file_path and
                patch.plan_sha256 == row.plan_sha256 and patch.snapshot_sha256 == row.expected_sha256 and
                patch.replacement_sha256 == row.replacement_sha256 and patch.replacement is not None and
                sha256(patch.replacement.encode("utf-8")) == row.replacement_sha256)))
        if not valid:
            row.error_code = "EXECUTION_RECONCILE_AUTHORITY_CHANGED"
            return True
        try:
            evidence = apply_approved_edit(root, row, checkout.source_id, inspect_only=True)
        except EditFailure as exc:
            row.error_code = ("EXECUTION_POSTIMAGE_CONFLICT" if exc.code == "PREIMAGE_MISMATCH"
                              else "EXECUTION_READBACK_UNAVAILABLE")
            return True
        except Exception:
            row.error_code = "EXECUTION_READBACK_UNAVAILABLE"
            return True
        if evidence["verification"] == "preimage_present":
            row.error_code = "EXECUTION_PREIMAGE_PRESENT"
            return True
        evidence["reconciled_after_interrupt"] = True
        evidence["effect_attribution"] = "unknown"
        if patch is not None:
            evidence["proposal_id"] = patch.id
            evidence["proposal_sha256"] = patch.replacement_sha256
            evidence["provenance"] = "exact_patch_acceptance"
        row.state = "review_ready"
        row.error_code = None
        row.evidence_json = json.dumps(evidence, sort_keys=True)
        mission.state = "review_ready"
        return True


def recover_expired(factory: sessionmaker, *, now: datetime | None = None) -> int:
    now = now or utcnow()
    count = 0
    with factory.begin() as session:
        executions = session.scalars(
            select(MissionExecutionRow).where(
                MissionExecutionRow.state == "running",
                MissionExecutionRow.lease_until < now,
            ).with_for_update(skip_locked=True)
        ).all()
        for row in executions:
            count += 1
            row.state = "interrupted"
            row.error_code = "EXECUTION_INTERRUPTED"
            row.claim_token = None
            row.lease_until = None
            mission = session.get(MissionRow, row.mission_id)
            if mission and mission.state == "executing":
                mission.state = "execution_interrupted"
    return count


def apply_claimed_edit(factory: sessionmaker, root: Path, execution_id: str,
                       token: str, source_id: str) -> dict:
    """Hold the execution fence across the file effect and its readback.

    Recovery skips a locked attempt. A stale worker must not write after its
    claim was interrupted, even when it still holds an in-memory copy.
    """
    with factory.begin() as session:
        row = session.scalar(select(MissionExecutionRow).where(
            MissionExecutionRow.id == execution_id).with_for_update())
        if (row is None or row.state != "running" or row.claim_token != token or
                row.lease_until is None):
            raise EditFailure("EXECUTION_LEASE_LOST")
        lease_until = row.lease_until
        if lease_until.tzinfo is None:
            lease_until = lease_until.replace(tzinfo=timezone.utc)
        if lease_until < utcnow():
            raise EditFailure("EXECUTION_LEASE_LOST")
        patch = session.scalar(select(MissionPatchDraftRow).where(
            MissionPatchDraftRow.mission_id == row.mission_id))
        evidence = apply_approved_edit(root, row, source_id)
        if patch is not None:
            evidence["proposal_id"] = patch.id
            evidence["proposal_sha256"] = patch.replacement_sha256
            evidence["provenance"] = "exact_patch_acceptance"
        return evidence


def claim(factory: sessionmaker, *, now: datetime | None = None):
    now = now or utcnow()
    with factory.begin() as session:
        execution_id = session.scalar(
            select(MissionExecutionRow.id)
            .where(MissionExecutionRow.state == "queued")
            .order_by(MissionExecutionRow.created_at, MissionExecutionRow.id).limit(1)
        )
        if execution_id is None:
            return None
        token = str(uuid4())
        changed = session.execute(
            update(MissionExecutionRow)
            .where(MissionExecutionRow.id == execution_id, MissionExecutionRow.state == "queued",
                   MissionExecutionRow.attempts < MAX_ATTEMPTS)
            .values(state="running", claim_token=token,
                    attempts=MissionExecutionRow.attempts + 1,
                    lease_until=now + timedelta(seconds=LEASE_SECONDS))
        )
        if changed.rowcount != 1:
            return None
        row = session.get(MissionExecutionRow, execution_id)
        mission = session.get(MissionRow, row.mission_id)
        approval = session.get(MissionApprovalRow, row.mission_id)
        worktree = session.get(GitWorktreeRow, row.worktree_id)
        checkout = session.get(RepositoryCheckoutRow, worktree.checkout_id) if worktree else None
        patch = session.scalar(select(MissionPatchDraftRow).where(
            MissionPatchDraftRow.mission_id == row.mission_id,
        ))
        patch_authorized = patch is None or (
            patch.state == "accepted" and patch.workspace_id == row.workspace_id and
            patch.worktree_id == row.worktree_id and patch.file_path == row.file_path and
            patch.plan_sha256 == row.plan_sha256 and
            patch.snapshot_sha256 == row.expected_sha256 and
            patch.replacement_sha256 == row.replacement_sha256 and
            patch.replacement is not None and
            sha256(patch.replacement.encode("utf-8")) == row.replacement_sha256
        )
        if (not patch_authorized or not mission or mission.state not in {"approved", "execution_queued"} or
                not approval or approval.plan_sha256 != row.plan_sha256 or
                not worktree or worktree.state != "ready" or
                not checkout or checkout.state != "ready" or
                any(x.workspace_id != row.workspace_id for x in (mission, approval, worktree, checkout))):
            row.state = "invalid"
            row.claim_token = None
            row.lease_until = None
            row.error_code = "EXECUTION_AUTHORITY_INVALID"
            return None
        mission.state = "executing"
        return execution_id, token, checkout.source_id


def finish(factory: sessionmaker, execution_id: str, token: str, *,
           evidence: dict | None, error: str | None = None,
           now: datetime | None = None) -> bool:
    now = now or utcnow()
    with factory.begin() as session:
        updated = session.execute(
            update(MissionExecutionRow)
            .where(MissionExecutionRow.id == execution_id, MissionExecutionRow.state == "running",
                   MissionExecutionRow.claim_token == token,
                   MissionExecutionRow.lease_until >= now)
            .values(state="review_ready" if evidence else "failed", claim_token=None,
                    lease_until=None, error_code=error)
        )
        if updated.rowcount != 1:
            return False
        row = session.get(MissionExecutionRow, execution_id)
        mission = session.get(MissionRow, row.mission_id)
        if not mission or mission.state != "executing":
            session.rollback()
            return False
        row.evidence_json = json.dumps(evidence, sort_keys=True) if evidence else None
        mission.state = "review_ready" if evidence else "execution_failed"
        return True


def process_one(factory: sessionmaker, root: Path) -> bool:
    recover_expired(factory)
    if reconcile_interrupted(factory, root):
        return True
    item = claim(factory)
    if item is None:
        return False
    execution_id, token, source_id = item
    try:
        evidence = apply_claimed_edit(factory, root, execution_id, token, source_id)
        if not finish(factory, execution_id, token, evidence=evidence):
            LOG.warning("Discarded stale execution result for %s", execution_id)
    except EditFailure as exc:
        finish(factory, execution_id, token, evidence=None, error=exc.code)
    except Exception:
        # Never store exception details (they may contain repository content).
        LOG.exception("Execution failed; details not stored in business state")
        finish(factory, execution_id, token, evidence=None, error="EXECUTION_FAILED")
    return True


from agentic_company.worker_observation import observed_worker


@observed_worker('executor', None)
def main() -> None:
    from agentic_company.external_operation_worker import process_one as process_external_operation

    logging.basicConfig(level=logging.INFO)
    url = resolve_database_url()
    root = Path(os.environ.get("AGENTIC_COMPANY_WORKSPACE_ROOT", "/var/lib/agentic_company"))
    engine, factory = make_session_factory(url, expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
    try:
        LOG.info("Agentic Company bounded executor ready")
        security_mode = os.getenv("AGENTIC_COMPANY_SECURITY_MODE", "local")
        if security_mode not in {"local", "oidc"}:
            raise RuntimeError("Executor security mode is invalid")
        while True:
            local_work = process_one(factory, root)
            external_work = process_external_operation(factory, secured=security_mode == "oidc")
            if not local_work and not external_work:
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
