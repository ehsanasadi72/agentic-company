"""Versioned redacted audit export envelope.

Only the existing audited Workspace-admin export may supply rows. The
authoritative event remains in the database; an offline sink never deletes it.
"""
import hashlib
import json
import re

MAX_EXPORT_ITEMS = 500
MAX_EXPORT_BYTES = 512 * 1024
HEX64 = re.compile(r"[0-9a-f]{64}")
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
ACTION = re.compile(r"[a-z][a-z0-9_]{0,31}")
ROUTE = re.compile(r"/[A-Za-z0-9_/{}/.:-]{0,239}")
METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def _safe(value, pattern, default=None):
    return value if isinstance(value, str) and pattern.fullmatch(value) else default


def redacted_event(row):
    return {"id": _safe(row.id, UUID), "request_id": _safe(row.request_id, UUID),
            "principal_id": _safe(row.principal_id, HEX64),
            "target_principal_id": _safe(row.target_principal_id, HEX64),
            "target_role": row.target_role if row.target_role in {"viewer", "editor", "reviewer", "admin"} else None,
            "action": _safe(row.action, ACTION, "unknown"),
            "route": _safe(row.route, ROUTE, "/unavailable"),
            "method": row.method if row.method in METHODS else "OTHER",
            "status_code": row.status_code if type(row.status_code) is int and 100 <= row.status_code <= 599 else 0,
            "created_at": row.created_at}


def seal_export(payload):
    value = {"schema_version": 1, "redaction_profile": "security_audit_metadata_v1", **payload}
    raw = canonical(value)
    if len(raw) > MAX_EXPORT_BYTES:
        raise ValueError("Audit export exceeds its bounded envelope")
    return {"export": value, "export_sha256": hashlib.sha256(raw).hexdigest()}


def _event_valid(item):
    return (isinstance(item, dict) and set(item) == {"id", "request_id", "principal_id", "target_principal_id",
            "target_role", "action", "route", "method", "status_code", "created_at"}
            and all(_safe(item[key], UUID) is not None for key in ("id", "request_id"))
            and all(item[key] is None or _safe(item[key], HEX64) is not None
                    for key in ("principal_id", "target_principal_id"))
            and item["target_role"] in (None, "viewer", "editor", "reviewer", "admin")
            and _safe(item["action"], ACTION) is not None and _safe(item["route"], ROUTE) is not None
            and isinstance(item["method"], str) and item["method"] in METHODS | {"OTHER"}
            and type(item["status_code"]) is int and (item["status_code"] == 0 or 100 <= item["status_code"] <= 599)
            and type(item["created_at"]) is int and item["created_at"] >= 0)


def verify_export(envelope, expected_workspace):
    if not isinstance(envelope, dict) or set(envelope) != {"export", "export_sha256"}:
        raise ValueError("Invalid audit export envelope")
    value = envelope["export"]
    if (not isinstance(value, dict) or set(value) != {"schema_version", "redaction_profile", "workspace_id",
            "request_id", "exported_at", "action", "limit", "truncated", "items"}
            or value["schema_version"] != 1 or value["redaction_profile"] != "security_audit_metadata_v1"
            or _safe(expected_workspace, UUID) is None or value["workspace_id"] != expected_workspace
            or _safe(value["request_id"], UUID) is None or type(value["exported_at"]) is not int
            or value["exported_at"] < 0 or (value["action"] is not None and _safe(value["action"], ACTION) is None)
            or type(value["limit"]) is not int or not 1 <= value["limit"] <= MAX_EXPORT_ITEMS
            or type(value["truncated"]) is not bool or not isinstance(value["items"], list)
            or len(value["items"]) > value["limit"] or not all(_event_valid(x) for x in value["items"])
            or len({x["id"] for x in value["items"]}) != len(value["items"])
            or (value["action"] is not None and any(x["action"] != value["action"] for x in value["items"]))):
        raise ValueError("Audit export scope or schema mismatch")
    raw = canonical(value)
    digest = hashlib.sha256(raw).hexdigest()
    if len(raw) > MAX_EXPORT_BYTES or envelope["export_sha256"] != digest:
        raise ValueError("Audit export digest mismatch")
    return digest
