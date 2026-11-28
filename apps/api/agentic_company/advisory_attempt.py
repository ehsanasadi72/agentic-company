"""Interpret the durable send fence used by consultation retries."""
import json


PRE_SEND_TRACE = '{"dispatch_phase":"prepared"}'
SETUP_ERRORS = frozenset({"MODEL_NOT_CONFIGURED", "CHECKPOINT_REQUIRES_POSTGRES", "CHECKPOINT_NOT_READY"})


def read_advisory_trace(trace_json: str | None) -> dict:
    try:
        trace = json.loads(trace_json) if trace_json else None
    except (TypeError, ValueError):
        return {}
    return trace if isinstance(trace, dict) else {}


def advisory_dispatch_phase(trace_json: str | None) -> str | None:
    phase = read_advisory_trace(trace_json).get("dispatch_phase")
    return phase if isinstance(phase, str) else None


def advisory_retry_is_proven_unsent(state: str, error_code: str | None, trace_json: str | None) -> bool:
    phase = advisory_dispatch_phase(trace_json)
    return phase == "prepared" or (phase is None and state == "blocked" and error_code in SETUP_ERRORS)
