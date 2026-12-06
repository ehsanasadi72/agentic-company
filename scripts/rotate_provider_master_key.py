#!/usr/bin/env python3
"""Offline PostgreSQL provider credential re-encryption.

No key file or connection version is changed by this command. Stop every
application writer and keep a validated encrypted backup and both key files.
The database cutover is atomic; the operator must separately switch the mounted
key before restarting. No credential, endpoint or row identifier is printed.
"""
from __future__ import annotations

import argparse
import hmac
import json
import os
from pathlib import Path
import stat
import sys
from types import SimpleNamespace

from cryptography.fernet import Fernet
from fastapi import HTTPException
from sqlalchemy import create_engine, select, update
from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api"))
from agentic_company.db import ModelConnectionRow
from agentic_company.model_connections import read_bound_envelope
from agentic_company.secrets import database_url

MAX_CONNECTIONS = 10000


def key_file(path: Path, expected_uid: int) -> bytes:
    absolute = os.path.abspath(path)
    if os.path.realpath(absolute) != absolute:
        raise ValueError("Key path must not contain symlinks")
    fd = os.open(absolute, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                info.st_uid != expected_uid or stat.S_IMODE(info.st_mode) not in (0o400, 0o600)):
            raise ValueError("Key file must be private and owned by the expected UID")
        encoded = stream.read(47)
    if len(encoded) > 46 or len(encoded) not in (44, 45, 46):
        raise ValueError("Invalid canonical Fernet key file length")
    raw = encoded.removesuffix(b"\r\n") if encoded.endswith(b"\r\n") else encoded.removesuffix(b"\n")
    if len(raw) != 44:
        raise ValueError("Invalid canonical Fernet key file framing")
    # Require the canonical encoding, not an accepted prefix or trailing data.
    import base64
    decoded = base64.b64decode(raw, altchars=b"-_", validate=True)
    if len(decoded) != 32 or base64.urlsafe_b64encode(decoded) != raw:
        raise ValueError("Invalid Fernet key")
    return raw


def bound(box, row) -> bool:
    try:
        read_bound_envelope(box, row)
        return True
    except HTTPException:
        return False


def rotate(connection, old_key: bytes, new_key: bytes, *, revision: str,
           expected_count: int | None, apply: bool) -> dict:
    if connection.dialect.name != "postgresql":
        raise ValueError("Provider key rotation requires PostgreSQL")
    if hmac.compare_digest(old_key, new_key):
        raise ValueError("Old and new keys must differ")
    old, new = Fernet(old_key), Fernet(new_key)
    connection.exec_driver_sql("SET LOCAL statement_timeout = '60s'")
    connection.exec_driver_sql("LOCK TABLE model_connections IN ACCESS EXCLUSIVE MODE NOWAIT")
    heads = connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalars().all()
    if heads != [revision]:
        raise ValueError("Database revision differs from the reviewed revision")
    table = ModelConnectionRow.__table__
    rows = connection.execute(select(table).order_by(table.c.id).limit(MAX_CONNECTIONS + 1)).mappings().all()
    if len(rows) > MAX_CONNECTIONS or (expected_count is not None and len(rows) != expected_count):
        raise ValueError("Credential count differs from the bounded preflight")
    states = []
    for item in rows:
        row = SimpleNamespace(**item)
        old_ok, new_ok = bound(old, row), bound(new, row)
        if old_ok == new_ok:
            raise ValueError("A credential failed exact bound-envelope validation")
        states.append("old" if old_ok else "new")
    if len(set(states)) > 1:
        raise ValueError("Mixed key state; keep writers stopped and recover from the reviewed backup")
    state = states[0] if states else "empty"
    if apply and state == "old":
        for item in rows:
            raw = old.decrypt(item["credential_envelope"].encode("ascii"))
            sealed = new.encrypt(raw).decode("ascii")
            row = SimpleNamespace(**{**item, "credential_envelope": sealed})
            if not bound(new, row):
                raise ValueError("New envelope validation failed")
            result = connection.execute(update(table).where(
                table.c.id == item["id"], table.c.workspace_id == item["workspace_id"],
                table.c.credential_envelope == item["credential_envelope"]
            ).values(credential_envelope=sealed))
            if result.rowcount != 1:
                raise ValueError("Credential changed during rotation")
        # No version change: credential identity and pinned configuration are unchanged.
        state = "new"
    return {"format": 1, "credential_count": len(rows), "database_key_state": state,
            "database_revision": revision, "rotation_requested": apply,
            "key_mount_changed": False, "application_restart_performed": False}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("preflight", "rotate"))
    parser.add_argument("--old-key-file", required=True, type=Path)
    parser.add_argument("--new-key-file", required=True, type=Path)
    parser.add_argument("--expected-uid", type=int, default=os.geteuid())
    parser.add_argument("--expected-db-revision", required=True)
    parser.add_argument("--expected-count", type=int)
    parser.add_argument("--confirm")
    args = parser.parse_args()
    apply = args.action == "rotate"
    engine = None
    try:
        if apply and (args.confirm != "ROTATE_STOPPED_WRITERS" or args.expected_count is None):
            raise ValueError("Rotation requires an exact preflight count and maintenance confirmation")
        if args.expected_count is not None and not 0 <= args.expected_count <= MAX_CONNECTIONS:
            raise ValueError("Invalid expected count")
        old = key_file(args.old_key_file, args.expected_uid)
        new = key_file(args.new_key_file, args.expected_uid)
        url = make_url(database_url())
        if url.drivername != "postgresql+psycopg":
            raise ValueError("Expected the explicit PostgreSQL psycopg URL")
        engine = create_engine(url, hide_parameters=True, pool_pre_ping=True)
        with engine.begin() as connection:
            report = rotate(connection, old, new, revision=args.expected_db_revision,
                            expected_count=args.expected_count, apply=apply)
        print(json.dumps(report, sort_keys=True))
        return 0
    except Exception:
        # Even driver/crypto exceptions can contain private material.
        print("Provider key operation failed. Keep writers stopped and inspect the private maintenance procedure.", file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
