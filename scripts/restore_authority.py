"""Host-side restore authority fences for the supported Compose operator path.

No runtime credentials are printed, and no historical review, membership,
effect receipt or budget reservation is rewritten by the automated restore.
The marker is an operator workflow fence, not protection against a host
administrator bypassing the supported deployment command.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat

REVISION = re.compile(r"[A-Za-z0-9_]{1,64}\Z")
DIGEST = re.compile(r"[0-9a-f]{64}\Z")
# These are fixed SQL identifiers from the repository schema, never inputs.
# A matching older backup can lack a later table; the introduction revision
# distinguishes that case from a missing table in a newer schema.
TABLES = {
    "security_sessions": (0, "DELETE FROM public.security_sessions"),
    "security_login_flows": (0, "DELETE FROM public.security_login_flows"),
    "security_workspace_invitations": (
        105, "UPDATE public.security_workspace_invitations "
        "SET revoked_at = floor(extract(epoch FROM clock_timestamp()))::bigint "
        "WHERE accepted_at IS NULL AND revoked_at IS NULL"
    ),
    "identity_managed_memberships": (115, "DELETE FROM public.identity_managed_memberships"),
    "identity_service_grants": (
        116, "UPDATE public.identity_service_grants SET enabled = false, version = version + 1 WHERE enabled"
    ),
    "mcp_review_app_sessions": (131, "DELETE FROM public.mcp_review_app_sessions"),
}


def revision_number(revision):
    if not isinstance(revision, str) or not REVISION.fullmatch(revision):
        raise ValueError("Invalid backup schema revision")
    match = re.match(r"^(\d{4})_", revision)
    return int(match.group(1)) if match else None


def restore_authority_sql(revision):
    number = revision_number(revision)
    # Literal is safe after the strict identifier-pattern check above.
    blocks = [
        "IF (SELECT array_agg(version_num ORDER BY version_num) FROM public.alembic_version) "
        f"IS DISTINCT FROM ARRAY['{revision}']::varchar[] THEN "
        "RAISE EXCEPTION 'Restored schema revision differs from backup'; END IF;"
    ]
    for table, (introduced, statement) in TABLES.items():
        required = introduced == 0 or (
            number is not None and introduced is not None and number >= introduced
        )
        missing = "ELSE RAISE EXCEPTION 'Required restore authority table unavailable';" if required else ""
        blocks.append(
            f"IF to_regclass('public.{table}') IS NOT NULL THEN {statement}; {missing} END IF;"
        )
    return ("BEGIN;\nSET LOCAL lock_timeout = '10s';\nSET LOCAL statement_timeout = '120s';\n"
            "DO $restore$\nBEGIN\n" + "\n".join(blocks) + "\nEND;\n$restore$;\nCOMMIT;\n")


def marker_path(root, project):
    return root / ".local" / ("restore-review-" + project + ".json")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def marker_digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def read_marker(root, project):
    path = marker_path(root, project)
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or info.st_uid != os.geteuid() or info.st_mode & 0o077 or not 1 <= info.st_size <= 8192):
            raise ValueError("Restore review marker is not a private regular file")
        raw = stream.read(8193)
    if len(raw) > 8192:
        raise ValueError("Restore review marker exceeds its bound")
    value = json.loads(raw)
    if (not isinstance(value, dict) or value.get("schema_version") != 1
            or value.get("project") != project
            or value.get("state") not in {"restoring", "awaiting_review", "reviewed"}
            or not isinstance(value.get("runtime_revision"), str)
            or not re.fullmatch(r"[a-f0-9]{40}", value["runtime_revision"])
            or not isinstance(value.get("backup_manifest_sha256"), str)
            or not DIGEST.fullmatch(value["backup_manifest_sha256"])):
        raise ValueError("Restore review marker is invalid")
    revision_number(value.get("database_revision"))
    return value


def require_review(root, project):
    marker = read_marker(root, project)
    if marker is not None and marker["state"] != "reviewed":
        raise ValueError("Restored database requires explicit offline identity and work review before startup")
