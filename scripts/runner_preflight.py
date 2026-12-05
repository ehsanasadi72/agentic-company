#!/usr/bin/env python3
"""Read-only runner capacity evidence; never removes files or Docker resources."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess

MIN_BYTES = 4 * 1024 ** 3
MIN_INODES = 100000


def filesystem(path):
    info = os.statvfs(path)
    return {"free_bytes": info.f_bavail * info.f_frsize,
            "free_inodes": info.f_favail,
            "pass": info.f_bavail * info.f_frsize >= MIN_BYTES and info.f_favail >= MIN_INODES}


def docker_read(*args):
    try:
        result = subprocess.run(["docker", *args], capture_output=True, text=True,
                                timeout=20, check=True)
        return result.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None


def diagnose(workspace):
    checks = {}
    try:
        checks["workspace"] = filesystem(workspace)
    except OSError:
        checks["workspace"] = {"pass": False, "error": "FILESYSTEM_UNAVAILABLE"}
    endpoint = os.getenv("DOCKER_HOST") or docker_read("context", "inspect", "--format", "{{.Endpoints.docker.Host}}")
    local = bool(endpoint and endpoint.startswith(("unix://", "npipe://")))
    root = docker_read("info", "--format", "{{.DockerRootDir}}") if local else None
    if root:
        try:
            checks["docker_storage"] = filesystem(root)
        except OSError:
            checks["docker_storage"] = {"pass": False, "error": "FILESYSTEM_UNAVAILABLE"}
    else:
        checks["docker_storage"] = {"pass": False, "error": "DOCKER_INFO_UNAVAILABLE" if local else "LOCAL_DOCKER_CONTEXT_REQUIRED"}
    usage = docker_read("system", "df") if local else None
    return {"format": 1, "checked_at": datetime.now(timezone.utc).isoformat(),
            "status": "PASS" if all(row["pass"] for row in checks.values()) else "BLOCKED",
            "required_free_bytes": MIN_BYTES, "required_free_inodes": MIN_INODES,
            "checks": checks, "docker_usage_summary": usage,
            "resources_removed": False,
            "limits": ["Does not prove build capacity under load or code acceptance",
                       "Inspect remote Docker daemon storage on its own host"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path.cwd())
    args = parser.parse_args()
    report = diagnose(args.workspace)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 2


if __name__ == "__main__":
    raise SystemExit(main())
