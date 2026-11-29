"""The local restore harness must never clean up or reuse an unrelated project."""
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import smoke_private_server as rehearsal


def _prepare(monkeypatch, tmp_path, *, outcome):
    calls = []

    class Disposable:
        def __init__(self, name):
            self.name = name

        def compose(self, *args, **kwargs):
            calls.append((self.name, args))

        def require_local_context(self):
            return None

    monkeypatch.setattr(rehearsal, "ROOT", tmp_path)
    monkeypatch.setattr(rehearsal, "source_revision", lambda: "a" * 40)
    monkeypatch.setattr(rehearsal.secrets, "token_hex", lambda _: "123456789abc")
    monkeypatch.setattr(rehearsal.subprocess, "check_output", lambda *a, **kw: "")
    monkeypatch.setattr(rehearsal.subprocess, "run", lambda *a, **kw: calls.append(("image", a[0])))
    monkeypatch.setattr(rehearsal, "configure", lambda name, *a, **kw: Disposable(name))
    def acceptance(*args, **kwargs):
        if outcome:
            raise outcome
    monkeypatch.setattr(rehearsal, "acceptance", acceptance)
    monkeypatch.setattr(sys, "argv", ["smoke_private_server.py", "--confirm", "DISPOSABLE_LOCAL"])
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    return calls


def test_local_rehearsal_stops_and_preserves_failed_disposable_projects(monkeypatch, tmp_path):
    calls = _prepare(monkeypatch, tmp_path, outcome=KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        rehearsal.main()
    assert len([args for _, args in calls if args == ("stop",)]) == 2
    assert not any(args[:1] == ("down",) for _, args in calls)
    assert not any(name == "image" for name, _ in calls)


def test_successful_local_rehearsal_cleans_only_its_generated_projects(monkeypatch, tmp_path):
    calls = _prepare(monkeypatch, tmp_path, outcome=None)
    rehearsal.main()
    downs = [(name, args) for name, args in calls if args[:1] == ("down",)]
    assert len(downs) == 2
    assert all(name.startswith("agentic-company-pilot-local-123456789abc-") for name, _ in downs)
    assert len([name for name, _ in calls if name == "image"]) == 2


def test_nonlocal_docker_context_fails_before_start_or_cleanup(monkeypatch, tmp_path):
    calls = _prepare(monkeypatch, tmp_path, outcome=None)

    class RemoteDeployment:
        def require_local_context(self):
            raise ValueError("Deployment requires local Docker")

    monkeypatch.setattr(rehearsal, "configure", lambda *a, **kw: RemoteDeployment())
    with pytest.raises(ValueError, match="local Docker"):
        rehearsal.main()
    assert calls == []
