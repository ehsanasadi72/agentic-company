"""Bounded, read-only Git HTTPS HEAD probe.

The API may use this only in local development until platform authentication,
worker isolation and credential management are built. No checkout, hooks, user
code execution or automatic credential discovery occurs here.
"""

import os
import subprocess
import tempfile
from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ProbeResult:
    state: str  # reachable | auth_required | unreachable


class UntrustedRemote(ValueError):
    pass


def probe_https_remote(url: str) -> ProbeResult:
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise UntrustedRemote("Only credential-free HTTPS URLs may be checked")
    try:
        port = parsed.port
    except ValueError as exc:
        raise UntrustedRemote("Invalid HTTPS port") from exc
    if port not in (None, 443):
        raise UntrustedRemote("Only default HTTPS port 443 is permitted")
    allowed = {
        item.lower().strip()
        for item in os.getenv("AGENTIC_COMPANY_ALLOWED_GIT_HOSTS", "github.com,gitlab.com").split(",")
        if item.strip()
    }
    if parsed.hostname.lower() not in allowed:
        raise UntrustedRemote("Git host is not in the administrator allowlist")
    if parsed.query or parsed.fragment:
        raise UntrustedRemote("Query parameters and fragments are not permitted")

    # No inherited HOME, credential helpers, global Git config, SSH or proxies.
    with tempfile.TemporaryDirectory(prefix="agentic-company-git-check-") as isolated_home:
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
            "HOME": isolated_home,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ALLOW_PROTOCOL": "https",
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_HTTP_LOW_SPEED_LIMIT": "1000",
            "GIT_HTTP_LOW_SPEED_TIME": "5",
        }
        command = [
            "git", "-c", "credential.helper=", "-c", "http.followRedirects=false",
            "ls-remote", "--symref", url, "HEAD",
        ]
        try:
            proc = subprocess.run(command, env=env, cwd=isolated_home, capture_output=True, text=True, timeout=12, check=False)
        except (OSError, subprocess.TimeoutExpired):
            return ProbeResult(state="unreachable")

    if proc.returncode == 0:
        return ProbeResult(state="reachable")
    message = (proc.stderr or "").lower()
    if any(token in message for token in ("authentication failed", "could not read username", "terminal prompts disabled", "http 401", "http 403")):
        return ProbeResult(state="auth_required")
    return ProbeResult(state="unreachable")
