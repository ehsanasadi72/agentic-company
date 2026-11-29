"""Read administrator-provisioned secrets without logging their contents."""

import os
import stat

SERVER_SECRET_NAMES = ("db_password", "database_url", "oidc_client_secret", "planner_api_key",
                       "collab_api_key", "patch_api_key")


def database_url(default: str | None = None) -> str:
    value = read_secret("DATABASE_URL")
    if value:
        return value
    if default is not None:
        return default
    raise RuntimeError("DATABASE_URL or DATABASE_URL_FILE is required")


def read_secret(name: str) -> str | None:
    value, path = os.getenv(name), os.getenv(name + "_FILE")
    if value is not None and path:
        raise RuntimeError(f"Configure only {name} or {name}_FILE")
    if not path:
        return value or None
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
                raise ValueError("Secret file must be regular and owner-only")
            raw = stream.read(16385)
            if not raw or len(raw) > 16384:
                raise ValueError("Invalid secret file length")
            return raw.decode("utf-8").rstrip("\r\n") or None
    except (OSError, ValueError, UnicodeError):
        raise RuntimeError(f"Cannot read private secret file for {name}") from None
