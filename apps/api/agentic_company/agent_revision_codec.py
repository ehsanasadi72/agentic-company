"""Frozen canonical representation for v1 Agent profile history.

Only the existing workspace-visible profile fields are included. Model
connections, grants, private Knowledge policy, runtime state and secrets are
not read or serialized. Do not change v1 normalization after migration 0119.
"""
from __future__ import annotations

import hashlib
import json
import unicodedata


MAX_SNAPSHOT_BYTES = 65536
FIELDS = ("name", "role", "capabilities", "skills", "model_profile", "enabled")


def _text(value):
    if not isinstance(value, str) or "\x00" in value:
        raise ValueError("Invalid Agent profile text")
    return unicodedata.normalize("NFC", value)


def _list(values):
    if not isinstance(values, list) or len(values) > 15:
        raise ValueError("Invalid Agent profile list")
    return [_text(value) for value in values]


def _strict_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(_value):
    raise ValueError("Invalid JSON constant")


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def profile_snapshot(workspace_id, agent_id, version, name, role,
                     capabilities_json, skill_ids_json, model_profile, enabled):
    if type(version) is not int or version < 1 or type(enabled) is not bool:
        raise ValueError("Invalid Agent profile generation")
    snapshot = {
        "schema_version": 1,
        "workspace_id": _text(workspace_id),
        "resource_kind": "agent",
        "resource_id": _text(agent_id),
        "revision_number": version,
        "definition": {
            "name": _text(name),
            "role": _text(role),
            "capabilities": _list(json.loads(capabilities_json)),
            "skills": _list(json.loads(skill_ids_json)),
            "model_profile": None if model_profile is None else _text(model_profile),
            "enabled": enabled,
        },
    }
    raw = canonical_json(snapshot)
    if len(raw) > MAX_SNAPSHOT_BYTES:
        raise ValueError("Agent profile exceeds history size limit")
    return raw.decode("utf-8"), hashlib.sha256(raw).hexdigest()


def verified_snapshot(raw, digest, workspace_id, agent_id, version):
    if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_SNAPSHOT_BYTES:
        raise ValueError("Invalid Agent revision content")
    obj = json.loads(raw, object_pairs_hook=_strict_pairs,
                     parse_constant=_invalid_constant)
    if not isinstance(obj, dict) or set(obj) != {
        "schema_version", "workspace_id", "resource_kind", "resource_id",
        "revision_number", "definition",
    }:
        raise ValueError("Unsupported Agent revision")
    d = obj["definition"]
    if not isinstance(d, dict) or set(d) != set(FIELDS):
        raise ValueError("Invalid Agent revision definition")
    expected, sha = profile_snapshot(workspace_id, agent_id, version,
        d["name"], d["role"], json.dumps(d["capabilities"]),
        json.dumps(d["skills"]), d["model_profile"], d["enabled"])
    if raw != expected or digest != sha:
        raise ValueError("Agent revision integrity check failed")
    return obj
