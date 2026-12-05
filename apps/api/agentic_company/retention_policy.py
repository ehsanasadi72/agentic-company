"""Conservative owner-scoped retention inventory.

Revocation is a tombstone, not deletion. Managed bytes can be referenced by
immutable evidence and historic Run manifests. No physical purge is allowed
by this initial policy and no private artifact identifiers are returned.
"""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from agentic_company.db import ManagedArtifactRow


def retention_preview(session, workspace_id: str, actor: str, older_than_days: int):
    if type(older_than_days) is not int or not 1 <= older_than_days <= 3650:
        raise ValueError("Retention preview age is outside the supported range")
    cutoff = datetime.now(timezone.utc) - timedelta(days=older_than_days)
    row = ManagedArtifactRow
    query = select(row.status, func.count(), func.coalesce(func.sum(row.size_bytes), 0)).where(
        row.workspace_id == workspace_id, row.owner_principal_id == actor,
        row.created_at <= cutoff).group_by(row.status)
    groups = {name: {"count": 0, "bytes": 0} for name in ("active", "revoked", "other")}
    for state, count, size in session.execute(query):
        name = state if state in ("active", "revoked") else "other"
        groups[name]["count"] += int(count)
        groups[name]["bytes"] += int(size)
    return {"schema_version": 1, "scope": "current_owner_in_workspace", "cutoff_created_at": cutoff,
            "older_than_days": older_than_days, "artifacts": groups, "dry_run": True,
            "physical_purge_available": False, "bytes_reclaimable_confirmed": 0,
            "backup_retention_included": False}
