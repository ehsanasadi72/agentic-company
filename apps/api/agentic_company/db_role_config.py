"""Private URL validation shared by deployment preflight and role provisioning."""

import os
from pathlib import Path
import stat
from urllib.parse import unquote, urlsplit


DB_ROLE_FILES = {
    "api_url": "agentic_company_api",
    "model_url": "agentic_company_model_worker",
    "executor_url": "agentic_company_executor",
    "git_url": "agentic_company_git_worker",
    "qa_url": "agentic_company_qa_worker",
    "snapshot_url": "agentic_company_snapshot_worker",
    "dispatcher_url": "agentic_company_dispatcher",
    "task_coordinator_url": "agentic_company_task_coordinator",
    "task_delivery_url": "agentic_company_task_delivery",
    "interactions_url": "agentic_company_interactions",
    "planner_url": "agentic_company_planner_worker",
    "advisory_url": "agentic_company_advisory_worker",
    "patch_model_url": "agentic_company_patch_model_worker",
}


def validated_role_urls(directory: Path, *, host: str = "db", port: int = 5432,
                        database: str = "agentic_company", private_directory: bool = True) -> dict[str, str]:
    """Read bounded owner-only files and require unique role credentials."""
    if not directory.is_absolute() or os.path.realpath(directory) != str(directory) or not directory.is_dir():
        raise ValueError("DB role secret directory must be an existing private real directory")
    if private_directory and directory.stat().st_mode & 0o077:
        raise ValueError("DB role secret directory must be an existing private real directory")
    urls = {}
    passwords = set()
    for name, role in DB_ROLE_FILES.items():
        path = directory / name
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(descriptor, "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077:
                    raise ValueError("Each DB role URL must be a private regular file")
                raw = stream.read(4097)
        except (OSError, ValueError):
            raise ValueError("Each DB role URL must be a private regular file") from None
        if len(raw) > 4096 or b"\x00" in raw or raw.count(b"\n") > 1:
            raise ValueError("DB role URL file contains an invalid URL")
        try:
            value = raw.decode("utf-8").strip()
            parsed = urlsplit(value)
            password = unquote(parsed.password or "")
            username = unquote(parsed.username or "")
            valid = (parsed.scheme == "postgresql+psycopg" and username == role and
                     password and password not in passwords and parsed.hostname == host and
                     parsed.port == port and parsed.path == "/" + database and
                     not parsed.query and not parsed.fragment and
                     not any(char.isspace() for char in value))
        except (UnicodeError, ValueError):
            valid = False
        if not valid:
            raise ValueError("DB role URL must use its distinct role credential and exact service database")
        passwords.add(password)
        urls[role] = value
    return urls
