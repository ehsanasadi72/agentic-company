from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from agentic_company.main import create_app
from scripts import demo_workspace


def test_demo_creates_a_real_blocked_task_and_keeps_replayed_state(tmp_path, monkeypatch):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'demo.db'}")) as client:
        def request(base, path, body=None, *, method=None):
            response = client.request(method or ("GET" if body is None else "POST"), base + path, json=body)
            assert response.is_success, response.text
            return response.json()

        monkeypatch.setattr(demo_workspace, "request", request)
        workspace_id, project_id, draft_id = demo_workspace.seed_example("/api")
        scope = f"/api/workspaces/{workspace_id}"
        project = client.get(f"{scope}/projects/{project_id}/work").json()
        tasks = {task["title"]: task["id"] for task in project["tasks"]}
        review = f"{scope}/manual-tasks/{tasks['Review the workshop invitation']}"
        final = f"{scope}/manual-tasks/{tasks['Prepare the final workshop invitation']}"
        assert client.get(review).json()["owner_is_current_user"] is True
        assert client.get(final).json()["unfinished_prerequisites"] == 1
        draft = client.get(f"{scope}/knowledge/sources/{draft_id}").json()
        assert draft["content"].startswith("# Community workshop invitation")

        assert client.post(final + "/progress", json={
            "request_id": str(uuid4()), "action": "start", "expected_version": 2,
        }).status_code == 409
        assert client.post(review + "/progress", json={
            "request_id": str(uuid4()), "action": "start", "expected_version": 1,
        }).is_success
        assert client.post(review + "/progress", json={
            "request_id": str(uuid4()), "action": "report_done", "expected_version": 2,
            "note": "Confirmed the agenda. Event date and access details need confirmation.",
        }).is_success
        assert client.post(final + "/progress", json={
            "request_id": str(uuid4()), "action": "start", "expected_version": 2,
        }).is_success

        assert demo_workspace.seed_example("/api") == (workspace_id, project_id, draft_id)
        assert len(client.get("/api/workspaces").json()) == 1
        assert len(client.get(scope + "/manual-tasks").json()["items"]) == 2
        assert client.get(final).json()["state"] == "human_in_progress"
        assert len(client.get(scope + "/knowledge/sources").json()["items"]) == 1
        assert client.get(f"{scope}/knowledge/sources/{draft_id}").json()["content_revision"] == 1


def test_demo_rejects_a_nonlocal_instance_before_creating_records(monkeypatch):
    def request(_base, path):
        assert path == "/auth/session"
        return {"mode": "oidc"}

    monkeypatch.setattr(demo_workspace, "request", request)
    with pytest.raises(SystemExit, match="trusted Local instance"):
        demo_workspace.seed_example("/api")
