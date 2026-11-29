"""A heartbeat proves a recent process observation, not job or provider health."""
import functools
import logging
import os
import threading
import time
from agentic_company.db import make_session_factory
from agentic_company.secrets import database_url, read_secret
from agentic_company.ux_models import WorkerObservationRow

KINDS = ("dispatcher", "git", "planner", "snapshot", "patch_model", "chat_model", "executor", "static_qa", "advisor", "task_coordinator", "task_delivery", "interactions")


def record(factory, kind, configuration, *, now=None):
    if kind not in KINDS or configuration not in {"configured", "missing", "unknown", "not_required"}:
        raise ValueError("Invalid worker observation")
    with factory.begin() as session:
        row = session.get(WorkerObservationRow, kind)
        if row is None:
            session.add(WorkerObservationRow(kind=kind, seen_at=int(time.time() if now is None else now), model_configuration=configuration))
        else:
            row.seen_at = int(time.time() if now is None else now)
            row.model_configuration = configuration


def observation_state(row, now):
    if row is None:
        return "never_observed"
    return "observed_recently" if -5 <= now - row.seen_at <= 45 else "stale"


def observed_worker(kind, model_prefix=None):
    def decorate(function):
        @functools.wraps(function)
        def run(*args, **kwargs):
            engine, factory = make_session_factory(database_url(), expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
            stop = threading.Event()
            def heartbeat():
                while not stop.is_set():
                    try:
                        configuration = "unknown" if kind == "chat_model" else "not_required"
                        if model_prefix:
                            key = read_secret(model_prefix + "_API_KEY")
                            configuration = "configured" if os.getenv(model_prefix + "_MODEL") and key and key != "NOT_CONFIGURED" else "missing"
                        record(factory, kind, configuration)
                    except Exception:
                        # Observation failure must neither leak credentials nor mark a worker ready.
                        logging.getLogger(__name__).warning("Worker observation unavailable")
                    stop.wait(15)
            thread = threading.Thread(target=heartbeat, daemon=True)
            thread.start()
            try:
                return function(*args, **kwargs)
            finally:
                stop.set(); thread.join(timeout=5); engine.dispose()
        return run
    return decorate
