import json
from pathlib import Path
import stat
import subprocess
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import eval_harness as harness  # noqa: E402


def test_manifest_rejects_arbitrary_commands_and_duplicate_ids(tmp_path):
    manifest, _ = harness.load_manifest()
    altered = json.loads(json.dumps(manifest))
    altered["scenarios"][0]["test"] = "apps/api/tests/test_safe.py::test_ok; echo hidden"
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(altered))
    with pytest.raises(ValueError, match="selector"):
        harness.load_manifest(path)
    altered["scenarios"][0]["test"] = manifest["scenarios"][0]["test"]
    altered["scenarios"][1]["id"] = altered["scenarios"][0]["id"]
    path.write_text(json.dumps(altered))
    with pytest.raises(ValueError, match="Duplicate"):
        harness.load_manifest(path)


def test_fixture_pass_cannot_turn_unrun_real_provider_into_full_pass(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    directory = tmp_path / "apps/api/tests"
    directory.mkdir(parents=True)
    (directory / "test_one.py").write_text("def test_one(): pass\n")
    manifest = {"dataset_version": "fixture_v1", "scenarios": [
        {"id": "FIXTURE", "kind": "fixture", "test": "apps/api/tests/test_one.py::test_one"},
        {"id": "REAL", "kind": "real_provider", "reason": "No paid acceptance"}]}
    calls = []

    def runner(command, **kwargs):
        calls.append(command)
        assert kwargs["timeout"] == 120 and kwargs["capture_output"]
        return subprocess.run(command, **kwargs)

    report = harness.evaluate(manifest, "a" * 64, "b" * 40, runner=runner, root=tmp_path)
    assert report["overall"] == "PARTIAL"
    assert [item["status"] for item in report["scenarios"]] == ["PASS", "NOT_RUN"]
    assert len(calls) == 1 and calls[0][-1] == manifest["scenarios"][0]["test"]
    assert report["scenarios"][0]["execution"]["counts"]["passed"] == 1


def test_terminal_pass_text_without_receipt_is_a_failure(tmp_path):
    manifest = {"dataset_version": "fixture_v1", "scenarios": [
        {"id": "FIXTURE", "kind": "fixture", "test": "apps/api/tests/test_one.py::test_one"}]}
    report = harness.evaluate(manifest, "a" * 64, "b" * 40, root=tmp_path,
        runner=lambda *a, **kw: SimpleNamespace(returncode=0, stdout="1 passed, 1 skipped in 0.01s\n", stderr=""))
    assert report["overall"] == "FAIL"
    assert report["scenarios"][0]["reason"] == "EVIDENCE_MISSING"


def test_failure_or_timeout_is_not_reported_as_pass():
    manifest = {"dataset_version": "fixture_v1", "scenarios": [
        {"id": "FIXTURE", "kind": "fixture", "test": "apps/api/tests/test_one.py::test_one"}]}
    failed = harness.evaluate(manifest, "a" * 64, "b" * 40,
        runner=lambda *a, **kw: SimpleNamespace(returncode=1, stdout="1 failed in 0.01s\n", stderr=""))
    assert failed["overall"] == "FAIL" and failed["scenarios"][0]["status"] == "FAIL"

    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], 120)

    expired = harness.evaluate(manifest, "a" * 64, "b" * 40, runner=timeout)
    assert expired["overall"] == "FAIL" and expired["scenarios"][0]["reason"] == "TIMEOUT"


def test_private_report_is_exclusive(tmp_path):
    path = tmp_path / "private" / "evidence.json"
    harness.write_private({"overall": "PARTIAL"}, path)
    assert stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    with pytest.raises(FileExistsError):
        harness.write_private({"overall": "PASS"}, path)
    assert json.loads(path.read_text())["overall"] == "PARTIAL"


def test_private_corpus_gate_keeps_provider_unrun_and_omits_document_text(tmp_path):
    dataset = tmp_path / "corpus.json"
    manifest = {"dataset_version": "fixture_v1", "scenarios": [
        {"id": "REAL", "kind": "real_provider", "reason": "No paid acceptance"}]}
    calls = []

    def corpus_runner(path):
        calls.append(path)
        return {"execution_kind": "local_repository_corpus", "status": "FAIL",
                "query_count": 10, "dataset_sha256": "a" * 64,
                "corpus_sha256": "b" * 64, "precision_at_5": 0.9,
                "recall_at_5": 0.9, "cases": [{"query": "private source text"}]}

    report = harness.evaluate(manifest, "c" * 64, "d" * 40,
        knowledge_dataset=dataset, corpus_runner=corpus_runner)
    assert calls == [dataset] and report["overall"] == "FAIL"
    assert [item["status"] for item in report["scenarios"]] == ["NOT_RUN", "FAIL"]
    assert "private source text" not in json.dumps(report)
    with pytest.raises(ValueError, match="absolute"):
        harness.evaluate(manifest, "c" * 64, "d" * 40,
            knowledge_dataset=Path("relative.json"), corpus_runner=corpus_runner)
