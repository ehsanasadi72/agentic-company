"""Exercise the collector through real pytest subprocesses and corrupt receipts."""
import copy
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pytest_evidence import aggregate_status, pytest_configure as configure_evidence, run_pytest


@pytest.fixture(autouse=True)
def clean_child_options(monkeypatch):
    monkeypatch.delenv("PYTEST_ADDOPTS", raising=False)
    monkeypatch.setenv("PYTEST_DISABLE_PLUGIN_AUTOLOAD", "1")


def fixture(tmp_path, source, selector="test_case.py::test_case", *, runner=subprocess.run):
    (tmp_path / "test_case.py").write_text(source, encoding="utf-8")
    return run_pytest([selector], root=tmp_path, runner=runner)


def test_real_pass_requires_the_exact_node_and_all_three_phases(tmp_path):
    result = fixture(tmp_path, "def test_case():\n    assert 2 + 2 == 4\n")
    assert result["status"] == "PASS", result
    assert result["exit_code"] == result["reported_exit_code"] == 0
    assert result["selected_nodes"] == ["test_case.py::test_case"]
    assert result["counts"]["selected"] == result["counts"]["executed"] == result["counts"]["passed"] == 1
    assert [(p["phase"], p["outcome"]) for p in result["tests"][0]["phases"]] == [
        ("setup", "passed"), ("call", "passed"), ("teardown", "passed")]
    assert len(result["output_sha256"]) == 64


@pytest.mark.parametrize("source, expected, executed, xfailed", [
    ("import pytest\n@pytest.mark.skip(reason='private reason')\ndef test_case(): pass\n", "SKIPPED", 0, 0),
    ("import pytest\ndef test_case(): pytest.skip('private reason')\n", "SKIPPED", 1, 0),
    ("import pytest\n@pytest.mark.xfail(reason='private reason')\ndef test_case(): assert False\n", "SKIPPED", 1, 1),
    ("import pytest\n@pytest.mark.xfail(run=False, reason='private reason')\ndef test_case(): assert False\n", "SKIPPED", 0, 1),
])
def test_skips_and_expected_failures_are_never_pass(tmp_path, source, expected, executed, xfailed):
    result = fixture(tmp_path, source)
    assert result["status"] == expected, result
    assert result["counts"]["passed"] == 0
    assert result["counts"]["skipped"] == 1
    assert result["counts"]["executed"] == executed
    assert result["counts"]["xfailed"] == xfailed
    assert "private reason" not in json.dumps(result)


@pytest.mark.parametrize("strict", [False, True])
def test_unexpected_pass_is_not_a_verified_pass(tmp_path, strict):
    result = fixture(tmp_path, f"import pytest\n@pytest.mark.xfail(strict={strict})\ndef test_case(): pass\n")
    assert result["status"] == "FAIL", result
    assert result["counts"]["xpassed"] == result["counts"]["failed"] == 1
    assert result["counts"]["passed"] == 0


def test_parameterized_selector_reports_partial_when_one_case_skips(tmp_path):
    result = fixture(tmp_path, """import pytest
@pytest.mark.parametrize('value', [1, 2])
def test_case(value):
    if value == 2: pytest.skip('unavailable fixture')
    assert value == 1
""")
    assert result["status"] == "PARTIAL", result
    assert result["selected_nodes"] == ["test_case.py::test_case[1]", "test_case.py::test_case[2]"]
    assert result["counts"]["passed"] == result["counts"]["skipped"] == 1


def test_all_parameterized_cases_must_pass_and_exact_parameter_selector_stays_exact(tmp_path):
    source = "import pytest\n@pytest.mark.parametrize('value', [1, 2])\ndef test_case(value): assert value > 0\n"
    result = fixture(tmp_path, source)
    assert result["status"] == "PASS", result
    assert result["counts"]["passed"] == 2
    exact = fixture(tmp_path, source, "test_case.py::test_case[2]")
    assert exact["status"] == "PASS", exact
    assert exact["selected_nodes"] == ["test_case.py::test_case[2]"]


def test_collection_only_is_not_execution(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTEST_ADDOPTS", "--collect-only")
    result = fixture(tmp_path, "def test_case(): pass\n")
    assert result["status"] == "PARTIAL", result
    assert result["code"] == "TESTS_NOT_EXECUTED"
    assert result["counts"]["selected"] == result["counts"]["not_run"] == 1
    assert result["counts"]["executed"] == result["counts"]["passed"] == 0


def test_deselected_parameter_case_is_explicitly_incomplete(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTEST_ADDOPTS", "-k one")
    result = fixture(tmp_path, """import pytest
@pytest.mark.parametrize('value', [1, 2], ids=['one', 'two'])
def test_case(value): assert value > 0
""")
    assert result["status"] == "PARTIAL", result
    assert result["code"] == "TESTS_DESELECTED"
    assert result["deselected_nodes"] == ["test_case.py::test_case[two]"]
    assert result["counts"]["collected"] == 2


def test_entire_expected_node_deselected_cannot_pass(tmp_path, monkeypatch):
    monkeypatch.setenv("PYTEST_ADDOPTS", "-k not_case")
    result = fixture(tmp_path, "def test_case(): pass\n")
    assert result["status"] == "FAIL", result
    assert result["code"] == "EXPECTED_NODE_NOT_SELECTED"
    assert result["counts"]["selected"] == 0
    assert result["counts"]["deselected"] == 1


@pytest.mark.parametrize("phase, fixture_body, executed", [
    ("setup", "    raise RuntimeError('private setup content')\n    yield\n", 0),
    ("teardown", "    yield\n    raise RuntimeError('private teardown content')\n", 1),
])
def test_fixture_errors_fail_even_after_a_passing_call(tmp_path, phase, fixture_body, executed):
    result = fixture(tmp_path, "import pytest\n@pytest.fixture\ndef resource():\n" + fixture_body
                     + "def test_case(resource): pass\n")
    assert result["status"] == "FAIL", result
    assert result["counts"]["failed"] == result["counts"]["errors"] == 1
    assert result["counts"]["passed"] == 0
    assert result["counts"]["executed"] == executed
    assert any(p["phase"] == phase and p["outcome"] == "failed" for p in result["tests"][0]["phases"])
    assert "private " not in json.dumps(result)


def test_collection_failure_records_error_without_leaking_traceback(tmp_path):
    result = fixture(tmp_path, "raise RuntimeError('private import content')\n")
    assert result["status"] == "FAIL", result
    assert result["counts"]["errors"] >= 1
    assert result["counts"]["executed"] == 0
    assert "private import content" not in json.dumps(result)


def test_collection_skip_is_distinct_from_missing_test(tmp_path):
    result = fixture(tmp_path, "import pytest\npytest.skip('private module reason', allow_module_level=True)\n")
    assert result["status"] == "SKIPPED", result
    assert result["counts"]["collection_skipped"] == 1
    assert result["counts"]["executed"] == 0
    assert "private module reason" not in json.dumps(result)
    missing = fixture(tmp_path, "def test_other(): pass\n")
    assert missing["status"] == "FAIL"
    assert missing["code"] == "EXPECTED_NODE_NOT_SELECTED"


def test_node_ids_are_canonical_with_nested_pytest_root(tmp_path):
    nested = tmp_path / "apps/api"
    nested.mkdir(parents=True)
    (nested / "pytest.ini").write_text("[pytest]\n")
    (nested / "test_example.py").write_text("def test_example(): pass\n")
    result = run_pytest(["apps/api/test_example.py::test_example"], root=tmp_path)
    assert result["status"] == "PASS", result
    assert result["selected_nodes"] == ["apps/api/test_example.py::test_example"]


@pytest.mark.parametrize("tamper", ["malformed", "invocation", "selectors", "exit", "missing_phase", "unexpected_node"])
def test_corrupt_or_incomplete_receipts_never_pass(tmp_path, tamper):
    def runner(command, **kwargs):
        completed = subprocess.run(command, **kwargs)
        path = Path(command[command.index("--agentic-evidence-output") + 1])
        raw = json.loads(path.read_text())
        altered = copy.deepcopy(raw)
        if tamper == "invocation": altered["invocation_id"] = "stale-receipt"
        if tamper == "selectors": altered["selectors"] = ["test_other.py::test_other"]
        if tamper == "exit": altered["exit_code"] = 3
        if tamper == "missing_phase": altered["phases"] = altered["phases"][:-1]
        if tamper == "unexpected_node":
            altered["selected_nodes"] = altered["collected_nodes"] = ["test_other.py::test_other"]
        path.write_text("{" if tamper == "malformed" else json.dumps(altered))
        return completed
    result = fixture(tmp_path, "def test_case(): pass\n", runner=runner)
    assert result["status"] != "PASS", result
    assert result["code"] == ("TESTS_NOT_EXECUTED" if tamper == "missing_phase" else "EVIDENCE_INVALID")


def test_exit_zero_and_plausible_terminal_summary_are_not_execution_evidence(tmp_path):
    result = run_pytest(["test_example.py::test_example"], root=tmp_path,
        runner=lambda command, **kw: subprocess.CompletedProcess(command, 0, "1 passed in 0.01s\n", ""))
    assert result["status"] == "FAIL" and result["code"] == "EVIDENCE_MISSING"


def test_timeout_and_unavailable_python_have_explicit_nonpass_outcomes(tmp_path):
    def timeout(command, **kwargs):
        raise subprocess.TimeoutExpired(command, 120, output=b"private partial output")
    timed = run_pytest(["test_case.py::test_case"], root=tmp_path, runner=timeout)
    assert timed["status"] == "FAIL" and timed["code"] == "TIMEOUT"
    assert "private partial output" not in json.dumps(timed)
    unavailable = run_pytest(["test_case.py::test_case"], root=tmp_path, python=str(tmp_path / "missing-python"))
    assert unavailable["status"] == "NOT_RUN" and unavailable["code"] == "PYTEST_UNAVAILABLE"


def test_aggregate_status_never_promotes_partial_or_unrun_work():
    for statuses, expected in [([], "NOT_RUN"), (["PASS"], "PASS"), (["SKIPPED"], "SKIPPED"),
        (["NOT_RUN"], "NOT_RUN"), (["PASS", "SKIPPED"], "PARTIAL"),
        (["PASS", "NOT_RUN"], "PARTIAL"), (["PASS", "PARTIAL"], "PARTIAL"),
        (["FAIL", "NOT_RUN"], "FAIL")]:
        assert aggregate_status(statuses) == expected


def test_unsupported_distributed_collection_fails_before_registration():
    calls = []
    config = SimpleNamespace(getoption=lambda name, default=None: {
        "--agentic-evidence-output": "outcomes.json", "numprocesses": 4}.get(name, default),
        pluginmanager=SimpleNamespace(register=lambda *args: calls.append(args)))
    with pytest.raises(pytest.UsageError, match="serial invocation"):
        configure_evidence(config)
    assert calls == []
