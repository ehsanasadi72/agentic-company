#!/usr/bin/env python3
"""Offline Ed25519 signing and verification of existing bounded Skill archives."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api"))
from agentic_company.agent_skill_portability import import_agent_skill
from agentic_company.m6_skill_archive import MAX_ARCHIVE, import_skill_archive
from agentic_company.signed_skill_packages import sign, verify, key_id, strict_pairs, b64


def read_file(path, maximum, *, private=False):
    if os.path.realpath(path) != os.path.abspath(path):
        raise ValueError("Input must not contain symlinks")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("Input must be a regular file")
        if private and (info.st_uid != os.geteuid() or info.st_nlink != 1 or info.st_mode & 0o077):
            raise ValueError("Signing key must be owner-only")
        value = stream.read(maximum + 1)
    if not value or len(value) > maximum:
        raise ValueError("Input outside bounded size")
    return value


def package_identity(path, kind, workspace_id):
    raw = read_file(path, MAX_ARCHIVE)
    package = import_agent_skill(raw) if kind == "agent_skills" else import_skill_archive(raw)
    return {"workspace_id": workspace_id, "package_format": kind,
            "archive_sha256": hashlib.sha256(raw).hexdigest(), "manifest_sha256": package.content_sha256}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sign", "verify"))
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--format", choices=("native", "agent_skills"), required=True)
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--key", required=True, type=Path, help="Private PEM for sign; trusted public PEM for verify")
    parser.add_argument("--signature-file", type=Path)
    args = parser.parse_args()
    try:
        identity = package_identity(args.archive, args.format, args.workspace_id)
        fields = (identity["workspace_id"], identity["package_format"], identity["archive_sha256"], identity["manifest_sha256"])
        if args.action == "sign":
            private = serialization.load_pem_private_key(read_file(args.key, 8192, private=True), password=None)
            if not isinstance(private, Ed25519PrivateKey):
                raise ValueError("Expected an Ed25519 signing key")
            print(json.dumps({**identity, **sign(private, *fields)}, sort_keys=True))
        else:
            if args.signature_file is None:
                raise ValueError("Verification requires the detached signature file")
            supplied = json.loads(read_file(args.signature_file, 8192), object_pairs_hook=strict_pairs)
            if (not isinstance(supplied, dict) or set(supplied) != set(identity) | {"signer_key_id", "public_key", "signature"}
                    or any(supplied.get(k) != v for k, v in identity.items())):
                raise ValueError("Signature file identity mismatch")
            public = serialization.load_pem_public_key(read_file(args.key, 8192))
            if not isinstance(public, Ed25519PublicKey):
                raise ValueError("Expected a trusted Ed25519 public key")
            public_raw = public.public_bytes_raw()
            if supplied["public_key"] != b64(public_raw):
                raise ValueError("Self-declared key differs from the trusted public key")
            verify(public_raw, *fields, supplied["signer_key_id"], supplied["signature"])
            print(json.dumps({"verified": True, **identity, "signer_key_id": key_id(public_raw),
                              "runtime_authority": False}, sort_keys=True))
        return 0
    except Exception:
        print("Skill signing or verification failed; no private key or archive content was printed.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
