"""Validation for registering Git remotes WITHOUT contacting remote hosts.

Git URL registration is not permission to fetch or execute repository code.
Remote access will require separate scoped credentials and a sandbox.
"""

import re
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator


SCP_LIKE = re.compile(r"^git@(?P<host>[a-zA-Z0-9.-]+):(?P<path>[^\s]+)$")
# Git's scp-like SSH syntax passes a repository path to a remote SSH command.
# Keep repository path components unambiguous and reject shell metacharacters,
# percent-encoded traversal, URLs with query/fragment payloads, and control chars.
SAFE_GIT_SEGMENT = re.compile(r"^[A-Za-z0-9._-]+$")


def validate_git_url(value: str) -> str:
    url = value.strip()
    if not url or len(url) > 500:
        raise ValueError("Provide a Git HTTPS or SSH URL (max 500 characters)")
    match = SCP_LIKE.fullmatch(url)
    if match:
        path = match.group("path")
    else:
        parsed = urlsplit(url)
        if parsed.scheme not in {"https", "ssh"} or not parsed.hostname:
            raise ValueError("Only HTTPS and SSH Git repositories are supported")
        if parsed.password or parsed.query or parsed.fragment:
            raise ValueError("Credentials, query parameters and fragments are not allowed in repository URLs")
        if parsed.username and not (parsed.scheme == "ssh" and parsed.username == "git"):
            raise ValueError("Credentials must not be embedded in repository URLs")
        path = parsed.path.lstrip("/")
    components = path.split("/")
    if len(components) < 2 or any(segment in {"", ".", ".."} for segment in components):
        raise ValueError("Use a repository path containing an owner/group and repository name")
    if any(not SAFE_GIT_SEGMENT.fullmatch(segment) for segment in components):
        raise ValueError("Git paths may contain only letters, digits, dot, dash and underscore")
    return url


def repo_name(url: str) -> str:
    path = SCP_LIKE.fullmatch(url)
    raw = path.group("path") if path else urlsplit(url).path
    name = raw.rstrip("/").split("/")[-1]
    if name.endswith(".git"):
        name = name[:-4]
    return name[:120]


class SourceCreate(BaseModel):
    url: str
    name: str | None = Field(default=None, max_length=120)

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        return validate_git_url(value)


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    workspace_id: str
    name: str
    url: str
    connection_state: str
