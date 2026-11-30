"""Collect actual pytest outcomes without publishing captured output or tracebacks.

The module is both a serial pytest plugin and a subprocess adapter. Node IDs are relative
to the invocation root, even when pytest chooses a nested configuration root.
``executed`` counts selected tests with a call-phase report; ``skipped`` includes
expected failures. Setup/teardown errors fail the affected test, not just its phase.
"""
from __future__ import annotations

import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

SCHEMA = "agentic-company-pytest-evidence-v1"
MAX_REPORT_BYTES = 16 * 1024 * 1024
OUTCOMES = {"passed", "failed", "skipped"}
PHASES = {"setup", "call", "teardown"}


def pytest_addoption(parser):
    group = parser.getgroup("agentic-evidence")
    group.addoption("--agentic-evidence-output")
    group.addoption("--agentic-evidence-invocation")
    group.addoption("--agentic-evidence-root")


def pytest_configure(config):
    if config.getoption("--agentic-evidence-output"):
        if config.getoption("numprocesses", default=None):
            from pytest import UsageError
            raise UsageError("Structured pytest evidence requires a serial invocation; xdist aggregation is unsupported")
        config.pluginmanager.register(_Collector(config), "agentic-outcome-collector")


class _Collector:
    def __init__(self, config):
        self.config = config
        self.root = Path(config.getoption("--agentic-evidence-root") or os.getcwd()).resolve()
        self.collected = []
        self.deselected = []
        self.phases = []
        self.collection = []

    def node(self, node_id):
        path, separator, rest = node_id.partition("::")
        normalized = os.path.relpath(Path(self.config.rootpath) / path, self.root)
        return Path(normalized).as_posix() + (separator + rest if separator else "")

    def pytest_itemcollected(self, item):
        self.collected.append(self.node(item.nodeid))

    def pytest_deselected(self, items):
        self.deselected.extend(self.node(item.nodeid) for item in items)

    def pytest_collectreport(self, report):
        if report.outcome != "passed":
            self.collection.append({"node_id": self.node(report.nodeid), "outcome": report.outcome})

    def pytest_runtest_logreport(self, report):
        # Pytest labels strict XPASS as a failure without wasxfail. Inspect only
        # its fixed marker; neither that explanation nor any traceback is stored.
        strict_xpass = (report.when == "call" and report.outcome == "failed"
                        and str(report.longrepr).startswith("[XPASS(strict)]"))
        self.phases.append({"node_id": self.node(report.nodeid), "phase": report.when,
                            "outcome": report.outcome, "wasxfail": hasattr(report, "wasxfail"),
                            "strict_xpass": strict_xpass})

    def pytest_sessionfinish(self, session, exitstatus):
        report = {"schema": SCHEMA,
                  "invocation_id": self.config.getoption("--agentic-evidence-invocation"),
                  "root": str(self.root), "selectors": list(self.config.args),
                  "pytest_version": version("pytest"), "exit_code": int(exitstatus),
                  "collected_nodes": self.collected,
                  "selected_nodes": [self.node(item.nodeid) for item in session.items],
                  "deselected_nodes": self.deselected, "phases": self.phases,
                  "collection": self.collection}
        path = self.config.getoption("--agentic-evidence-output")
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(report, stream, sort_keys=True)
            stream.write("\n")


def aggregate_status(statuses):
    values = set(statuses)
    if "FAIL" in values:
        return "FAIL"
    if not values:
        return "NOT_RUN"
    if len(values) == 1:
        return values.pop()
    return "PARTIAL"


def _matches(selector, node):
    return (node == selector or node.startswith(selector + "[")
            or node.startswith(selector + "::") or node.startswith(selector.rstrip("/") + "/"))


def _empty_counts():
    return dict.fromkeys(("collected", "selected", "deselected", "executed", "passed", "failed",
                          "skipped", "xfailed", "xpassed", "not_run", "errors", "collection_skipped"), 0)


def _validate(raw, selectors, invocation_id, root, exit_code):
    fields = {"schema", "invocation_id", "root", "selectors", "pytest_version", "exit_code",
              "collected_nodes", "selected_nodes", "deselected_nodes", "phases", "collection"}
    if (not isinstance(raw, dict) or set(raw) != fields or raw["schema"] != SCHEMA
            or raw["invocation_id"] != invocation_id or raw["root"] != str(root.resolve())
            or raw["selectors"] != selectors or type(raw["exit_code"]) is not int
            or raw["exit_code"] != exit_code or not isinstance(raw["pytest_version"], str)
            or not raw["pytest_version"]):
        raise ValueError("Evidence identity mismatch")
    for key in ("collected_nodes", "selected_nodes", "deselected_nodes"):
        nodes = raw[key]
        if (not isinstance(nodes, list) or any(not isinstance(node, str) or not node for node in nodes)
                or len(nodes) != len(set(nodes))):
            raise ValueError("Invalid node inventory")
    collected, selected, deselected = (set(raw[key]) for key in (
        "collected_nodes", "selected_nodes", "deselected_nodes"))
    if selected & deselected or collected != selected | deselected:
        raise ValueError("Incomplete selection inventory")
    if any(not any(_matches(selector, node) for selector in selectors) for node in selected):
        raise ValueError("Unexpected selected node")
    if not isinstance(raw["phases"], list) or not isinstance(raw["collection"], list):
        raise ValueError("Invalid phase inventory")
    seen = set()
    for phase in raw["phases"]:
        if (not isinstance(phase, dict) or set(phase) != {"node_id", "phase", "outcome", "wasxfail", "strict_xpass"}
                or phase["node_id"] not in selected or phase["phase"] not in PHASES
                or phase["outcome"] not in OUTCOMES or type(phase["wasxfail"]) is not bool
                or type(phase["strict_xpass"]) is not bool):
            raise ValueError("Invalid phase")
        key = phase["node_id"], phase["phase"]
        if key in seen:
            raise ValueError("Duplicate phase")
        seen.add(key)
    for item in raw["collection"]:
        if (not isinstance(item, dict) or set(item) != {"node_id", "outcome"}
                or not isinstance(item["node_id"], str) or item["outcome"] not in {"failed", "skipped"}):
            raise ValueError("Invalid collection outcome")


def summarize(raw, *, selectors, invocation_id, root, exit_code):
    """Validate identity and derive a verdict from complete per-phase evidence."""
    _validate(raw, selectors, invocation_id, root, exit_code)
    counts = _empty_counts()
    for kind in ("collected", "selected", "deselected"):
        counts[kind] = len(raw[kind + "_nodes"])
    counts["errors"] = sum(item["outcome"] == "failed" for item in raw["collection"])
    counts["collection_skipped"] = sum(item["outcome"] == "skipped" for item in raw["collection"])
    tests = []
    for node in raw["selected_nodes"]:
        phases = [item for item in raw["phases"] if item["node_id"] == node]
        by_phase = {item["phase"]: item for item in phases}
        counts["executed"] += "call" in by_phase
        counts["errors"] += sum(item["outcome"] == "failed" and item["phase"] != "call" for item in phases)
        xfailed = any(item["wasxfail"] and item["outcome"] == "skipped" for item in phases)
        xpassed = any(item["strict_xpass"] or (item["wasxfail"] and item["outcome"] == "passed") for item in phases)
        counts["xfailed"] += xfailed
        counts["xpassed"] += xpassed
        if xpassed or any(item["outcome"] == "failed" for item in phases):
            outcome = "failed"
        elif any(item["outcome"] == "skipped" for item in phases):
            outcome = "skipped"
        elif set(by_phase) == PHASES and all(item["outcome"] == "passed" for item in phases):
            outcome = "passed"
        else:
            outcome = "not_run"
        counts[outcome] += 1
        tests.append({"node_id": node, "outcome": outcome, "xfailed": xfailed,
                      "xpassed": xpassed, "phases": phases})
    missing = [selector for selector in selectors
               if not any(_matches(selector, node) for node in raw["selected_nodes"])]
    collection_skip_only = bool(missing) and all(any(
        item["outcome"] == "skipped" and (_matches(item["node_id"], selector) or _matches(selector, item["node_id"]))
        for item in raw["collection"]) for selector in missing)
    required_deselected = [node for node in raw["deselected_nodes"]
                           if any(_matches(selector, node) for selector in selectors)]
    if counts["failed"] or counts["errors"]:
        status, code = "FAIL", "TEST_FAILED"
    elif missing and not collection_skip_only:
        status, code = "FAIL", "EXPECTED_NODE_NOT_SELECTED"
    # A function selector inside an import-skipped module yields pytest's
    # "not found" exit 4. The collection receipt explains that unavailable
    # selection; it is still unexecuted, never a successful gate.
    elif exit_code not in {0, 5} and not (exit_code == 4 and collection_skip_only):
        status, code = "FAIL", "PYTEST_EXIT_ERROR"
    elif counts["not_run"]:
        status, code = "PARTIAL", "TESTS_NOT_EXECUTED"
    elif required_deselected:
        status, code = "PARTIAL", "TESTS_DESELECTED"
    elif counts["skipped"] or counts["collection_skipped"]:
        status = "PARTIAL" if counts["passed"] else "SKIPPED"
        code = "TESTS_SKIPPED"
    elif counts["selected"] and counts["passed"] == counts["selected"] and exit_code == 0:
        status, code = "PASS", "OK"
    else:
        status, code = "NOT_RUN", "NO_TESTS_EXECUTED"
    return {"schema": SCHEMA, "invocation_id": invocation_id, "selectors": selectors,
            "pytest_version": raw["pytest_version"], "status": status, "code": code,
            "exit_code": exit_code, "reported_exit_code": raw["exit_code"], "counts": counts,
            "selected_nodes": raw["selected_nodes"], "deselected_nodes": raw["deselected_nodes"],
            "missing_selectors": missing, "tests": tests, "collection": raw["collection"]}


def _output_hash(stdout, stderr):
    def data(value):
        return value.encode("utf-8") if isinstance(value, str) else value or b""
    return hashlib.sha256(data(stdout) + b"\0" + data(stderr)).hexdigest()


def run_pytest(selectors, *, root: Path, python=sys.executable, runner=subprocess.run, timeout=120):
    """Run selected tests once. Missing/malformed evidence can never yield PASS."""
    selectors = list(selectors)
    if (not selectors or any(not isinstance(item, str) or not item or item.startswith("-")
                            or Path(item.split("::", 1)[0]).is_absolute()
                            or ".." in Path(item.split("::", 1)[0]).parts for item in selectors)
            or len(selectors) != len(set(selectors))):
        raise ValueError("Expected relative pytest selectors")
    root = Path(root).resolve()
    invocation_id = str(uuid4())
    result = {"schema": SCHEMA, "invocation_id": invocation_id, "selectors": selectors,
              "status": "FAIL", "code": "EVIDENCE_MISSING", "exit_code": None,
              "reported_exit_code": None, "counts": _empty_counts(), "selected_nodes": [],
              "deselected_nodes": [], "missing_selectors": selectors, "tests": [], "collection": []}
    with tempfile.TemporaryDirectory(prefix="agentic-pytest-") as directory:
        path = Path(directory) / "outcomes.json"
        command = [python, "-m", "pytest", "-q", "-p", "pytest_evidence",
                   "--agentic-evidence-output", str(path),
                   "--agentic-evidence-invocation", invocation_id,
                   "--agentic-evidence-root", str(root), *selectors]
        env = dict(os.environ)
        env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(Path(__file__).resolve().parent),
            str(root / "apps/api"), env.get("PYTHONPATH", "")]))
        try:
            completed = runner(command, cwd=root, env=env, capture_output=True, text=True,
                               timeout=timeout, check=False)
        except subprocess.TimeoutExpired as error:
            return {**result, "code": "TIMEOUT", "output_sha256": _output_hash(error.stdout, error.stderr)}
        except OSError:
            return {**result, "status": "NOT_RUN", "code": "PYTEST_UNAVAILABLE"}
        output_sha = _output_hash(getattr(completed, "stdout", None), getattr(completed, "stderr", None))
        result.update(exit_code=completed.returncode, output_sha256=output_sha)
        if not path.exists():
            return result
        try:
            if path.is_symlink() or path.stat().st_size > MAX_REPORT_BYTES:
                raise ValueError("Invalid evidence file")
            raw = json.loads(path.read_bytes())
            evidence = summarize(raw, selectors=selectors, invocation_id=invocation_id,
                                 root=root, exit_code=completed.returncode)
            return {**evidence, "output_sha256": output_sha}
        except (OSError, ValueError, TypeError, KeyError):
            return {**result, "code": "EVIDENCE_INVALID"}
