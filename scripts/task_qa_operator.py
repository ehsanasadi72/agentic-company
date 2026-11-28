"""Privileged, opt-in Functional QA operator on a dedicated Docker-capable host.

Run outside user projects on a single-tenant QA host. Do NOT mount Docker
socket into the public API or the untrusted test sandbox. No model or Git
credentials are needed; the attestation key stays only in this parent process.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
from agentic_company.secrets import database_url as resolve_database_url
import re
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps" / "api"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from agentic_company.db import (
    GitWorktreeRow, RepositoryCheckoutRow, TaskDeliveryRow, make_session_factory,
)
from agentic_company.git_workspace import worktree_location
from agentic_company.mission_tasks import lock_task_graph
from agentic_company.task_qa_bridge import trusted_task_inputs
from agentic_company.task_qa_flow import (
    TaskQAJobRow, claim_task_qa, job_summary, submit_task_qa_receipt,
)
from agentic_company.task_qa_gate import _canonical
from agentic_company.task_qa_registry import TaskQARecipeRow, recipe_manifest
from agentic_company.secrets import read_secret
from functional_qa_sandbox import run as run_sandbox
from functional_qa_sandbox import MAX_SINGLE_FILE, MAX_TOTAL_BYTES, checked_relative, snapshot

SHA_RE = re.compile(r"^[a-f0-9]{64}$")


class OperatorBlocked(ValueError):
    pass


def _dumps(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _source_tree(session, root: Path, wid: str, worktree_id: str) -> Path:
    wt = session.get(GitWorktreeRow, worktree_id)
    checkout = session.get(RepositoryCheckoutRow, wt.checkout_id) if wt else None
    if (not wt or wt.workspace_id != wid or wt.state != "ready" or not checkout
            or checkout.workspace_id != wid or checkout.state != "ready"):
        raise OperatorBlocked("QA_WORKTREE_NOT_READY")
    root = root.resolve(strict=True)
    tree = worktree_location(root, wid, checkout.source_id, worktree_id)
    if tree.is_symlink() or not tree.is_dir() or not tree.resolve().is_relative_to(root):
        raise OperatorBlocked("QA_WORKTREE_UNSAFE")
    return tree


def _validated_manifest(manifest: dict, expected, *, artifact_path: str | None = None) -> None:
    if not isinstance(manifest, dict):
        raise OperatorBlocked("QA_MANIFEST_INVALID")
    if any(manifest.get(k) != getattr(expected, k) for k in (
        "execution_id", "mission_id", "workspace_id",
    )) or manifest.get("artifact") is None:
        raise OperatorBlocked("QA_MANIFEST_IDENTITY_MISMATCH")
    if not isinstance(manifest.get("files"), list):
        raise OperatorBlocked("QA_MANIFEST_INVALID")
    if artifact_path is not None and manifest["artifact"] != artifact_path:
        raise OperatorBlocked("QA_MANIFEST_SOURCE_PATH_CHANGED")
    matched = [entry for entry in manifest["files"]
               if isinstance(entry, dict) and entry.get("path") == manifest["artifact"]]
    if len(matched) != 1 or matched[0].get("sha256") != expected.source_sha256:
        raise OperatorBlocked("QA_MANIFEST_SOURCE_CHANGED")


def _snapshot_hash(tree: Path, manifest: dict) -> str:
    with tempfile.TemporaryDirectory(prefix="agentic-company-qa-operator-") as directory:
        staging = Path(directory) / "snapshot"
        staging.mkdir(mode=0o755)
        return snapshot(tree, manifest, staging)


def _archive_snapshot(tree: Path, manifest: dict) -> tuple[str, int, bytes]:
    with tempfile.TemporaryDirectory(prefix="agentic-company-qa-artifact-") as directory:
        staging = Path(directory) / "snapshot"
        staging.mkdir()
        digest = snapshot(tree, manifest, staging)
        files = {entry["path"]: (staging / entry["path"]).read_bytes() for entry in manifest["files"]}
        archive = _dumps({path: base64.b64encode(data).decode("ascii") for path, data in files.items()})
        return digest, sum(map(len, files.values())), archive


def _restore_snapshot(pin: TaskQARecipeRow, manifest: dict, tree: Path) -> None:
    archive = pin.artifact_archive
    if not archive or len(archive) > 2 * MAX_TOTAL_BYTES:
        raise OperatorBlocked("QA_ARCHIVE_INVALID")
    try:
        files = json.loads(archive)
        expected = {entry["path"]: entry["sha256"] for entry in manifest["files"]}
        if not isinstance(files, dict) or files.keys() != expected.keys():
            raise ValueError
        size = 0
        for path, encoded in files.items():
            target = tree.joinpath(*checked_relative(path))
            data = base64.b64decode(encoded, validate=True)
            size += len(data)
            if len(data) > MAX_SINGLE_FILE or size > MAX_TOTAL_BYTES or _sha(data) != expected[path]:
                raise ValueError
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        if size != pin.artifact_size_bytes:
            raise ValueError
    except (ValueError, TypeError):
        raise OperatorBlocked("QA_ARCHIVE_INVALID") from None


def _image_digest(image_name: str) -> str:
    if image_name != "agentic-company-qa-python:local":
        raise OperatorBlocked("QA_IMAGE_NOT_ALLOWLISTED")
    result = subprocess.run(
        ["docker", "image", "inspect", "--format", "{{.Id}}", image_name],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10, check=False,
    )
    value = result.stdout.strip()
    if result.returncode or not value.startswith("sha256:") or not SHA_RE.fullmatch(value[7:]):
        raise OperatorBlocked("QA_PINNED_IMAGE_MISSING")
    return value


def pin_recipe(factory, root: Path, *, wid: str, mid: str, tid: str,
               manifest: dict, image: str) -> dict:
    """Only the DB-privileged operator can provision a Recipe, never an API."""
    with factory.begin() as session:
        lock_task_graph(session, mid)
        authority = trusted_task_inputs(session, wid, mid, tid)
        expected = authority.expected
        _validated_manifest(manifest, expected, artifact_path=authority.artifact_path)
        tree = _source_tree(session, root, wid, expected.worktree_id)
        snapshot_sha, size, archive = _archive_snapshot(tree, manifest)
        if not size:
            raise OperatorBlocked("QA_ARCHIVE_EMPTY")
        image_id = _image_digest(image)
        test_files = [entry for entry in manifest["files"]
                      if isinstance(entry, dict) and str(entry.get("path", "")).startswith("tests/")]
        if not test_files:
            raise OperatorBlocked("QA_TEST_FILES_REQUIRED")
        fields = {
            "task_id": tid, "execution_id": expected.execution_id,
            "test_revision_sha256": _sha(_dumps(test_files)),
            "recipe_sha256": _sha(_dumps(manifest)),
            "snapshot_sha256": snapshot_sha,
            "sandbox_image_id": image_id,
            "manifest_json": _dumps(manifest).decode(),
        }
        existing = session.get(TaskQARecipeRow, (tid, expected.execution_id))
        if existing:
            if any(getattr(existing, k) != v for k, v in fields.items()):
                raise OperatorBlocked("QA_OPERATOR_PIN_IMMUTABLE")
            if existing.artifact_size_bytes is None:
                existing.artifact_archive = archive
                existing.artifact_size_bytes = size
                return {"task_id": tid, "execution_id": expected.execution_id, "state": "archived"}
            if existing.artifact_archive != archive or existing.artifact_size_bytes != size:
                raise OperatorBlocked("QA_ARCHIVE_INVALID")
            return {"task_id": tid, "execution_id": expected.execution_id, "state": "already_pinned"}
        session.add(TaskQARecipeRow(**fields, artifact_size_bytes=size, artifact_archive=archive))
        return {"task_id": tid, "execution_id": expected.execution_id, "state": "pinned"}


def _attested_receipt(job: TaskQAJobRow, report: dict, *, key_id: str, key: bytes) -> dict:
    if report.get("status") == "passed":
        status = "passed"
    else:
        status = "failed"
    receipt = {
        "schema_version": 1,
        **{name: getattr(job, name) for name in (
            "workspace_id", "mission_id", "task_id", "execution_id",
            "worktree_id", "plan_sha256", "source_sha256",
            "static_qa_evidence_sha256", "test_revision_sha256", "recipe_sha256",
            "snapshot_sha256", "sandbox_image_id", "owner_agent_id",
            "owner_profile_version",
        )},
        "run_id": "qa-" + uuid.uuid4().hex,
        "runner_kind": "trusted_isolated",
        "network_policy": "none",
        "credential_policy": "none",
        "read_only_root": True,
        "status": status,
        "exit_code": int(report.get("exit_code", 125)) if status == "passed" or report.get("status") == "failed" else 125,
        "tests_collected": int(report.get("tests_collected", 0)),
        "tests_passed": int(report.get("tests_passed", 0)),
        "tests_failed": int(report.get("tests_failed", 0)),
        "tests_skipped": int(report.get("tests_skipped", 0)),
        "result_sha256": report.get("result_sha256") or _sha(_dumps(report)),
    }
    # A blocked runner does not assert any test result even if partial output exists.
    if report.get("status") == "blocked":
        receipt.update(tests_collected=0, tests_passed=0, tests_failed=0, tests_skipped=0)
    receipt["attestation"] = {
        "key_id": key_id, "signature": hmac.new(key, _canonical(receipt), hashlib.sha256).hexdigest(),
    }
    return receipt


def run_one(factory, root: Path, *, key_id: str, key: bytes,
            runner_id: str, image_name: str = "agentic-company-qa-python:local", require_gvisor: bool = False) -> dict | None:
    if not key_id or len(key) < 32 or not re.fullmatch(r"[A-Za-z0-9._-]{5,80}", key_id):
        raise OperatorBlocked("QA_SIGNING_CONFIGURATION_INVALID")
    if image_name != "agentic-company-qa-python:local":
        raise OperatorBlocked("QA_IMAGE_NOT_ALLOWLISTED")
    with factory.begin() as session:
        lease = claim_task_qa(session, runner_id=runner_id)
    if lease is None:
        return None
    with factory() as session:
        job = session.get(TaskQAJobRow, lease.job_id)
        pin = session.get(TaskQARecipeRow, (job.task_id, job.execution_id))
        if pin is None or not pin.manifest_json:
            raise OperatorBlocked("QA_OPERATOR_MANIFEST_MISSING")
        if any(getattr(pin, name) != getattr(job, name) for name in (
            "recipe_sha256", "snapshot_sha256", "test_revision_sha256", "sandbox_image_id",
        )):
            raise OperatorBlocked("QA_RECIPE_PIN_CHANGED")
        authority = trusted_task_inputs(session, job.workspace_id, job.mission_id, job.task_id)
        expected = authority.expected
        if job.execution_id != expected.execution_id:
            raise OperatorBlocked("QA_EXECUTION_STALE")
        manifest = recipe_manifest(pin)
        _validated_manifest(manifest, expected, artifact_path=authority.artifact_path)
        tree = _source_tree(session, root, job.workspace_id, job.worktree_id)
        snapshot_before = _snapshot_hash(tree, manifest)
        if snapshot_before != job.snapshot_sha256:
            raise OperatorBlocked("QA_PRE_EXECUTION_SNAPSHOT_CHANGED")
        with tempfile.TemporaryDirectory(prefix="agentic-company-qa-restore-") as directory:
            run_tree = tree
            if pin.artifact_size_bytes is not None:
                run_tree = Path(directory)
                _restore_snapshot(pin, manifest, run_tree)
            report = run_sandbox(manifest, run_tree, image=job.sandbox_image_id, capture_counts=True,
                                 require_gvisor=require_gvisor)
        if report.get("status") in ("passed", "failed"):
            if (report.get("snapshot_sha256") != job.snapshot_sha256 or
                    report.get("sandbox_image_id") != job.sandbox_image_id):
                raise OperatorBlocked("QA_SANDBOX_REVISION_CHANGED")
        if _snapshot_hash(tree, manifest) != job.snapshot_sha256:
            raise OperatorBlocked("QA_POST_EXECUTION_SNAPSHOT_CHANGED")
        receipt = _attested_receipt(job, report, key_id=key_id, key=key)
    with factory.begin() as session:
        fresh = trusted_task_inputs(session, job.workspace_id, job.mission_id, job.task_id)
        completed = submit_task_qa_receipt(
            session, job_id=lease.job_id, runner_id=lease.runner_id,
            lease_token=lease.lease_token, authority=fresh, receipt=receipt,
            signing_keys={key_id: key},
        )
        return job_summary(completed)


def main() -> int:
    parser = argparse.ArgumentParser(description="Agentic Company trusted QA operator (no public API)")
    parser.add_argument("action", choices=["pin", "run-once"])
    parser.add_argument("--confirm", action="store_true", required=True)
    parser.add_argument("--root", type=Path, default=Path(os.environ.get("AGENTIC_COMPANY_WORKSPACE_ROOT", "/var/lib/agentic_company")))
    parser.add_argument("--workspace-id")
    parser.add_argument("--mission-id")
    parser.add_argument("--task-id")
    parser.add_argument("--manifest", type=Path)
    parser.add_argument("--image", default="agentic-company-qa-python:local")
    parser.add_argument("--require-gvisor", action="store_true", help="Require the operator-managed runsc runtime for run-once")
    args = parser.parse_args()
    if not args.confirm:
        parser.error("Explicit --confirm required")
    if args.require_gvisor and args.action != "run-once":
        parser.error("--require-gvisor applies to run-once")
    db_url = resolve_database_url("")
    if not db_url.startswith("postgresql"):
        parser.error("Operator requires explicit PostgreSQL DATABASE_URL")
    engine, factory = make_session_factory(db_url)
    try:
        if args.action == "pin":
            if not all((args.workspace_id, args.mission_id, args.task_id, args.manifest)):
                parser.error("pin requires --workspace-id --mission-id --task-id --manifest")
            payload = json.loads(args.manifest.read_text())
            result = pin_recipe(factory, args.root, wid=args.workspace_id, mid=args.mission_id,
                                tid=args.task_id, manifest=payload, image=args.image)
        else:
            raw_key = read_secret("AGENTIC_COMPANY_QA_SIGNING_KEY_HEX") or ""
            try:
                key = bytes.fromhex(raw_key)
            except ValueError:
                parser.error("QA signing key must be operator-provisioned hex")
            result = run_one(factory, args.root, key_id=os.environ.get("AGENTIC_COMPANY_QA_SIGNING_KEY_ID", ""),
                             key=key, runner_id="trusted-operator-" + uuid.uuid4().hex[:12],
                             image_name=args.image, require_gvisor=args.require_gvisor)
        print(json.dumps(result or {"state": "no_queued_job"}, sort_keys=True))
        return 0
    except (OperatorBlocked, ValueError) as exc:
        print("QA operator blocked: " + (exc.args[0] if isinstance(exc, OperatorBlocked) else "QA_INVALID_INPUT"), file=sys.stderr)
        return 2
    finally:
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
