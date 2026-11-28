"""Every worker must carry the configured DB identity into its first connection."""

from importlib import import_module

import pytest


WORKER_MODULES = (
    "mission_worker", "qa_worker", "task_delivery_worker", "task_dispatcher",
    "patch_snapshot_worker", "patch_model_worker", "task_interaction_worker",
    "mission_task_worker", "collaboration_worker",
)


class StoppedBeforeConnection(Exception):
    pass


@pytest.mark.parametrize("module_name", WORKER_MODULES)
def test_worker_propagates_expected_role_before_starting(module_name, monkeypatch):
    module = import_module(f"agentic_company.{module_name}")
    seen = []
    monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", f"agentic_company_{module_name}")
    monkeypatch.setattr(module, "resolve_database_url", lambda *args: "postgresql://fixture")

    def stop(url, *, expected_role=None):
        seen.append((url, expected_role))
        raise StoppedBeforeConnection

    monkeypatch.setattr(module, "make_session_factory", stop)
    with pytest.raises(StoppedBeforeConnection):
        module.main.__wrapped__()
    assert seen == [("postgresql://fixture", f"agentic_company_{module_name}")]


def test_git_worker_propagates_expected_role(tmp_path, monkeypatch):
    module = import_module("agentic_company.worker")
    seen = []
    monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_git")

    def stop(url, *, expected_role=None):
        seen.append((url, expected_role))
        raise StoppedBeforeConnection

    monkeypatch.setattr(module, "make_session_factory", stop)
    with pytest.raises(StoppedBeforeConnection):
        module.GitWorker("postgresql://fixture", tmp_path)
    assert seen == [("postgresql://fixture", "agentic_company_git")]


def test_heartbeat_uses_same_expected_role(monkeypatch):
    module = import_module("agentic_company.worker_observation")
    seen = []
    monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_git")
    monkeypatch.setattr(module, "database_url", lambda: "postgresql://fixture")

    def stop(url, *, expected_role=None):
        seen.append((url, expected_role))
        raise StoppedBeforeConnection

    monkeypatch.setattr(module, "make_session_factory", stop)
    decorated = module.observed_worker("git")(lambda: None)
    with pytest.raises(StoppedBeforeConnection):
        decorated()
    assert seen == [("postgresql://fixture", "agentic_company_git")]
