"""Prepare an opt-in Local DB-role secret copy readable only by app UID 10001."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import stat
import subprocess

from agentic_company.db_role_config import DB_ROLE_FILES, validated_role_urls


IMAGE = "postgres:17-alpine"
ROLE_NAMES = tuple(DB_ROLE_FILES)


def _real_directory_path(path: Path) -> None:
    if not path.is_absolute() or ":" in str(path) or os.path.realpath(path) != str(path):
        raise ValueError("Local DB role directory must be an absolute real path")


def _docker(*args: str) -> str:
    result = subprocess.run(["docker", "run", "--rm", "--pull=never", "--network=none",
                             "--user", "0:0", *args], capture_output=True, text=True, check=False)
    if result.returncode:
        # Docker/copy errors can include a host path. Never print command or URL bytes.
        raise ValueError("Local DB role secret container check failed")
    return result.stdout


def verify_runtime_copy(source: Path, runtime: Path) -> None:
    validated_role_urls(source)
    _real_directory_path(runtime)
    if (runtime.is_symlink() or not runtime.is_dir() or
            stat.S_IMODE(runtime.stat().st_mode) != 0o711):
        raise ValueError("Local DB role runtime directory is unavailable")
    script = "set -eu; for name in " + " ".join(ROLE_NAMES) + "; do " + (
        "test ! -L /roles/$name; "
        "test \"$(stat -c %u:%g:%a:%h /roles/$name)\" = 10001:10001:600:1; "
        "printf '%s ' \"$name\"; sha256sum /roles/$name | cut -d ' ' -f 1; "
        "done")
    output = _docker("-v", str(runtime) + ":/roles:ro", "--entrypoint", "sh", IMAGE,
                     "-ec", script)
    observed = dict(line.split(" ", 1) for line in output.splitlines())
    expected = {name: hashlib.sha256((source / name).read_bytes()).hexdigest()
                for name in ROLE_NAMES}
    if observed != expected:
        raise ValueError("Local DB role runtime copy differs from private source")


def prepare_runtime_copy(source: Path, runtime: Path) -> None:
    validated_role_urls(source)
    _real_directory_path(runtime)
    if runtime == source:
        raise ValueError("Local DB role runtime copy must be separate from its source")
    if runtime.exists():
        verify_runtime_copy(source, runtime)
        return
    runtime.mkdir(parents=True, mode=0o700)
    script = "set -eu; for name in " + " ".join(ROLE_NAMES) + "; do " + (
        "test ! -L /source/$name; "
        "cp /source/$name /runtime/$name; "
        "chown 10001:10001 /runtime/$name; chmod 600 /runtime/$name; "
        "done")
    _docker("-v", str(source) + ":/source:ro", "-v", str(runtime) + ":/runtime:rw",
            "--entrypoint", "sh", IMAGE, "-ec", script)
    runtime.chmod(0o711)
    verify_runtime_copy(source, runtime)
