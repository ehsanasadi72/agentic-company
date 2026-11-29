"""Read-only capacity checks preserve the infrastructure acceptance gate."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

spec = importlib.util.spec_from_file_location("runner_preflight", Path(__file__).resolve().parents[1] / "runner_preflight.py")
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


@pytest.mark.parametrize("free_bytes,free_inodes,expected", [(10 * 1024 ** 3, 200000, "PASS"),
    (95 * 1024 ** 2, 3000000, "BLOCKED"), (10 * 1024 ** 3, 99999, "BLOCKED")])
def test_capacity_and_inode_gates(monkeypatch, free_bytes, free_inodes, expected):
    monkeypatch.setattr(runner.os, "statvfs", lambda p: SimpleNamespace(f_bavail=free_bytes, f_frsize=1, f_favail=free_inodes))
    monkeypatch.delenv("DOCKER_HOST", raising=False)
    commands=[]
    def read(*args):
        commands.append(args)
        if args[0] == "context":return "unix:///var/run/docker.sock"
        return "/var/lib/docker" if args[0] == "info" else "Images summary"
    monkeypatch.setattr(runner, "docker_read", read)
    result=runner.diagnose(Path("/workspace"))
    assert result["status"] == expected
    assert result["resources_removed"] is False
    assert commands == [("context", "inspect", "--format", "{{.Endpoints.docker.Host}}"), ("info", "--format", "{{.DockerRootDir}}"), ("system", "df")]


def test_unavailable_docker_is_not_a_capacity_pass(monkeypatch, tmp_path):
    monkeypatch.setattr(runner, "docker_read", lambda *args: None)
    assert runner.diagnose(tmp_path)["status"] == "BLOCKED"


@pytest.mark.parametrize("endpoint", ["ssh://remote", "tcp://host:2376"])
def test_remote_storage_cannot_pass_by_inspecting_a_local_directory(monkeypatch, tmp_path, endpoint):
    monkeypatch.setenv("DOCKER_HOST",endpoint)
    calls=[]
    def read(*args):calls.append(args);return "remote Docker summary"
    monkeypatch.setattr(runner,"docker_read",read)
    report=runner.diagnose(tmp_path)
    assert report["checks"]["docker_storage"]["error"] == "LOCAL_DOCKER_CONTEXT_REQUIRED"
    assert report["status"] == "BLOCKED"
    assert not any(c[0] == "info" for c in calls)
