"""Detached Ed25519 signatures for exact, Workspace-bound inert Skill archives.

An installation's explicitly provisioned public-key allow-set is the only
trust root. Self-declared keys, signature presence, archive metadata and a
successful verification do not grant any runtime or review authority.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
from uuid import UUID

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

from agentic_company.secrets import read_secret

PURPOSE = "agentic-company-skill-package-v1"
TRUST_SECRET = "AGENTIC_COMPANY_SKILL_TRUST"
DIGEST = re.compile(r"[0-9a-f]{64}")
FORMATS = {"native", "agent_skills"}


class SkillTrustError(ValueError):
    pass


def strict_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise SkillTrustError("Duplicate trust key")
        result[key] = value
    return result


def workspace_id(value):
    try:
        if not isinstance(value, str) or str(UUID(value)) != value:
            raise ValueError()
    except (ValueError, TypeError, AttributeError):
        raise SkillTrustError("Invalid Workspace identity") from None
    return value


def b64(data):
    return base64.b64encode(data).decode("ascii")


def decoded(value, length):
    try:
        if not isinstance(value, str) or len(value) != 4 * ((length + 2) // 3):
            raise ValueError()
        data = base64.b64decode(value, validate=True)
        if len(data) != length or b64(data) != value:
            raise ValueError()
        return data
    except (ValueError, TypeError, UnicodeError):
        raise SkillTrustError("Invalid signature or public-key encoding") from None


def key_id(public_raw):
    return hashlib.sha256(public_raw).hexdigest()


def message(wid, package_format, archive_sha256, manifest_sha256, signer_key_id):
    workspace_id(wid)
    if (package_format not in FORMATS or not all(isinstance(value, str) and DIGEST.fullmatch(value)
            for value in (archive_sha256, manifest_sha256, signer_key_id))):
        raise SkillTrustError("Invalid signed package identity")
    return json.dumps({"schema_version": 1, "purpose": PURPOSE, "workspace_id": wid,
                       "package_format": package_format, "archive_sha256": archive_sha256,
                       "manifest_sha256": manifest_sha256, "signer_key_id": signer_key_id},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def sign(private_key: Ed25519PrivateKey, wid, package_format, archive_sha256, manifest_sha256):
    public_raw = private_key.public_key().public_bytes_raw()
    signer = key_id(public_raw)
    signature = private_key.sign(message(wid, package_format, archive_sha256, manifest_sha256, signer))
    return {"signer_key_id": signer, "public_key": b64(public_raw), "signature": b64(signature)}


def verify(public_raw, wid, package_format, archive_sha256, manifest_sha256, signer, signature):
    if len(public_raw) != 32 or signer != key_id(public_raw):
        raise SkillTrustError("Signer identity does not match the trusted key")
    try:
        Ed25519PublicKey.from_public_bytes(public_raw).verify(
            decoded(signature, 64), message(wid, package_format, archive_sha256, manifest_sha256, signer))
    except (InvalidSignature, ValueError, TypeError):
        raise SkillTrustError("Package signature verification failed") from None


def trust_for(wid):
    """Read the current bounded operator-provisioned trust policy on every admission/review."""
    workspace_id(wid)
    if os.getenv(TRUST_SECRET) is not None:
        raise SkillTrustError("Skill trust must be configured through a private file")
    try:
        raw = read_secret(TRUST_SECRET)
        if raw is None:
            if os.getenv(TRUST_SECRET + "_FILE"):
                raise SkillTrustError("Configured Skill trust file is empty")
            return False, {}
        policy = json.loads(raw, object_pairs_hook=strict_pairs)
        if (not isinstance(policy, dict) or set(policy) != {"schema_version", "workspaces"}
                or type(policy["schema_version"]) is not int or policy["schema_version"] != 1
                or not isinstance(policy["workspaces"], dict) or len(policy["workspaces"]) > 64):
            raise SkillTrustError("Invalid Skill trust policy")
        result = (False, {})
        for key, entry in policy["workspaces"].items():
            workspace_id(key)
            if (not isinstance(entry, dict) or set(entry) != {"require_signed", "keys"}
                    or type(entry["require_signed"]) is not bool
                    or not isinstance(entry["keys"], dict) or len(entry["keys"]) > 16):
                raise SkillTrustError("Invalid Workspace trust policy")
            keys = {}
            for signer, public in entry["keys"].items():
                public_raw = decoded(public, 32)
                if signer != key_id(public_raw):
                    raise SkillTrustError("Invalid trusted signer fingerprint")
                keys[signer] = public_raw
            if key == wid:
                result = entry["require_signed"], keys
        return result
    except (ValueError, RuntimeError, TypeError, KeyError, UnicodeError, RecursionError):
        raise SkillTrustError("Skill trust policy unavailable") from None


def require_trust(wid, package_format, archive_sha256, manifest_sha256, signer=None, signature=None):
    required, keys = trust_for(wid)
    if signer is None and signature is None:
        if required:
            raise SkillTrustError("Signed package required by Workspace policy")
        return False
    if not isinstance(signer, str) or signer not in keys or not isinstance(signature, str):
        raise SkillTrustError("Trusted signer and detached signature required")
    verify(keys[signer], wid, package_format, archive_sha256, manifest_sha256, signer, signature)
    return True
