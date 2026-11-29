"""Evaluation evidence distinguishes local fixtures from unrun live gates."""
import json
from pathlib import Path
import subprocess
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import evaluate_platform as evaluation


def test_manifest_pins_approved_tests_and_dataset():
    manifest, config_sha, dataset_sha = evaluation.load_manifest()
    assert manifest["version"] == "platform-cases-v2"
    assert len(manifest["fixture_cases"]) == 13 and len(manifest["live_cases"]) == 4
    previous, _, _ = evaluation.load_manifest(evaluation.ROOT / "evals/platform_cases_v1.json")
    assert previous["version"] == "platform-cases-v1" and len(previous["fixture_cases"]) == 6
    assert len(config_sha) == len(dataset_sha) == 64
    assert config_sha != dataset_sha


def test_evaluation_cannot_promote_live_cases_and_records_fixture_failure():
    manifest, _, _ = evaluation.load_manifest()
    calls = []
    def run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 1 if len(calls) == 2 else 0)
    results = evaluation.evaluate(manifest, python="python-test", run=run)
    assert len(calls) == 13
    assert calls[0][0][:3] == ["python-test", "-m", "pytest"]
    assert all(call[1]["timeout"] == 120 and call[1]["capture_output"] for call in calls)
    assert [row["status"] for row in results[:3]] == ["PASS", "FAIL", "PASS"]
    assert all(row["status"] == "NOT_RUN" and row["kind"] == "live" for row in results[13:])


def test_unapproved_node_and_duplicate_case_are_rejected(tmp_path):
    manifest, _, _ = evaluation.load_manifest()
    manifest["fixture_cases"][0]["test_node"] = "apps/api/tests/test_security.py::other"
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(manifest))
    with pytest.raises(evaluation.EvaluationError, match="Unapproved fixture"):
        evaluation.load_manifest(path)


def test_report_is_private_and_cannot_overwrite(tmp_path):
    report = {"source_sha": "a" * 40, "started_at": "2026-11-15T06:45:00Z", "overall": "PARTIAL"}
    path = evaluation.write_report(report, tmp_path / "evidence")
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    assert json.loads(path.read_text())["overall"] == "PARTIAL"
    with pytest.raises(FileExistsError):
        evaluation.write_report(report, path.parent)
