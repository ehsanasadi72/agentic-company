"""Optional HTTPS delivery of the latest private-server watch state."""

import hashlib
import json
import re
import secrets
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def watch_delivery(url, project, report, blocked_checks, previous):
    try:
        parsed = urlsplit(url)
        port = parsed.port
    except ValueError:
        raise ValueError("Set a valid HTTPS alert receiver URL") from None
    if (
        parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
        or parsed.fragment or port == 0 or any(char.isspace() or ord(char) < 32 for char in url)
    ):
        raise ValueError("Set a valid HTTPS alert receiver URL without userinfo or a fragment")

    revision = report.get("source_revision")
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        revision = None
    pending = report.get("work", {}).get("unknown_runs_with_reservation")
    state = {
        "event": "AGENTIC_COMPANY_RUNTIME_STATUS",
        "project": project,
        "source_revision": revision,
        "blocked_checks": blocked_checks,
        "model_reservations_pending": None if pending is None else pending > 0,
    }
    fingerprint = hashlib.sha256(
        json.dumps([url, state], sort_keys=True).encode()
    ).hexdigest()
    if isinstance(previous, dict) and previous.get("fingerprint") == fingerprint:
        payload = previous.get("payload")
        if (
            not isinstance(payload, dict)
            or any(payload.get(key) != value for key, value in state.items())
            or not isinstance(payload.get("event_id"), str)
            or not re.fullmatch(r"[0-9a-f]{32}", payload["event_id"])
            or not isinstance(payload.get("created_at"), str)
        ):
            raise ValueError("Runtime watch delivery snapshot is malformed")
        # Rebuild the payload from the allowlist before sending persisted state.
        return {
            "fingerprint": fingerprint,
            "payload": {**state, "event_id": payload["event_id"], "created_at": payload["created_at"]},
            "delivered": previous.get("delivered") is True,
        }
    payload = {**state, "event_id": secrets.token_hex(16), "created_at": report["created_at"]}
    return {"fingerprint": fingerprint, "payload": payload, "delivered": False}


def send_watch_status(url, payload):
    request = Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json", "Idempotency-Key": payload["event_id"]},
    )
    opener = build_opener(ProxyHandler({}), NoRedirect())
    try:
        with opener.open(request, timeout=5) as response:
            return 200 <= response.status < 300
    except (OSError, ValueError):
        return False
