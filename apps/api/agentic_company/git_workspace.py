"""Managed Git clones and worktrees in a bounded single-user development worker.

Security boundary: never execute repository code, hooks, submodules, install scripts or
untrusted shell. Only the worker has access to administrator-provisioned credentials.
Paths are generated from UUIDs, never chosen by users or remote repositories.
"""

import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

from agentic_company.repositories import SCP_LIKE, validate_git_url
from agentic_company.stack_detection import detect_stack

PROFILE_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")
HOST_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9.-]{0,251}$")
MAX_SOURCE_BYTES = int(os.getenv("AGENTIC_COMPANY_MAX_CHECKOUT_BYTES", str(256 * 1024 * 1024)))


class WorkspaceGitError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Remote:
    url: str
    scheme: str
    host: str
    path: str


@dataclass(frozen=True)
class CredentialProfile:
    kind: str
    host: str
    path_prefix: str
    username: str = ""
    token_file: str = ""
    key_file: str = ""
    known_hosts_file: str = ""


def validate_uuid(value: str) -> str:
    try:
        parsed = UUID(value)
    except (ValueError, AttributeError) as exc:
        raise WorkspaceGitError("INVALID_STORAGE_ID") from exc
    if str(parsed) != value:
        raise WorkspaceGitError("INVALID_STORAGE_ID")
    return value


def allowed_hosts() -> set[str]:
    return {
        host.strip().lower() for host in os.getenv("AGENTIC_COMPANY_ALLOWED_GIT_HOSTS", "github.com,gitlab.com").split(",")
        if host.strip()
    }


def parse_remote(url: str, *, fixture_file: bool = False) -> Remote:
    """Enforce administrator-set network boundary before running Git."""
    if fixture_file and url.startswith("file://"):
        raw = urlsplit(url)
        if raw.netloc or not raw.path.startswith("/") or raw.query or raw.fragment:
            raise WorkspaceGitError("UNSAFE_REMOTE")
        return Remote(url, "file", "fixture", raw.path)
    try:
        validate_git_url(url)
    except ValueError as exc:
        raise WorkspaceGitError("UNSAFE_REMOTE") from exc
    scp = SCP_LIKE.fullmatch(url)
    if scp:
        remote = Remote(url, "ssh", scp.group("host").lower(), scp.group("path"))
    else:
        parsed = urlsplit(url)
        try:
            port = parsed.port
        except ValueError as exc:
            raise WorkspaceGitError("UNSAFE_REMOTE") from exc
        if (parsed.scheme == "https" and port not in (None, 443)) or (parsed.scheme == "ssh" and port not in (None, 22)):
            raise WorkspaceGitError("UNSAFE_REMOTE")
        if parsed.scheme == "ssh" and parsed.username != "git":
            raise WorkspaceGitError("UNSAFE_REMOTE")
        if parsed.scheme == "https" and parsed.username:
            raise WorkspaceGitError("UNSAFE_REMOTE")
        remote = Remote(url, parsed.scheme, (parsed.hostname or "").lower(), parsed.path.lstrip("/"))
    if not HOST_RE.fullmatch(remote.host) or remote.host not in allowed_hosts():
        raise WorkspaceGitError("HOST_NOT_ALLOWED")
    if "%" in remote.path or "\\" in remote.path or any(segment in ("", ".", "..") for segment in remote.path.split("/")):
        raise WorkspaceGitError("UNSAFE_REMOTE")
    if len(remote.path.split("/")) < 2:
        raise WorkspaceGitError("UNSAFE_REMOTE")
    return remote


def _secure_secret_file(path: str, root: Path, *, private: bool = True) -> Path:
    if not path:
        raise WorkspaceGitError("INVALID_CREDENTIAL_PROFILE")
    resolved = Path(path).resolve(strict=True)
    if not resolved.is_file() or not resolved.is_relative_to(root.resolve(strict=True)):
        raise WorkspaceGitError("INVALID_CREDENTIAL_PROFILE")
    if private and resolved.stat().st_mode & 0o077:
        raise WorkspaceGitError("INSECURE_SECRET_PERMISSIONS")
    return resolved


def load_profile(profile_id: str | None, remote: Remote) -> CredentialProfile | None:
    if not profile_id:
        if remote.scheme == "ssh":
            raise WorkspaceGitError("SSH_PROFILE_REQUIRED")
        return None
    if not PROFILE_ID.fullmatch(profile_id):
        raise WorkspaceGitError("INVALID_CREDENTIAL_PROFILE")
    file = os.getenv("AGENTIC_COMPANY_GIT_PROFILES_FILE", "/run/secrets/agentic_company/profiles.json")
    secret_root = Path(os.getenv("AGENTIC_COMPANY_GIT_SECRETS_ROOT", "/run/secrets/agentic_company"))
    try:
        _secure_secret_file(file, secret_root)
        profiles = json.loads(Path(file).read_text(encoding="utf-8"))
        raw = profiles[profile_id]
        profile = CredentialProfile(**raw)
        prefix = profile.path_prefix.strip("/")
        if not prefix or not (remote.path == prefix or remote.path.startswith(prefix + "/")):
            raise WorkspaceGitError("PROFILE_SCOPE_MISMATCH")
        if profile.host.lower() != remote.host:
            raise WorkspaceGitError("PROFILE_SCOPE_MISMATCH")
        expected_scheme = "https" if profile.kind == "https_token" else "ssh"
        if remote.scheme != expected_scheme:
            raise WorkspaceGitError("PROFILE_SCHEME_MISMATCH")
        if profile.kind == "https_token":
            if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", profile.username):
                raise WorkspaceGitError("INVALID_CREDENTIAL_PROFILE")
            _secure_secret_file(profile.token_file, secret_root)
        elif profile.kind == "ssh_key":
            _secure_secret_file(profile.key_file, secret_root)
            _secure_secret_file(profile.known_hosts_file, secret_root, private=False)
        else:
            raise WorkspaceGitError("INVALID_CREDENTIAL_PROFILE")
        return profile
    except WorkspaceGitError:
        raise
    except (OSError, KeyError, ValueError, TypeError) as exc:
        raise WorkspaceGitError("INVALID_CREDENTIAL_PROFILE") from exc


@contextmanager
def isolated_git_environment(remote: Remote, profile: CredentialProfile | None):
    with tempfile.TemporaryDirectory(prefix="agentic-company-git-") as temp:
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": temp,
            "XDG_CONFIG_HOME": temp,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": remote.scheme,
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_HTTP_LOW_SPEED_LIMIT": "1000",
            "GIT_HTTP_LOW_SPEED_TIME": "10",
            "GIT_LFS_SKIP_SMUDGE": "1",
        }
        if profile and profile.kind == "https_token":
            env["GIT_ASKPASS"] = str(Path(__file__).with_name("git_askpass.py"))
            env["AGENTIC_COMPANY_GIT_TOKEN_FILE"] = profile.token_file
            env["AGENTIC_COMPANY_GIT_AUTH_USERNAME"] = profile.username
        if profile and profile.kind == "ssh_key":
            env["GIT_SSH_COMMAND"] = " ".join([
                "ssh", "-F", os.devnull,
                "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none",
                "-o", "ForwardAgent=no", "-o", "PasswordAuthentication=no",
                "-o", "ConnectTimeout=10",
                "-o", "GlobalKnownHostsFile=/dev/null",
                "-o", "UserKnownHostsFile=" + shlex.quote(profile.known_hosts_file),
                "-i", shlex.quote(profile.key_file),
            ])
        yield env, temp


def _git(args: list[str], *, env: dict[str, str], cwd: str, timeout: int = 120, output: bool = False, optional: bool = False) -> str:
    command = ["git", "-c", "credential.helper=", "-c", "http.followRedirects=false", "-c", "core.hooksPath=/dev/null", "-c", "submodule.recurse=false", *args]
    try:
        # No arbitrary subprocess stderr/stdout reaches logs/API (may contain secrets).
        result = subprocess.run(command, cwd=cwd, env=env, timeout=timeout, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE if output else subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, check=False)
    except subprocess.TimeoutExpired as exc:
        raise WorkspaceGitError("GIT_TIMEOUT") from exc
    except OSError as exc:
        raise WorkspaceGitError("GIT_UNAVAILABLE") from exc
    if result.returncode and not optional:
        raise WorkspaceGitError("GIT_OPERATION_FAILED")
    return result.stdout.decode("utf-8", "replace").strip() if output and result.returncode == 0 else ""


def _folder_bytes(root: Path, limit: int) -> int:
    total = 0
    for directory, folders, files in os.walk(root, followlinks=False):
        folders[:] = [name for name in folders if not (Path(directory) / name).is_symlink()]
        for name in files:
            entry = Path(directory) / name
            if entry.is_symlink():
                continue
            total += entry.stat().st_size
            if total > limit:
                raise WorkspaceGitError("REPOSITORY_SIZE_LIMIT")
    return total


def checkout_location(root: Path, workspace_id: str, source_id: str) -> Path:
    return root / validate_uuid(workspace_id) / "sources" / validate_uuid(source_id)


def worktree_location(root: Path, workspace_id: str, source_id: str, worktree_id: str) -> Path:
    return checkout_location(root, workspace_id, source_id) / "worktrees" / validate_uuid(worktree_id)


def prepare_checkout(url: str, root: Path, workspace_id: str, source_id: str,
                     profile_id: str | None = None, *, fixture_file: bool = False) -> tuple[str, dict]:
    """Prepare or reconcile an existing checkout without destroying worktrees.

    A completed local checkout is idempotent. A partially populated checkout
    never causes automatic deletion of its worktree/base; ambiguous state is
    surfaced as a recovery error rather than overwritten.
    """
    remote = parse_remote(url, fixture_file=fixture_file)
    profile = load_profile(profile_id, remote)
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    home = checkout_location(root, workspace_id, source_id)
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    bare, staging, base = home / "repo.git", home / "repo.partial", home / "base"
    worktrees = home / "worktrees"

    # Files under the managed root can outlive a worker run. Retain them even
    # when a DB job is retried after a crash or a projection failure.
    if any(path.is_symlink() for path in (home, bare, staging, base, worktrees)):
        raise WorkspaceGitError("CHECKOUT_RECOVERY_REQUIRED")
    if worktrees.exists() and (not worktrees.is_dir() or any(worktrees.iterdir())) and not (bare.is_dir() and base.is_dir()):
        raise WorkspaceGitError("CHECKOUT_RECOVERY_REQUIRED")
    if bare.exists() and not bare.is_dir():
        raise WorkspaceGitError("CHECKOUT_RECOVERY_REQUIRED")
    if base.exists() and (not base.is_dir() or not bare.is_dir()):
        raise WorkspaceGitError("CHECKOUT_RECOVERY_REQUIRED")

    with isolated_git_environment(remote, profile) as (env, temp):
        if bare.is_dir() and base.is_dir():
            # Never refresh / replace an existing checkout on a retry. Worktree
            # references and local changes may already depend on this object DB.
            known = _git(["--git-dir", str(bare), "worktree", "list", "--porcelain"],
                         env=env, cwd=temp, timeout=15, output=True)
            if "worktree " + str(base) not in known.splitlines():
                raise WorkspaceGitError("CHECKOUT_RECOVERY_REQUIRED")
        else:
            if not bare.exists():
                if staging.exists():
                    if not staging.is_dir():
                        raise WorkspaceGitError("CHECKOUT_RECOVERY_REQUIRED")
                    # This path is exclusively a never-committed temporary clone.
                    # Do not touch bare, base or task worktrees during recovery.
                    shutil.rmtree(staging)
                _git(["clone", "--bare", "--depth", "1", "--no-tags", "--quiet", url, str(staging)],
                     env=env, cwd=temp, timeout=120)
                _folder_bytes(staging, MAX_SOURCE_BYTES)
                staging.rename(bare)
            _git(["--git-dir", str(bare), "worktree", "add", "--detach", str(base), "HEAD"],
                 env=env, cwd=temp, timeout=90)

        _folder_bytes(home, MAX_SOURCE_BYTES)
        sha = _git(["-C", str(base), "rev-parse", "HEAD"],
                   env=env, cwd=temp, timeout=10, output=True)
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
            raise WorkspaceGitError("INVALID_REVISION")
        return sha, detect_stack(base)


def prepare_worktree(root: Path, workspace_id: str, source_id: str, worktree_id: str) -> tuple[str, str]:
    root = root.resolve()
    home = checkout_location(root, workspace_id, source_id)
    bare, base = home / "repo.git", home / "base"
    if not bare.is_dir() or not base.is_dir():
        raise WorkspaceGitError("CHECKOUT_NOT_READY")
    target = worktree_location(root, workspace_id, source_id, worktree_id)
    branch = f"agentic_company/work-{worktree_id[:12]}"
    remote = Remote("", "file", "fixture", "")  # local Git operations only
    with isolated_git_environment(remote, None) as (env, temp):
        # After a worker crash, a fully-created worktree may already be present.
        # Never delete it: an agent or a human may have made edits there.
        if target.exists():
            if target.is_symlink() or not target.is_dir():
                raise WorkspaceGitError("WORKTREE_RECOVERY_REQUIRED")
            known = _git(["--git-dir", str(bare), "worktree", "list", "--porcelain"],
                         env=env, cwd=temp, timeout=15, output=True)
            lines = known.splitlines()
            matched = any(line == "worktree " + str(target) for line in lines)
            if not matched:
                raise WorkspaceGitError("WORKTREE_RECOVERY_REQUIRED")
            current_branch = _git(["-C", str(target), "symbolic-ref", "--quiet", "--short", "HEAD"],
                                  env=env, cwd=temp, timeout=10, output=True)
            if current_branch != branch:
                raise WorkspaceGitError("WORKTREE_RECOVERY_REQUIRED")
            _folder_bytes(target, MAX_SOURCE_BYTES)
            current_sha = _git(["-C", str(target), "rev-parse", "HEAD"],
                               env=env, cwd=temp, timeout=10, output=True)
            if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", current_sha):
                raise WorkspaceGitError("INVALID_REVISION")
            return branch, current_sha

        # On a failed previous attempt, Git may remember a worktree path even
        # though no worktree files remain. Prune only these stale references.
        _git(["--git-dir", str(bare), "worktree", "prune"], env=env, cwd=temp, timeout=10)
        # Reclaim a branch ONLY if it was produced by this specific task ID.
        _git(["--git-dir", str(bare), "branch", "-D", branch], env=env, cwd=temp,
             timeout=10, optional=True)
        target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        _git(["--git-dir", str(bare), "worktree", "add", "-b", branch, str(target), "HEAD"],
             env=env, cwd=temp, timeout=60)
        _folder_bytes(target, MAX_SOURCE_BYTES)
        sha = _git(["-C", str(target), "rev-parse", "HEAD"],
                   env=env, cwd=temp, timeout=10, output=True)
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", sha):
            raise WorkspaceGitError("INVALID_REVISION")
        return branch, sha
