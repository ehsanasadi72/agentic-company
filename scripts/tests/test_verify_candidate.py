"""Check candidate command order with isolated executables, never Docker/model work."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "verify_candidate.sh"


def candidate(tmp_path, *, fail_step="", modules=True, mode="--unit"):
    root = tmp_path / "candidate"
    (root / "scripts").mkdir(parents=True)
    (root / "apps/api").mkdir(parents=True)
    (root / "apps/web").mkdir(parents=True)
    if modules:
        (root / "apps/web/node_modules").mkdir()
    shutil.copy2(SCRIPT, root / "scripts/verify_candidate.sh")
    binaries = tmp_path / "bin"
    binaries.mkdir()
    log = tmp_path / "commands.jsonl"
    for name in ("python", "npm", "docker"):
        stub = binaries / name
        stub.write_text(f"#!{sys.executable}\n" + '''import json, os, pathlib, sys
name = pathlib.Path(sys.argv[0]).name
with open(os.environ['CANDIDATE_TEST_LOG'], 'a') as log:
    log.write(json.dumps({'name': name, 'args': sys.argv[1:], 'cwd': os.getcwd()}) + '\\n')
if sys.argv[1:] == ['-']: sys.stdin.read()
step = 'backend' if name == 'python' and pathlib.Path.cwd().name == 'api' else (
    'scripts' if name == 'python' and 'scripts/tests' in sys.argv else (
    'web' if name == 'npm' and sys.argv[1:] == ['test'] else (
    'build' if name == 'npm' and sys.argv[1:] == ['run', 'build'] else name)))
raise SystemExit(9 if step == os.environ.get('CANDIDATE_TEST_FAIL') or name == 'docker' else 0)
''')
        stub.chmod(0o755)
    completed = subprocess.run(["bash", "scripts/verify_candidate.sh", mode], cwd=root,
        env={**os.environ, "PATH": str(binaries) + os.pathsep + os.environ["PATH"],
             "CANDIDATE_TEST_LOG": str(log), "CANDIDATE_TEST_FAIL": fail_step},
        capture_output=True, text=True, timeout=30, check=False)
    calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
    return completed, calls


def test_unit_candidate_runs_web_tests_before_build_without_claiming_skipped_gates(tmp_path):
    completed, calls = candidate(tmp_path)
    assert completed.returncode == 0, completed.stderr
    assert [(call["name"], call["args"]) for call in calls] == [
        ("python", ["-"]), ("python", ["-m", "pytest", "-q", "tests"]),
        ("python", ["-m", "pytest", "-q", "scripts/tests"]),
        ("npm", ["test"]), ("npm", ["run", "build"])]
    assert calls[-1]["cwd"].endswith("apps/web")
    assert "unexecuted checks are not PASS evidence" in completed.stdout
    assert "Unit/build PASS" not in completed.stdout
    assert "Docker, model provider and production remain untested" in completed.stdout


@pytest.mark.parametrize("step, expected_calls", [("backend", 2), ("scripts", 3), ("web", 4), ("build", 5)])
def test_candidate_fails_fast_at_each_test_or_build_step(tmp_path, step, expected_calls):
    completed, calls = candidate(tmp_path, fail_step=step)
    assert completed.returncode == 9
    assert len(calls) == expected_calls
    assert "test commands plus build completed" not in completed.stdout
    assert all(call["name"] != "docker" for call in calls)


def test_missing_web_dependencies_and_invalid_mode_cannot_report_completion(tmp_path):
    completed, calls = candidate(tmp_path, modules=False)
    assert completed.returncode == 2
    assert all(call["name"] != "npm" for call in calls)
    assert "Missing frontend modules" in completed.stderr
    other = tmp_path / "other"
    other.mkdir()
    invalid, calls = candidate(other, mode="--release")
    assert invalid.returncode == 2 and calls == []
