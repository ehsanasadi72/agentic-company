"""No real Docker invocation in CI: validate controls, error paths and gating."""
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

SPEC = importlib.util.spec_from_file_location(
    "functional_qa_sandbox", Path(__file__).resolve().parents[1] / "functional_qa_sandbox.py"
)
qa = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(qa)


def prepare(tmp_path):
    source = b"def add(a,b): return a+b\n"
    test = b"from src.calc import add\ndef test_add(): assert add(1,2)==3\n"
    (tmp_path / "src").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "src/calc.py").write_bytes(source)
    (tmp_path / "tests/test_calc.py").write_bytes(test)
    manifest = {
        "execution_id": "execution-0001", "mission_id": "mission-0001",
        "workspace_id": "workspace-0001", "recipe": "pytest",
        "artifact": "src/calc.py",
        "files": [
            {"path": "src/calc.py", "sha256": qa.sha(source)},
            {"path": "tests/test_calc.py", "sha256": qa.sha(test)}
        ]
    }
    return manifest


def image_ok():
    return subprocess.CompletedProcess([], 0, "sha256:" + "a" * 64 + "\n", "")


def test_snapshot_contains_only_selected_hashed_bytes(tmp_path):
    manifest = prepare(tmp_path)
    (tmp_path / ".env").write_text("secret")
    stage = tmp_path / "stage"
    stage.mkdir()
    digest = qa.snapshot(tmp_path, manifest, stage)
    assert len(digest) == 64
    assert (stage / "src/calc.py").read_bytes() == (tmp_path / "src/calc.py").read_bytes()
    assert (stage / "tests/test_calc.py").is_file()
    assert not (stage / ".env").exists()


@pytest.mark.parametrize("receipt", [False, True], ids=["source", "receipt"])
def test_nonregular_file_is_rejected_without_waiting(tmp_path, monkeypatch, receipt):
    path = tmp_path / ("results.xml" if receipt else "calc.py")
    os.mkfifo(path)
    original_open = os.open

    def checked_open(file, flags, *args, **kwargs):
        if file in (path, path.name):
            assert flags & os.O_NONBLOCK
        return original_open(file, flags, *args, **kwargs)

    monkeypatch.setattr(qa.os, "open", checked_open)
    if receipt:
        assert qa.parse_junit_receipt(path) is None
    else:
        with pytest.raises(qa.SandboxInputError, match="INVALID_SOURCE_TYPE_OR_SIZE"):
            qa.read_exact(tmp_path, path.name)


def test_hash_change_blocks_execution_before_docker(tmp_path):
    manifest = prepare(tmp_path)
    (tmp_path / "src/calc.py").write_text("tampered")
    with patch.object(qa.subprocess, "run") as docker:
        result = qa.run(manifest, tmp_path)
    assert result["error_code"] == "SOURCE_CHANGED"
    docker.assert_not_called()


@pytest.mark.parametrize("unsafe", [
    "../secret.py", "/etc/passwd", "src/.env", ".git/config.py",
    "tests/../other.py", "src//other.py", "src/./a.py",
    "src/link\\escape.py", "src/unexpected.sh", "src/node_modules/mod.py",
])
def test_path_policy(unsafe):
    with pytest.raises(qa.SandboxInputError):
        qa.checked_relative(unsafe)


def test_symlink_file_and_directory_cannot_be_read(tmp_path):
    m = prepare(tmp_path)
    path = tmp_path / "src/calc.py"
    path.unlink()
    path.symlink_to(tmp_path / "tests/test_calc.py")
    assert qa.run(m, tmp_path)["status"] == "blocked"
    path.unlink()
    (tmp_path / "src").rmdir()
    (tmp_path / "src").symlink_to(tmp_path / "tests", target_is_directory=True)
    assert qa.run(m, tmp_path)["status"] == "blocked"


def test_no_tests_and_duplicate_files_blocked(tmp_path):
    m = prepare(tmp_path)
    m["files"][1] = m["files"][0].copy()
    assert qa.run(m, tmp_path)["error_code"] == "DUPLICATE_SOURCE"
    m["files"][1] = {"path": "src/other.py", "sha256": qa.sha(b"pass\n")}
    (tmp_path / "src/other.py").write_bytes(b"pass\n")
    assert qa.run(m, tmp_path)["error_code"] == "TEST_AND_ARTIFACT_REQUIRED"


def test_exact_docker_policy_enforced(tmp_path):
    command = qa.docker_command("agentic-company-qa-test", "sha256:" + "1" * 64, tmp_path)
    assert "--network=none" in command
    assert "--read-only" in command
    assert "--pull=never" in command
    assert "--cap-drop=ALL" in command
    assert "--security-opt=no-new-privileges" in command
    assert "--user=65534:65534" in command
    assert any("dst=/src,readonly" in x for x in command)
    assert "--entrypoint=/usr/local/bin/python" in command
    assert command[-6:] == ["-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]
    assert all("DATABASE_URL" not in x and "TOKEN" not in x for x in command)


@pytest.mark.parametrize("exit_code,state,tests", [
    (0, "passed", "passed"), (1, "failed", "failed"),
    (5, "blocked", "not_run"), (125, "blocked", "not_run"),
])
def test_sandbox_exit_is_the_only_functional_verdict(tmp_path, exit_code, state, tests):
    m = prepare(tmp_path)
    def docker(*args, **_kwargs):
        if args[0][1] == "image":
            return image_ok()
        return subprocess.CompletedProcess([], exit_code, "", "")
    with patch.object(qa.subprocess, "run", side_effect=docker):
        report = qa.run(m, tmp_path)
    assert report["status"] == state
    assert report["functional_tests"] == tests
    assert report["release_ready"] is False
    assert report["sandbox_image_id"] == "sha256:" + "a" * 64
    assert len(report["snapshot_sha256"]) == 64


def test_missing_prebuilt_image_never_runs_source(tmp_path):
    m = prepare(tmp_path)
    with patch.object(qa.subprocess, "run",
                      return_value=subprocess.CompletedProcess([], 1, "", "")) as stub:
        report = qa.run(m, tmp_path)
    assert report["status"] == "blocked"
    assert report["error_code"] == "SANDBOX_IMAGE_UNAVAILABLE"
    stub.assert_called_once()


def test_required_gvisor_cannot_fall_back_to_the_default_runtime(tmp_path):
    manifest = prepare(tmp_path)
    with patch.object(qa.subprocess, "run", side_effect=[
            image_ok(), subprocess.CompletedProcess([], 125, "", "")]) as stub:
        report = qa.run(manifest, tmp_path, capture_counts=True, require_gvisor=True)
    assert report["status"] == "blocked"
    assert report["error_code"] == "GVISOR_ISOLATION_UNAVAILABLE"
    assert len(stub.call_args_list) == 2
    command = stub.call_args_list[1].args[0]
    assert "--runtime=runsc" in command and f"--security-opt=seccomp={qa.GVISOR_SECCOMP}" in command
    assert command[command.index("-I"):command.index("-m")] == ["-I", "-S", "-c", qa.GVISOR_PRECHECK]
    profile = json.loads(qa.GVISOR_SECCOMP.read_text())
    assert profile["syscalls"] == [{"names": ["clone", "clone3", "fork", "vfork"], "action": "SCMP_ACT_ERRNO"}]
    assert "--network=none" in command and "--read-only" in command


def test_timeout_kills_named_docker_container(tmp_path):
    m = prepare(tmp_path)
    commands = []
    def docker(*args, **_kwargs):
        commands.append(args[0])
        if args[0][1] == "image":
            return image_ok()
        if args[0][1] == "run":
            raise subprocess.TimeoutExpired("docker", 4)
        return subprocess.CompletedProcess([], 0, "", "")
    with patch.object(qa.subprocess, "run", side_effect=docker):
        report = qa.run(m, tmp_path, timeout=4)
    assert report["status"] == "blocked"
    assert report["error_code"] == "SANDBOX_TIMEOUT_OR_UNAVAILABLE"
    assert commands[-1][0:3] == ["docker", "rm", "-f"]


def test_invalid_manifest_is_a_blocker(tmp_path):
    m = prepare(tmp_path)
    m["unknown"] = "field"
    with patch.object(qa.subprocess, "run") as docker:
        assert qa.run(m, tmp_path)["status"] == "blocked"
    docker.assert_not_called()


def test_file_size_limits(tmp_path):
    m = prepare(tmp_path)
    data = b"x" * (qa.MAX_SINGLE_FILE + 1)
    (tmp_path / "src/calc.py").write_bytes(data)
    m["files"][0]["sha256"] = qa.sha(data)
    assert qa.run(m, tmp_path)["error_code"] == "INVALID_SOURCE_TYPE_OR_SIZE"


def test_non_object_manifest_fails_closed(tmp_path):
    report = qa.run([], tmp_path)
    assert report["status"] == "blocked"
    assert report["release_ready"] is False


def test_hardlink_to_external_file_refused(tmp_path):
    manifest = prepare(tmp_path)
    artifact = tmp_path / "src/calc.py"
    original = tmp_path / "shared-secret.py"
    artifact.rename(original)
    import os
    os.link(original, artifact)
    assert qa.run(manifest, tmp_path)["error_code"] == "INVALID_SOURCE_TYPE_OR_SIZE"
