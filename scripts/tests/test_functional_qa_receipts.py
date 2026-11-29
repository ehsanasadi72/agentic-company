"""Pytest JUnit accounting is separate from sandbox shell output."""
import importlib.util
import stat
import subprocess
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "functional_qa_sandbox", Path(__file__).resolve().parents[1] / "functional_qa_sandbox.py"
)
qa = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(qa)


def test_junit_counts_and_malformed_report(tmp_path):
    file = tmp_path / "results.xml"
    file.write_text(
        '<testsuites><testsuite tests="4" failures="1" errors="0" skipped="1">'
        '</testsuite></testsuites>'
    )
    counts = qa.parse_junit_receipt(file)
    assert counts["tests_collected"] == 4
    assert counts["tests_passed"] == 2
    assert counts["tests_failed"] == 1
    assert counts["tests_skipped"] == 1
    assert len(counts["result_sha256"]) == 64
    file.write_text('<testsuite tests="1" failures="9" errors="0" skipped="0"/>')
    assert qa.parse_junit_receipt(file) is None
    file.write_text("<untrusted/>")
    assert qa.parse_junit_receipt(file) is None


def test_missing_results_never_reports_pass(tmp_path):
    from test_functional_qa_sandbox import prepare, image_ok
    m = prepare(tmp_path)

    def simulate(*args, **kwargs):
        if args[0][1] == "image":
            return image_ok()
        mounts = [flag for flag in args[0] if "dst=/qa-results" in flag]
        assert len(mounts) == 1
        assert mounts[0].endswith(",dst=/qa-results/results.xml")
        host_file = Path(mounts[0].removeprefix("type=bind,src=").split(",dst=")[0])
        assert host_file.is_file()
        assert stat.S_IMODE(host_file.parent.stat().st_mode) == 0o700
        assert stat.S_IMODE(host_file.stat().st_mode) == 0o666
        assert "--log-driver=none" in args[0]
        assert "--ulimit=fsize=33554432:33554432" in args[0]
        assert "--junitxml=/qa-results/results.xml" in args[0]
        return subprocess.CompletedProcess([], 0, "", "")

    with patch.object(qa.subprocess, "run", side_effect=simulate):
        report = qa.run(m, tmp_path, capture_counts=True)
    assert report["status"] == "blocked"
    assert report["functional_tests"] == "not_run"
    assert report["error_code"] == "QA_TEST_COUNTS_NOT_VERIFIED"
    assert report["release_ready"] is False


def test_junit_symlink_rejected(tmp_path):
    original = tmp_path / "real.xml"
    original.write_text('<testsuite tests="1" failures="0" errors="0" skipped="0"/>')
    link = tmp_path / "link.xml"
    link.symlink_to(original)
    assert qa.parse_junit_receipt(link) is None
