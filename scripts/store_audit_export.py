#!/usr/bin/env python3
"""Store one already-authorized redacted audit page in a private local spool.

This is an operator-pull sink. It does not authenticate to the API, send data
to an external service or change the database. A checksum is not a signature.
"""
import argparse
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api"))
from agentic_company.audit_sink import MAX_EXPORT_BYTES, canonical, verify_export


def read_private(path, maximum):
    if os.path.realpath(path) != os.path.abspath(path):
        raise ValueError("Private file must not contain symlinks")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid()
                or info.st_nlink != 1 or info.st_mode & 0o077):
            raise ValueError("Private file ownership or mode is invalid")
        data = stream.read(maximum + 1)
    if len(data) > maximum:
        raise ValueError("Private file exceeds limit")
    return data


def unique_pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("Duplicate key in audit export")
        result[key] = value
    return result


def store(source: Path, destination: Path, workspace_id: str) -> dict:
    envelope = json.loads(read_private(source, MAX_EXPORT_BYTES + 1024), object_pairs_hook=unique_pairs)
    digest = verify_export(envelope, workspace_id)
    destination = destination.absolute()
    if os.path.realpath(destination) != str(destination):
        raise ValueError("Sink directory must not contain symlinks")
    info = destination.stat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise ValueError("Sink requires an existing owner-only directory")
    data = canonical(envelope) + b"\n"
    target = destination / (digest + ".json")
    # Link a fully flushed private temporary file, never overwrite a prior export.
    fd, temp = tempfile.mkstemp(prefix=".audit-", dir=destination)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temp, target, follow_symlinks=False)
        except FileExistsError:
            if read_private(target, MAX_EXPORT_BYTES + 1024) != data:
                raise ValueError("Existing sink page has different bytes")
        finally:
            os.unlink(temp)
        directory_fd = os.open(destination, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)
    return {"stored_sha256": digest, "event_count": len(envelope["export"]["items"]),
            "truncated": envelope["export"]["truncated"], "database_events_removed": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--destination", required=True, type=Path)
    parser.add_argument("--workspace-id", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(store(args.source, args.destination, args.workspace_id), sort_keys=True))
        return 0
    except Exception:
        print("Audit sink write failed; retain the original authorized export for retry.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
