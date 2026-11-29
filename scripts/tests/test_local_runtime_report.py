import io
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import local_runtime_report as diagnostic


def test_unversioned_database_and_unlabelled_image_are_not_claimed_equal(monkeypatch):
    def command(args):
        if args[:2] == ["git", "rev-parse"]:
            return "a" * 40
        if args[:2] == ["git", "status"]:
            return ""
        if args[:2] == ["docker", "inspect"]:
            return json.dumps("sha256:" + "b" * 64) + ' "unreleased"'
        return "unversioned|160"

    class Response(io.BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *_):
            self.close()

    monkeypatch.setattr(diagnostic, "command", command)
    monkeypatch.setattr(diagnostic.urllib.request, "urlopen", lambda *a, **kw: Response(
        b'{"components":{"schemas":{"AgentCreate":{"properties":{}}}}}'))
    result = diagnostic.report()
    assert result["database_schema"] == "unversioned"
    assert result["task_title_limit"] == 160
    assert result["runtime_matches_source"] == "unknown"
    assert result["agent_enabled_field"] is False


def test_observation_failure_is_unknown(monkeypatch):
    def fail(*_args):
        raise OSError("private details")
    monkeypatch.setattr(diagnostic, "command", fail)
    monkeypatch.setattr(diagnostic.urllib.request, "urlopen", fail)
    result = diagnostic.report()
    assert result["database_schema"] == "unknown"
    assert result["agent_enabled_field"] == "unknown"
    assert "private details" not in json.dumps(result)


def test_extracted_source_does_not_report_parent_git_revision(monkeypatch):
    monkeypatch.setattr(diagnostic, "local_git_checkout", lambda _root: False)

    def command(args):
        assert args[0] != "git"
        raise OSError("No test services")

    monkeypatch.setattr(diagnostic, "command", command)
    monkeypatch.setattr(diagnostic.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(b"{}"))
    result = diagnostic.report()
    assert result["source_revision"] is None
    assert result["source_dirty"] is None
    assert result["runtime_matches_source"] == "unknown"


def test_worker_and_web_revisions_must_match_alongside_api(monkeypatch):
    sha = "a" * 40
    inventory = {"db":{"image_id":"db","revision":None,"status":"running"}}
    for name in ("api", "web", "worker"):
        inventory[name] = {"image_id":name,"revision":sha,"status":"running"}

    def command(args):
        if args[:2] == ["git", "rev-parse"]:
            return sha
        if args[:2] == ["git", "status"]:
            return ""
        if args[-1] == "heads":
            return "site_registry (head)"
        if args[-1].startswith("SELECT version_num"):
            return "site_registry"
        return "alembic_version|400"

    monkeypatch.setattr(diagnostic, "service_report", lambda: ("agentic-company-local", inventory))
    monkeypatch.setattr(diagnostic, "command", command)
    monkeypatch.setattr(diagnostic.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(b"{}"))
    assert diagnostic.report()["runtime_matches_source"] is True
    assert diagnostic.report()["database_matches_api"] is True

    inventory["worker"]["revision"] = "b" * 40
    assert diagnostic.report()["runtime_matches_source"] is False
    inventory["worker"]["revision"] = sha
    inventory["web"]["status"] = "exited"
    assert diagnostic.report()["runtime_matches_source"] is False
