from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from agentic_company.main import create_app
from scripts import demo_workspace


@pytest.mark.parametrize("scenario, review_title, final_title, source_heading, review_note", [
    (
        "workshop", "Review the workshop invitation", "Prepare the final workshop invitation",
        "# Community workshop invitation", "Confirmed the agenda. Event date and access details need confirmation.",
    ),
    (
        "software", "Verify the preview health endpoint", "Write preview release notes",
        "# Preview release checklist", 'Fixture evidence: HTTP 200, {"status":"ok","scope":"api-only"}.',
    ),
])
def test_demo_creates_a_real_blocked_task_and_keeps_replayed_state(
    tmp_path, monkeypatch, scenario, review_title, final_title, source_heading, review_note,
):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'demo.db'}")) as client:
        def request(base, path, body=None, *, method=None):
            response = client.request(method or ("GET" if body is None else "POST"), base + path, json=body)
            assert response.is_success, response.text
            return response.json()

        monkeypatch.setattr(demo_workspace, "request", request)
        workspace_id, project_id, draft_id = demo_workspace.seed_example("/api", scenario)
        scope = f"/api/workspaces/{workspace_id}"
        project = client.get(f"{scope}/projects/{project_id}/work").json()
        tasks = {task["title"]: task["id"] for task in project["tasks"]}
        review = f"{scope}/manual-tasks/{tasks[review_title]}"
        final = f"{scope}/manual-tasks/{tasks[final_title]}"
        assert client.get(review).json()["owner_is_current_user"] is True
        assert client.get(final).json()["unfinished_prerequisites"] == 1
        draft = client.get(f"{scope}/knowledge/sources/{draft_id}").json()
        assert draft["content"].startswith(source_heading)

        assert client.post(final + "/progress", json={
            "request_id": str(uuid4()), "action": "start", "expected_version": 2,
        }).status_code == 409
        assert client.post(review + "/progress", json={
            "request_id": str(uuid4()), "action": "start", "expected_version": 1,
        }).is_success
        assert client.post(review + "/progress", json={
            "request_id": str(uuid4()), "action": "report_done", "expected_version": 2,
            "note": review_note,
        }).is_success
        assert client.post(final + "/progress", json={
            "request_id": str(uuid4()), "action": "start", "expected_version": 2,
        }).is_success

        other_scenario = "software" if scenario == "workshop" else "workshop"
        other_workspace, other_project, other_source = demo_workspace.seed_example("/api", other_scenario)
        assert other_workspace == workspace_id
        assert other_project != project_id
        assert other_source != draft_id
        other_work = client.get(f"{scope}/projects/{other_project}/work").json()
        assert len(other_work["tasks"]) == 2
        assert set(tasks.values()).isdisjoint(task["id"] for task in other_work["tasks"])

        assert demo_workspace.seed_example("/api", scenario) == (workspace_id, project_id, draft_id)
        assert len(client.get("/api/workspaces").json()) == 1
        assert len(client.get(scope + "/manual-tasks").json()["items"]) == 4
        assert client.get(final).json()["state"] == "human_in_progress"
        assert len(client.get(scope + "/knowledge/sources").json()["items"]) == 2
        assert client.get(f"{scope}/knowledge/sources/{draft_id}").json()["content_revision"] == 1


def test_demo_rejects_a_nonlocal_instance_before_creating_records(monkeypatch):
    def request(_base, path):
        assert path == "/auth/session"
        return {"mode": "oidc"}

    monkeypatch.setattr(demo_workspace, "request", request)
    with pytest.raises(SystemExit, match="trusted Local instance"):
        demo_workspace.seed_example("/api")
