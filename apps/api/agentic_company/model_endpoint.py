"""Optional operator-configured OpenAI-compatible endpoint; no URL credentials."""

import os
from urllib.parse import urlsplit


def endpoint_options(prefix: str) -> dict[str, str]:
    value = os.getenv(prefix + "_BASE_URL", "").strip()
    if not value:
        return {}
    try:
        parts = urlsplit(value)
        if (parts.scheme not in {"https", "http"} or not parts.hostname
                or parts.username is not None or parts.password is not None
                or parts.query or parts.fragment or "\\" in value
                or any(char.isspace() or ord(char) < 32 for char in value)
                or (parts.port is not None and not 1 <= parts.port <= 65535)):
            raise ValueError()
    except ValueError:
        raise RuntimeError("MODEL_ENDPOINT_INVALID") from None
    return {"base_url": value.rstrip("/")}
