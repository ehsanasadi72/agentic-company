"""Use disposable Git fixtures only; never contact a real user's remote repo."""

import json
import os
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from agentic_company.git_workspace import (
    WorkspaceGitError, isolated_git_environment, load_profile, parse_remote,
    prepare_checkout, prepare_worktree, worktree_location,
)
from agentic_company.main import create_app
from agentic_company.worker import GitWorker


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def local_repository(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    git("init", "-q", "-b", "main", cwd=source)
    git("config", "user.email", "test@example.org", cwd=source)
    git("config", "user.name", "Agentic Company Test", cwd=source)
    (source / "apps" / "web").mkdir(parents=True)
    (source / "apps" / "web" / "package.json").write_text(json.dumps({"dependencies": {"react": "^19.0.0"}}))
    (source / "apps" / "api").mkdir(parents=True)
    (source / "apps" / "api" / "pyproject.toml").write_text("[project]\nname='test'\n")
    (source / "README.md").write_text("A local synthetic source repo")
    git("add", ".", cwd=source)
    git("commit", "-qm", "initial", cwd=source)
    return source


def test_clone_static_detection_worktree_no_hooks(tmp_path, local_repository):
    wid, sid, tid = str(uuid4()), str(uuid4()), str(uuid4())
    root = tmp_path / "managed"
    sha, stack = prepare_checkout(local_repository.as_uri(), root, wid, sid, fixture_file=True)
    assert len(sha) == 40
    assert {"Python", "Node.js", "React"}.issubset(set(stack["technologies"]))
    assert stack["monorepo_hint"] is True
    assert stack["method"] == "static_file_inspection"
    base = root / wid / "sources" / sid / "base"
    assert (base / "apps/web/package.json").is_file()
    branch, version = prepare_worktree(root, wid, sid, tid)
    assert branch == f"agentic_company/work-{tid[:12]}"
    assert version == sha
    worktree = worktree_location(root, wid, sid, tid)
    assert (worktree / "README.md").is_file()
    (worktree / "README.md").write_text("Task-specific change")
    assert (base / "README.md").read_text() == "A local synthetic source repo"


def test_git_sandbox_refuses_arbitrary_hosts_paths_ports_and_credentials(monkeypatch):
    monkeypatch.setenv("AGENTIC_COMPANY_ALLOWED_GIT_HOSTS", "github.com,git.example.org")
    for url in [
        "https://127.0.0.1/group/repo.git", "https://git.example.org:8443/group/repo.git",
        "https://u:secret@github.com/group/repo.git", "ssh://root@git.example.org/group/repo.git",
        "https://github.com/group/%2e%2e/repo", "https://github.com/group/../repo",
        "https://github.com/group//repo", "file:///etc/shadow",
        "https://github.com/group/repo?token=x", "ssh://git@git.example.org:2222/group/repo.git",
        "git@github.com:group/repo$(id)", "git@github.com:group/repo;touch-x",
    ]:
        with pytest.raises(WorkspaceGitError):
            parse_remote(url)
    assert parse_remote("git@git.example.org:engineering/project.git").scheme == "ssh"
    assert parse_remote("https://github.com/org/repo.git").scheme == "https"


def test_private_profile_secret_scope_and_environment(tmp_path, monkeypatch):
    root = tmp_path / "secrets"
    root.mkdir(mode=0o700)
    token = root / "token"
    token.write_text("SENSITIVE_TEST_TOKEN_DO_NOT_PRINT")
    token.chmod(0o600)
    profile = root / "profiles.json"
    profile.write_text(json.dumps({"engineering": {
        "kind": "https_token", "host": "github.com", "path_prefix": "mycompany",
        "username": "x-access-token", "token_file": str(token),
    }}))
    profile.chmod(0o600)
    monkeypatch.setenv("AGENTIC_COMPANY_GIT_SECRETS_ROOT", str(root))
    monkeypatch.setenv("AGENTIC_COMPANY_GIT_PROFILES_FILE", str(profile))
    remote = parse_remote("https://github.com/mycompany/project.git")
    cred = load_profile("engineering", remote)
    with isolated_git_environment(remote, cred) as (env, _):
        assert env["AGENTIC_COMPANY_GIT_TOKEN_FILE"] == str(token)
        assert env["GIT_TERMINAL_PROMPT"] == "0"
        assert "SENSITIVE_TEST_TOKEN" not in json.dumps(env)
        assert "GITHUB_TOKEN" not in env
        assert "GIT_SSH_COMMAND" not in env
    with pytest.raises(WorkspaceGitError, match="PROFILE_SCOPE_MISMATCH"):
        load_profile("engineering", parse_remote("https://github.com/othercompany/project.git"))
    token.chmod(0o644)
    with pytest.raises(WorkspaceGitError, match="INSECURE_SECRET_PERMISSIONS"):
        load_profile("engineering", remote)


def test_ssh_requires_pinned_host_and_private_key(tmp_path, monkeypatch):
    root = tmp_path / "secrets"
    root.mkdir(mode=0o700)
    key = root / "ssh.key"
    known_hosts = root / "known_hosts"
    key.write_text("FAKE_PRIVATE_KEY")
    known_hosts.write_text("git.example.org ssh-ed25519 KEYPLACEHOLDER\n")
    key.chmod(0o600)
    known_hosts.chmod(0o644)
    profile = root / "profiles.json"
    profile.write_text(json.dumps({"gitlab-key": {
        "kind": "ssh_key", "host": "git.example.org", "path_prefix": "team",
        "key_file": str(key), "known_hosts_file": str(known_hosts),
    }}))
    profile.chmod(0o600)
    monkeypatch.setenv("AGENTIC_COMPANY_ALLOWED_GIT_HOSTS", "git.example.org")
    monkeypatch.setenv("AGENTIC_COMPANY_GIT_SECRETS_ROOT", str(root))
    monkeypatch.setenv("AGENTIC_COMPANY_GIT_PROFILES_FILE", str(profile))
    remote = parse_remote("git@git.example.org:team/private.git")
    with pytest.raises(WorkspaceGitError, match="SSH_PROFILE_REQUIRED"):
        load_profile(None, remote)
    cred = load_profile("gitlab-key", remote)
    with isolated_git_environment(remote, cred) as (env, _):
        assert "StrictHostKeyChecking=yes" in env["GIT_SSH_COMMAND"]
        assert "UserKnownHostsFile=" in env["GIT_SSH_COMMAND"]
        assert "IdentityAgent=none" in env["GIT_SSH_COMMAND"]
        assert env["GIT_ALLOW_PROTOCOL"] == "ssh"


def test_api_queue_worker_persist_and_restart(tmp_path, local_repository, monkeypatch):
    import agentic_company.worker as worker_module
    from agentic_company.db import GitWorktreeRow, RepositoryCheckoutRow

    db = str(tmp_path / "agentic_company.sqlite3")
    url = "sqlite:///" + db
    wid, sid, cid, tid = None, None, None, None
    with TestClient(create_app(url)) as client:
        wid = client.post("/api/workspaces", json={"name": "Example Company", "blueprint_id": "autonomous-company"}).json()["id"]
        base = f"/api/workspaces/{wid}/sources"
        src = client.post(base, json={"url": "https://github.com/example/repo.git"}).json()
        sid = src["id"]
        created = client.post(f"{base}/{sid}/checkout", json={})
        assert created.status_code == 202
        cid = created.json()["id"]
        assert created.json()["state"] == "queued"
        assert client.post(f"{base}/{sid}/checkout", json={}).json()["id"] == cid
        assert client.post(f"/api/workspaces/unknown/sources/{sid}/checkout", json={}).status_code == 404
        assert client.post(f"/api/workspaces/{wid}/checkouts/{cid}/worktrees", json={"task_label": "fix-login"}).status_code == 409

    real_prepare = prepare_checkout
    monkeypatch.setattr(worker_module, "prepare_checkout", lambda ignored_url, root, wid, sid, profile: real_prepare(local_repository.as_uri(), root, wid, sid, fixture_file=True))
    root = tmp_path / "managed"
    worker = GitWorker(url, root)
    # A worker lost after claiming can resume on startup without duplicate jobs.
    with worker.factory.begin() as session:
        row = session.get(RepositoryCheckoutRow, cid)
        row.state = "running"
    worker.recover_interrupted()
    assert worker.run_once() is True
    assert worker.run_once() is False
    with TestClient(create_app(url)) as client:
        ready = client.get(f"/api/workspaces/{wid}/checkouts/{cid}").json()
        assert ready["state"] == "ready"
        assert ready["attempts"] == 1
        assert ready["stack"]["monorepo_hint"] is True
        path = f"/api/workspaces/{wid}/checkouts/{cid}/worktrees"
        tree = client.post(path, json={"task_label": "fix-login"})
        assert tree.status_code == 202
        tid = tree.json()["id"]
        assert tree.json()["state"] == "queued"
        assert client.post(path, json={"task_label": "fix-login"}).json()["id"] == tid
        assert client.post(path, json={"task_label": "../bad"}).status_code == 422
        assert client.get(f"/api/workspaces/other/checkouts/{cid}").status_code == 404
        assert client.get(f"/api/workspaces/{wid}/checkouts/{cid}/worktrees").json()[0]["id"] == tid
    assert worker.run_once() is True
    assert worker.run_once() is False
    with TestClient(create_app(url)) as client:
        tree = client.get(f"/api/workspaces/{wid}/checkouts/{cid}/worktrees").json()[0]
        assert tree["state"] == "ready"
        assert tree["branch"].startswith("agentic_company/work-")
        assert tree["revision_sha"] == ready["revision_sha"]
        assert client.post(f"/api/workspaces/{wid}/worktrees/{tid}/retry").status_code == 409


def test_failed_checkout_bounded_manual_retry(tmp_path):
    db = "sqlite:///" + str(tmp_path / "retry.sqlite3")
    with TestClient(create_app(db)) as client:
        wid = client.post("/api/workspaces", json={"name": "Demo", "blueprint_id": "blank"}).json()["id"]
        source = client.post(f"/api/workspaces/{wid}/sources", json={"url": "https://github.com/owner/repo.git"}).json()
        cid = client.post(f"/api/workspaces/{wid}/sources/{source['id']}/checkout", json={}).json()["id"]
    worker = GitWorker(db, tmp_path / "work")
    # Fast deterministic failure: SSH has no credential profile.
    with worker.factory.begin() as session:
        row = session.get(__import__("agentic_company.db", fromlist=["RepositoryCheckoutRow"]).RepositoryCheckoutRow, cid)
        row.state = "failed"
        row.error_code = "GIT_OPERATION_FAILED"
        row.attempts = 2
    with TestClient(create_app(db)) as client:
        res = client.post(f"/api/workspaces/{wid}/checkouts/{cid}/retry", json={"credential_profile": "owner_profile"})
        assert res.status_code == 202
        assert res.json()["credential_profile"] == "owner_profile"
        assert res.json()["attempts"] == 2
    with worker.factory.begin() as session:
        row = session.get(__import__("agentic_company.db", fromlist=["RepositoryCheckoutRow"]).RepositoryCheckoutRow, cid)
        row.state = "failed"
        row.attempts = 3
    with TestClient(create_app(db)) as client:
        assert client.post(f"/api/workspaces/{wid}/checkouts/{cid}/retry", json={}).status_code == 409


def test_existing_worktree_is_reconciled_without_erasing_edits(tmp_path, local_repository):
    wid, sid, tid = str(uuid4()), str(uuid4()), str(uuid4())
    root = tmp_path / "managed"
    prepare_checkout(local_repository.as_uri(), root, wid, sid, fixture_file=True)
    branch, sha = prepare_worktree(root, wid, sid, tid)
    working = worktree_location(root, wid, sid, tid)
    (working / "README.md").write_text("This modification must survive worker restart")
    resumed_branch, resumed_sha = prepare_worktree(root, wid, sid, tid)
    assert (resumed_branch, resumed_sha) == (branch, sha)
    assert (working / "README.md").read_text() == "This modification must survive worker restart"


def test_rogue_existing_worktree_directory_is_never_deleted(tmp_path, local_repository):
    wid, sid, tid = str(uuid4()), str(uuid4()), str(uuid4())
    root = tmp_path / "managed"
    prepare_checkout(local_repository.as_uri(), root, wid, sid, fixture_file=True)
    target = worktree_location(root, wid, sid, tid)
    target.mkdir(parents=True)
    (target / "keep.txt").write_text("Do not delete user data")
    with pytest.raises(WorkspaceGitError, match="WORKTREE_RECOVERY_REQUIRED"):
        prepare_worktree(root, wid, sid, tid)
    assert (target / "keep.txt").read_text() == "Do not delete user data"


def test_single_worker_root_lock_is_exclusive(tmp_path):
    from agentic_company.worker import exclusive_worker_lock
    root = tmp_path / "orchestration-data"
    with exclusive_worker_lock(root):
        with pytest.raises(RuntimeError, match="already owns"):
            with exclusive_worker_lock(root):
                pass
        # The failed contender must not silently release the original lock.
        with pytest.raises(RuntimeError, match="already owns"):
            with exclusive_worker_lock(root):
                pass
    with exclusive_worker_lock(root):
        assert (root / ".worker.lock").exists()


def test_real_askpass_script_returns_test_token_without_output_leak(tmp_path):
    import importlib.util
    secret = tmp_path / "secret-token"
    secret.write_text("TEST_TOKEN_NOT_A_REAL_CREDENTIAL")
    secret.chmod(0o600)
    script = Path(importlib.util.find_spec("agentic_company.git_askpass").origin).resolve()
    assert os.access(script, os.X_OK), "Git ASKPASS script must be executable in worker image"
    env = {"AGENTIC_COMPANY_GIT_TOKEN_FILE": str(secret), "AGENTIC_COMPANY_GIT_AUTH_USERNAME": "x-access-token", "PATH": os.getenv("PATH", "")}
    result = subprocess.run([str(script), "Password for 'https://github.com'"], env=env,
                            capture_output=True, text=True, timeout=5, check=True)
    assert result.stdout.strip() == "TEST_TOKEN_NOT_A_REAL_CREDENTIAL"
    assert result.stderr == ""


def test_checkout_retry_preserves_existing_worktree_edits(tmp_path, local_repository):
    wid, sid, tid = str(uuid4()), str(uuid4()), str(uuid4())
    root = tmp_path / "managed"
    first_sha, first_stack = prepare_checkout(local_repository.as_uri(), root, wid, sid, fixture_file=True)
    prepare_worktree(root, wid, sid, tid)
    active = worktree_location(root, wid, sid, tid) / "README.md"
    active.write_text("preserve critical work when checkout task retries")
    second_sha, second_stack = prepare_checkout(local_repository.as_uri(), root, wid, sid, fixture_file=True)
    assert first_sha == second_sha
    assert first_stack == second_stack
    assert active.read_text() == "preserve critical work when checkout task retries"


def test_incomplete_checkout_with_foreign_worktree_fails_closed(tmp_path, local_repository):
    from agentic_company.git_workspace import checkout_location
    wid, sid = str(uuid4()), str(uuid4())
    root = tmp_path / "managed"
    foreign = checkout_location(root, wid, sid) / "worktrees" / "not-managed"
    foreign.mkdir(parents=True)
    (foreign / "keep.txt").write_text("critical data")
    with pytest.raises(WorkspaceGitError, match="CHECKOUT_RECOVERY_REQUIRED"):
        prepare_checkout(local_repository.as_uri(), root, wid, sid, fixture_file=True)
    assert (foreign / "keep.txt").read_text() == "critical data"


def test_checkout_recovers_bare_repo_after_crash_before_base(tmp_path, local_repository):
    from agentic_company.git_workspace import checkout_location
    wid, sid = str(uuid4()), str(uuid4())
    root = tmp_path / "managed"
    home = checkout_location(root, wid, sid)
    home.mkdir(parents=True)
    git("clone", "--bare", str(local_repository), str(home / "repo.git"), cwd=tmp_path)
    sha, stack = prepare_checkout(local_repository.as_uri(), root, wid, sid, fixture_file=True)
    assert sha == git("rev-parse", "HEAD", cwd=local_repository)
    assert (home / "base" / "README.md").is_file()
    assert stack["method"] == "static_file_inspection"
