"""Read-only, identity-bound static QA evidence.

This deliberately DOES NOT run repository code or certify functional QA.
A separate worker resolves exact DB-owned worktree identifiers before calling it.
"""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import stat
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
ALLOWED = frozenset({".py", ".json", ".php", ".ts", ".tsx", ".js", ".jsx", ".md", ".txt", ".html", ".css", ".yaml", ".yml"})
DENIED = frozenset({".git", ".github", ".env", ".venv", "node_modules", "vendor", "secrets", "credentials"})
MAX_BYTES = 1024 * 1024


class InvalidArtifact(ValueError):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_path(path: str) -> list[str]:
    if not path or len(path) > 300 or path.startswith("/") or "\\" in path or "\x00" in path:
        raise InvalidArtifact("Unsafe artifact path")
    parts = path.split("/")
    if any(not p or p in {".", ".."} or p.lower() in DENIED or p.lower().startswith(".env")
           or any(ord(ch) < 32 for ch in p) for p in parts):
        raise InvalidArtifact("Unsafe artifact path")
    if Path(path).suffix.lower() not in ALLOWED:
        raise InvalidArtifact("Unsupported source extension")
    return parts


@dataclass(frozen=True)
class ArtifactBinding:
    mission_id: str
    workspace_id: str
    execution_id: str
    worktree_id: str
    file_path: str
    plan_sha256: str
    applied_sha256: str
    source_kind: Literal["manual", "model"] = "manual"
    proposal_id: str | None = None
    proposal_sha256: str | None = None

    def validate(self) -> None:
        if not all(isinstance(getattr(self, name), str) and getattr(self, name).strip()
                   for name in ("mission_id", "workspace_id", "execution_id", "worktree_id")):
            raise InvalidArtifact("Missing canonical object identity")
        if not SHA256_RE.fullmatch(self.plan_sha256) or not SHA256_RE.fullmatch(self.applied_sha256):
            raise InvalidArtifact("Invalid SHA-256 identity")
        if self.source_kind == "model":
            if not self.proposal_id or not self.proposal_sha256 or not SHA256_RE.fullmatch(self.proposal_sha256):
                raise InvalidArtifact("Model proposal identity required")
        elif self.proposal_id is not None or self.proposal_sha256 is not None:
            raise InvalidArtifact("Manual changes cannot impersonate model proposals")
        validate_path(self.file_path)


@dataclass(frozen=True)
class Check:
    name: str
    status: Literal["pass", "fail", "not_run"]
    code: str


@dataclass(frozen=True)
class QAReport:
    artifact: ArtifactBinding
    status: Literal["blocked", "failed"]
    checks: tuple[Check, ...]
    functional_tests: Literal["not_run"] = "not_run"
    release_ready: bool = False
    evidence_sha256: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _read_source(root: Path, relative: str) -> bytes:
    """Use dirfd-relative no-follow reads; never open a supplied absolute path."""
    parts = validate_path(relative)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(root, flags)
    try:
        for name in parts[:-1]:
            next_fd = os.open(name, flags, dir_fd=directory)
            os.close(directory)
            directory = next_fd
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=directory)
        try:
            metadata = os.fstat(fd)
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > MAX_BYTES:
                raise InvalidArtifact("Unsupported or oversized source")
            data = bytearray()
            while len(data) <= MAX_BYTES:
                chunk = os.read(fd, min(65536, MAX_BYTES + 1 - len(data)))
                if not chunk:
                    break
                data.extend(chunk)
            if len(data) > MAX_BYTES:
                raise InvalidArtifact("Oversized source")
            return bytes(data)
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def _syntax_check(filename: str, content: bytes) -> Check:
    ext = Path(filename).suffix.lower()
    if ext not in {".py", ".json"}:
        return Check("source_syntax", "not_run", "NO_TRUSTED_STATIC_PARSER")
    try:
        text = content.decode("utf-8")
        if ext == ".py":
            ast.parse(text, filename=filename)
        else:
            json.loads(text)
    except (UnicodeDecodeError, SyntaxError, json.JSONDecodeError, ValueError):
        return Check("source_syntax", "fail", "STATIC_SYNTAX_INVALID")
    return Check("source_syntax", "pass", "STATIC_SYNTAX_VALID")


def _report(identity: ArtifactBinding, checks: tuple[Check, ...]) -> QAReport:
    status: Literal["blocked", "failed"] = "failed" if any(c.status == "fail" for c in checks) else "blocked"
    raw = {"artifact": asdict(identity), "checks": [asdict(c) for c in checks],
           "status": status, "functional_tests": "not_run", "release_ready": False}
    signature = digest(json.dumps(raw, sort_keys=True, separators=(",", ":")).encode())
    return QAReport(identity, status, checks, evidence_sha256=signature)


def verify_artifact(worktree_root: Path, artifact: ArtifactBinding) -> QAReport:
    """Byte integrity + safe static syntax only; never report QA PASS."""
    artifact.validate()
    if artifact.source_kind == "model" and artifact.applied_sha256 != artifact.proposal_sha256:
        return _report(artifact, (Check("proposal_binding", "fail", "PROPOSAL_HASH_MISMATCH"),))
    try:
        content = _read_source(worktree_root, artifact.file_path)
    except (OSError, InvalidArtifact):
        return _report(artifact, (Check("artifact_read", "fail", "ARTIFACT_UNAVAILABLE_OR_UNSAFE"),))
    if digest(content) != artifact.applied_sha256:
        return _report(artifact, (Check("artifact_sha256", "fail", "ARTIFACT_CHANGED"),))
    return _report(artifact, (
        Check("artifact_sha256", "pass", "ARTIFACT_BYTES_MATCH"),
        _syntax_check(artifact.file_path, content),
        Check("functional_tests", "not_run", "SANDBOX_TESTS_REQUIRED"),
    ))
