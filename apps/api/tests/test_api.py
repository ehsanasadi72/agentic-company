from fastapi.testclient import TestClient

from agentic_company.main import create_app


def test_blueprints_have_unique_ids_and_multiple_operating_models():
    with TestClient(create_app("sqlite:///:memory:")) as client:
        response = client.get("/api/blueprints")
        assert response.status_code == 200
        blueprints = response.json()
        assert len({blueprint["id"] for blueprint in blueprints}) == len(blueprints)
        assert {"company", "team", "project", "mission", "custom"}.issubset(
            {blueprint["operating_model"] for blueprint in blueprints}
        )


def test_workspace_can_be_created_listed_and_read_back():
    with TestClient(create_app("sqlite:///:memory:")) as client:
        payload = {"name": "My AI Company", "description": "A work environment", "blueprint_id": "autonomous-company"}
        created = client.post("/api/workspaces", json=payload)
        assert created.status_code == 201
        workspace = created.json()
        assert workspace["name"] == payload["name"]
        assert workspace["blueprint_id"] == payload["blueprint_id"]
        assert workspace["id"]
        assert client.get("/api/workspaces").json()[0]["id"] == workspace["id"]
        assert client.get(f'/api/workspaces/{workspace["id"]}').json() == workspace


def test_invalid_blueprint_rejected_and_unknown_workspace_not_found():
    with TestClient(create_app("sqlite:///:memory:")) as client:
        bad = client.post("/api/workspaces", json={"name": "Test", "blueprint_id": "anything"})
        assert bad.status_code == 422
        assert client.get("/api/workspaces").json() == []
        assert client.get("/api/workspaces/missing").status_code == 404


def test_workspace_rejects_whitespace_name():
    with TestClient(create_app("sqlite:///:memory:")) as client:
        response = client.post("/api/workspaces", json={"name": "   ", "blueprint_id": "blank"})
        assert response.status_code == 422


def test_link_git_repositories_without_fake_verification():
    with TestClient(create_app("sqlite:///:memory:")) as client:
        workspace = client.post("/api/workspaces", json={"name": "My Team", "blueprint_id": "collaborative-team"}).json()
        base = f'/api/workspaces/{workspace["id"]}/sources'
        created = client.post(base, json={"url": "https://github.com/example/repo.git"})
        assert created.status_code == 201
        source = created.json()
        assert source["name"] == "repo"
        assert source["connection_state"] == "unverified"
        assert source["workspace_id"] == workspace["id"]
        assert client.get(base).json() == [source]
        assert client.post(base, json={"url": source["url"]}).status_code == 409
        ssh = client.post(base, json={"url": "git@gitlab.example.com:group/repo.git", "name": "Private GitLab"})
        assert ssh.status_code == 201
        assert ssh.json()["name"] == "Private GitLab"


def test_bad_git_urls_and_unknown_workspaces_are_rejected():
    with TestClient(create_app("sqlite:///:memory:")) as client:
        workspace = client.post("/api/workspaces", json={"name": "Blank Space", "blueprint_id": "blank"}).json()
        base = f'/api/workspaces/{workspace["id"]}/sources'
        for url in [
            "file:///etc/passwd", "http://github.com/x/y", "https://token@github.com/x/y",
            "https://u:secret@github.com/x/y", "https://github.com/x/y?token=abc",
            "https://github.com/x/../y", "hello", "https://github.com/x",
            "git@github.com:org/repo';echo_BAD", "git@github.com:org/repo$(id)",
            "git@github.com:org/repo;id", "https://github.com/org/repo%2ftrick",
        ]:
            result = client.post(base, json={"url": url})
            assert result.status_code == 422, f"URL should be rejected: {url}"
        assert client.get("/api/workspaces/missing/sources").status_code == 404
        assert client.post("/api/workspaces/missing/sources", json={"url": "https://github.com/x/y"}).status_code == 404


def test_source_verification_rejects_disallowed_hosts_and_private_ssh(monkeypatch):
    with TestClient(create_app("sqlite:///:memory:")) as client:
        wid = client.post("/api/workspaces", json={"name": "Test Team", "blueprint_id": "collaborative-team"}).json()["id"]
        base = f"/api/workspaces/{wid}/sources"
        remote = client.post(base, json={"url": "https://localhost/team/secret"}).json()
        res = client.post(f"{base}/{remote['id']}/verify")
        assert res.status_code == 422
        assert "allowlist" in res.json()["detail"]
        assert client.get(base).json()[0]["connection_state"] == "unverified"
        ssh = client.post(base, json={"url": "git@github.com:org/secret.git"}).json()
        assert client.post(f"{base}/{ssh['id']}/verify").status_code == 422
        assert client.post(f"{base}/no-such-source/verify").status_code == 404


def test_source_verification_persists_result_without_credential_leak(monkeypatch):
    from agentic_company.git_probe import ProbeResult
    from importlib import import_module
    mod = import_module("agentic_company.main")
    monkeypatch.setattr(mod, "probe_https_remote", lambda _: ProbeResult(state="reachable"))
    with TestClient(create_app("sqlite:///:memory:")) as client:
        wid = client.post("/api/workspaces", json={"name": "Demo", "blueprint_id": "blank"}).json()["id"]
        base = f"/api/workspaces/{wid}/sources"
        src = client.post(base, json={"url": "https://github.com/org/repo.git"}).json()
        res = client.post(f"{base}/{src['id']}/verify")
        assert res.status_code == 200
        assert res.json()["connection_state"] == "reachable"
        assert client.get(base).json()[0]["connection_state"] == "reachable"


def test_probe_refuses_nondefault_port_without_running_git(monkeypatch):
    from agentic_company.git_probe import UntrustedRemote, probe_https_remote
    import subprocess
    import pytest
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: pytest.fail("git must not run"))
    with pytest.raises(UntrustedRemote):
        probe_https_remote("https://github.com:8443/org/repo.git")


def test_git_probe_sanitizes_environment_and_never_runs_shell(monkeypatch):
    import subprocess
    from agentic_company.git_probe import probe_https_remote

    def fake_run(cmd, **kwargs):
        assert cmd[:2] == ["git", "-c"]
        assert cmd[-2:] == ["https://github.com/example/repo.git", "HEAD"]
        assert kwargs["env"]["GIT_ALLOW_PROTOCOL"] == "https"
        assert kwargs["env"]["GIT_TERMINAL_PROMPT"] == "0"
        assert "GITHUB_TOKEN" not in kwargs["env"]
        assert "https_proxy" not in kwargs["env"]
        assert "-c" in cmd and "http.followRedirects=false" in cmd
        assert kwargs["timeout"] == 12
        assert "shell" not in kwargs
        return subprocess.CompletedProcess(cmd, returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setenv("GITHUB_TOKEN", "should-not-leak")
    monkeypatch.setenv("https_proxy", "http://private-proxy:8080")
    assert probe_https_remote("https://github.com/example/repo.git").state == "reachable"


def test_git_probe_reports_auth_and_timeout_without_leaking_stderr(monkeypatch):
    import subprocess
    from agentic_company.git_probe import probe_https_remote
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 128, "", "fatal: could not read Username for 'https://github.com': terminal prompts disabled"))
    assert probe_https_remote("https://github.com/example/private.git").state == "auth_required"
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd="git", timeout=12)
    monkeypatch.setattr(subprocess, "run", timeout)
    assert probe_https_remote("https://github.com/example/private.git").state == "unreachable"
