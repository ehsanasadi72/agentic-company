"""Offline integrity inspection of a restored PostgreSQL database.

Run with writers stopped and an explicitly configured read-only DB credential.
This command never activates a release, repairs rows, grants access or exposes
artifact content, endpoints, credentials or identity identifiers.
"""
from __future__ import annotations

import argparse
import hashlib
import json

from sqlalchemy import create_engine, func, inspect, select, text
from sqlalchemy.orm import Session

from agentic_company.config_repository import get_commit, read_tree
from agentic_company.config_releases import _release
from agentic_company.db import ManagedArtifactRow, ModelConnectionRow, SkillRevisionRow
from agentic_company.managed_identity_models import ManagedMembershipRow
from agentic_company.model_connections import cipher, read_bound_envelope
from agentic_company.migration_check import verify_critical_scope_constraints
from agentic_company.registry_skill_api import _parse_package
from agentic_company.registry_skill_models import RegistrySkillImportRow, RegistrySkillPackageRow
from agentic_company.secrets import database_url
from agentic_company.service_identity_models import ServiceGrantRow
from agentic_company.signed_skill_packages import require_trust
from agentic_company.skills_api import revision_integrity
from agentic_company.version_control_models import (
    WorkspaceConfigBranchRow, WorkspaceConfigChannelEventRow, WorkspaceConfigCommitRow,
    WorkspaceConfigRefEventRow, WorkspaceConfigReleaseRow,
)

MAX_ROWS = 100000


def verify_restored(engine, expected_revision: str, *, row_limit: int = MAX_ROWS) -> dict:
    if engine.dialect.name != "postgresql":
        raise RuntimeError("Restore integrity inspection requires PostgreSQL")
    if not 1 <= row_limit <= MAX_ROWS:
        raise ValueError("Invalid inspection row limit")
    checks = {}

    with Session(engine, autoflush=False) as session, session.begin():
        session.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY"))
        session.execute(text("SET LOCAL statement_timeout = '60s'"))
        actual = set(session.scalars(text("SELECT version_num FROM alembic_version")))
        checks["revision"] = {"pass": actual == {expected_revision}}
        if actual != {expected_revision}:
            return {"format": 1, "status": "BLOCKED", "checks": checks,
                    "live_identity_review_required": True}

        checks["critical_schema"] = {"pass": True, "constraints_checked":
                                     verify_critical_scope_constraints(session.connection())}

        def scan(name, model, validate):
            count = session.scalar(select(func.count()).select_from(model))
            if count > row_limit:
                checks[name] = {"pass": False, "rows": count, "error": "ROW_LIMIT_EXCEEDED"}
                return
            failures = 0
            for row in session.scalars(select(model).execution_options(yield_per=32)):
                try:
                    validate(row)
                except Exception:
                    failures += 1
            checks[name] = {"pass": failures == 0, "rows": count, "failures": failures}

        def ensure(ok):
            if not ok:
                raise ValueError("Integrity mismatch")

        def commit(row):
            get_commit(session, row.workspace_id, row.id)
            read_tree(session, row.workspace_id, row.id)
            for parent in (row.parent_id, row.merge_parent_id):
                if parent is not None:
                    ensure(parent != row.id)
                    get_commit(session, row.workspace_id, parent)

        def branch(row):
            if row.head_commit_id is not None:
                get_commit(session, row.workspace_id, row.head_commit_id)
            events = select(WorkspaceConfigRefEventRow).where(
                WorkspaceConfigRefEventRow.workspace_id == row.workspace_id,
                WorkspaceConfigRefEventRow.branch_name == row.name,
            ).order_by(WorkspaceConfigRefEventRow.generation.desc())
            event = session.scalar(events.limit(1))
            ensure(event is not None and event.generation == row.generation
                   and event.head_commit_id == row.head_commit_id)

        def channel(row):
            _release(session, row.workspace_id, row.release_id)

        def artifact(row):
            ensure(len(row.content) == row.size_bytes
                   and hashlib.sha256(row.content).hexdigest() == row.sha256)

        def package(row):
            ensure(len(row.archive) == row.size_bytes
                   and hashlib.sha256(row.archive).hexdigest() == row.archive_sha256)
            _parse_package(row.archive, row.package_format, row.manifest_sha256)
            ensure((row.signer_key_id is None) == (row.detached_signature is None))

        def imported(row):
            pkg = session.get(RegistrySkillPackageRow, row.package_id)
            revision = session.get(SkillRevisionRow, row.revision_id)
            ensure(pkg is not None and pkg.workspace_id == row.workspace_id
                   and pkg.archive_sha256 == row.archive_sha256
                   and pkg.manifest_sha256 == row.manifest_sha256
                   and revision is not None and revision.workspace_id == row.workspace_id
                   and revision.slug == row.slug and revision.version == row.revision_version
                   and revision.content_sha256 == row.native_sha256 and revision_integrity(revision))

        scan("commits", WorkspaceConfigCommitRow, commit)
        scan("branches", WorkspaceConfigBranchRow, branch)
        scan("releases", WorkspaceConfigReleaseRow,
             lambda row: _release(session, row.workspace_id, row.id))
        scan("channels", WorkspaceConfigChannelEventRow, channel)
        scan("artifacts", ManagedArtifactRow, artifact)
        scan("skills", SkillRevisionRow, lambda row: ensure(revision_integrity(row)))
        scan("packages", RegistrySkillPackageRow, package)
        scan("imports", RegistrySkillImportRow, imported)
        scan("current_package_trust", RegistrySkillPackageRow,
             lambda row: require_trust(row.workspace_id, row.package_format,
                                       row.archive_sha256, row.manifest_sha256,
                                       row.signer_key_id, row.detached_signature))
        scan("provider_envelopes", ModelConnectionRow,
             lambda row: read_bound_envelope(cipher(), row))

        # Restored authorization must not be mistaken for live authority.
        for table in ("security_sessions", "security_login_flows", "mcp_review_app_sessions"):
            if table not in inspect(session.connection()).get_table_names():
                checks[table] = {"pass": False, "error": "TABLE_UNAVAILABLE"}
            else:
                count = session.scalar(text("SELECT count(*) FROM " + table))
                checks[table] = {"pass": count == 0, "rows": count}
        grants = session.scalar(select(func.count()).select_from(ServiceGrantRow)
                                .where(ServiceGrantRow.enabled.is_(True)))
        leases = session.scalar(select(func.count()).select_from(ManagedMembershipRow))
        checks["restored_service_grants"] = {"pass": grants == 0, "rows": grants}
        checks["restored_managed_leases"] = {"pass": leases == 0, "rows": leases}
        pending_invites = session.scalar(text(
            "SELECT count(*) FROM security_workspace_invitations "
            "WHERE accepted_at IS NULL AND revoked_at IS NULL"
        ))
        checks["restored_pending_invitations"] = {"pass": pending_invites == 0, "rows": pending_invites}

    return {"format": 1, "status": "PASS" if all(x["pass"] for x in checks.values()) else "BLOCKED",
            "checks": checks, "live_identity_review_required": True,
            "release_activation_authorized": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-db-revision", required=True)
    parser.add_argument("--row-limit", type=int, default=MAX_ROWS)
    args = parser.parse_args()
    engine = None
    try:
        engine = create_engine(database_url(), pool_pre_ping=True, hide_parameters=True)
        result = verify_restored(engine, args.expected_db_revision, row_limit=args.row_limit)
        print(json.dumps(result, sort_keys=True))
        return 0 if result["status"] == "PASS" else 2
    except Exception:
        print(json.dumps({"format": 1, "status": "BLOCKED", "error": "INSPECTION_UNAVAILABLE"}))
        return 2
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
