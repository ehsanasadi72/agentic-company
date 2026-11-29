"""Workspace task inbox keeps Mission and standalone ownership and links distinct."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.db import MissionTaskRow, ProjectMissionLinkRow, ProjectRow, ProjectTaskLinkRow, make_session_factory
from agentic_company.main import create_app
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_attention_read_is_private_and_resets_for_a_new_cue(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, "Separate work")
    grant(client, token, wid, "reader", "viewer")
    owner = {"Authorization": "Bearer " + token()}
    reader = {"Authorization": "Bearer " + token("reader")}
    tid = str(uuid4())
    with app.state.security.factory.begin() as session:
        session.add(MissionTaskRow(id=tid, workspace_id=wid, task_key="blocked-work",
            title="Blocked work", expected_result="A checked result", state="blocked"))
    path = f"/api/workspaces/{wid}/work-inbox"
    read = f"{path}/{tid}/attention-read"

    def attention(headers):
        response = client.get(path, params={"attention": True}, headers=headers)
        assert response.is_success, response.text
        return response.json()["items"][0]["attention"]

    first = attention(owner)
    assert first["read"] is False
    body = {"cue": first["cue"]}
    assert client.put(read, json=body).status_code == 401
    assert client.put(read.replace(wid, other), headers=owner, json=body).status_code == 404
    assert client.put(read, headers=owner, json={**body, "principal_id": "reader"}).status_code == 422
    assert client.put(read, headers=reader, json=body).json() == {**body, "read": True}
    assert client.put(read, headers=reader, json=body).json() == {**body, "read": True}
    assert attention(reader)["read"] is True
    assert attention(owner)["read"] is False
    assert "attention" not in client.get(path, headers=owner).json()["items"][0]
    with app.state.security.factory.begin() as session:
        task = session.get(MissionTaskRow, tid)
        task.state = "needs_changes"
        task.version += 1
    assert client.put(read, headers=reader, json=body).status_code == 409
    assert attention(reader) != first and attention(reader)["read"] is False


def test_inbox_paginates_both_task_kinds_and_rejects_cross_workspace_cursor(tmp_path):
    url = f"sqlite:///{tmp_path / 'inbox.db'}"
    engine, factory = make_session_factory(url)
    try:
        with TestClient(create_app(url)) as client:
            first = client.post("/api/workspaces", json={"name": "First", "blueprint_id": "blank"}).json()["id"]
            other = client.post("/api/workspaces", json={"name": "Other", "blueprint_id": "blank"}).json()["id"]
            mission = client.post(f"/api/workspaces/{first}/missions", json={
                "objective": "Inspect release work"}).json()["id"]
            base = datetime(2026, 11, 16, tzinfo=timezone.utc)
            rows = [
                MissionTaskRow(id=str(uuid4()), workspace_id=first, mission_id=None,
                    task_key="manual-a", title="Standalone work", expected_result="Deliver a signed handoff",
                    owner_principal_id="local-operator", created_at=base),
                MissionTaskRow(id=str(uuid4()), workspace_id=first, mission_id=mission,
                    task_key="mission-a", title="Mission work", expected_result="Deliver a reviewed plan",
                    state="review_ready", created_at=base + timedelta(minutes=1)),
                MissionTaskRow(id=str(uuid4()), workspace_id=other, mission_id=None,
                    task_key="other-a", title="Private other work", expected_result="A reviewable result",
                    created_at=base + timedelta(minutes=2)),
            ]
            with factory.begin() as session:
                session.add_all(rows)
            route = f"/api/workspaces/{first}/work-inbox"
            page = client.get(route, params={"limit": 1})
            assert page.status_code == 200
            assert page.json()["items"][0]["kind"] == "mission"
            assert page.json()["items"][0]["mission_id"] == mission
            assert page.json()["items"][0]["expected_result"] == "Deliver a reviewed plan"
            assert page.json()["next_cursor"] == rows[1].id
            second = client.get(route, params={"limit": 1, "after": rows[1].id}).json()
            assert [item["id"] for item in second["items"]] == [rows[0].id]
            assert second["items"][0]["owner_type"] == "human"
            assert second["items"][0]["expected_result"] == "Deliver a signed handoff"
            assert second["next_cursor"] is None
            assert client.get(route, params={"kind": "mission"}).json()["items"][0]["id"] == rows[1].id
            assert client.get(route, params={"owner": "unassigned"}).json()["items"][0]["id"] == rows[1].id
            assert client.get(route, params={"after": rows[2].id}).status_code == 404
            assert client.get(route, params={"after": "not-a-uuid"}).status_code == 422
            assert "Private other work" not in client.get(route).text

            project_id = str(uuid4())
            with factory.begin() as session:
                session.add(ProjectRow(id=project_id, workspace_id=first, name="Release work",
                                       request_key=str(uuid4()), request_digest="a" * 64))
                session.flush()
                session.add_all([
                    ProjectTaskLinkRow(workspace_id=first, project_id=project_id, task_id=rows[0].id),
                    ProjectMissionLinkRow(workspace_id=first, project_id=project_id, mission_id=mission),
                ])
            scoped = client.get(route, params={"project_id": project_id}).json()["items"]
            assert [item["projects"] for item in scoped] == [[{"id": project_id, "name": "Release work"}]] * 2
            assert client.get(f"/api/workspaces/{other}/work-inbox").json()["items"][0]["projects"] == []
            plain_tags = f"{route}/{rows[0].id}/tags"
            mission_tags = f"{route}/{rows[1].id}/tags"
            assert client.get(plain_tags).json() == {"tags": []}
            assert client.put(plain_tags, json={"label": " SEO "}).json() == {"tags": ["SEO"]}
            assert client.put(plain_tags, json={"label": "seo"}).json() == {"tags": ["SEO"]}
            assert client.put(mission_tags, json={"label": "Stock review"}).json() == {"tags": ["Stock review"]}
            assert client.put(mission_tags, json={"label": "seo"}).json() == {"tags": ["SEO", "Stock review"]}
            assert client.put(mission_tags, json={"label": "../bad"}).status_code == 422
            assert client.put(f"{route}/{rows[2].id}/tags", json={"label": "SEO"}).status_code == 404
            assert client.get(f"/api/workspaces/{other}/work-tags").json() == {"items": []}
            assert client.get(f"/api/workspaces/{first}/work-tags").json() == {"items": ["SEO", "Stock review"]}

            items = client.get(route, params={"tag": "sEo", "project_id": project_id}).json()["items"]
            assert [item["id"] for item in items] == [rows[1].id, rows[0].id]
            assert items[0]["state"] == "review_ready" and items[0]["tags"] == ["SEO", "Stock review"]
            assert client.get(route, params={"tag": "SEO", "project_id": project_id, "q": "signed handoff"}).json()["items"][0]["id"] == rows[0].id
            assert client.get(route, params={"q": "%"}).json()["items"] == []
            assert client.get(f"/api/workspaces/{other}/work-inbox", params={"project_id": project_id}).json()["items"] == []
            assert client.get(route, params={"attention": "true"}).json()["items"] == []
            with factory.begin() as session:
                session.get(MissionTaskRow, rows[1].id).state = "needs_changes"
            attention = client.get(route, params={"attention": "true", "limit": 1}).json()
            assert [item["id"] for item in attention["items"]] == [rows[1].id]
            assert attention["next_cursor"] is None
            assert client.get(route, params={"attention": "true", "owner": "mine"}).json()["items"] == []
            assert client.delete(plain_tags, params={"tag": "seo"}).json() == {"tags": []}
            assert client.delete(plain_tags, params={"tag": "seo"}).json() == {"tags": []}
            with factory() as session:
                assert session.get(MissionTaskRow, rows[1].id).version == 1
    finally:
        engine.dispose()


def test_task_tag_editor_permissions(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, "reader", "viewer")
    grant(client, token, wid, "writer", "editor")
    reader = {"Authorization": "Bearer " + token("reader")}
    writer = {"Authorization": "Bearer " + token("writer")}
    with app.state.security.factory.begin() as session:
        task = MissionTaskRow(workspace_id=wid, task_key="tag-test", title="Scoped tag",
                              expected_result="Readers cannot change tags")
        session.add(task)
        session.flush()
        task_id = task.id
    path = f"/api/workspaces/{wid}/work-inbox/{task_id}/tags"
    assert client.put(path, headers=reader, json={"label": "SEO"}).status_code == 403
    assert client.put(path, headers=writer, json={"label": "SEO"}).status_code == 200
    assert client.get(path, headers=reader).json() == {"tags": ["SEO"]}
    assert client.delete(path, headers=reader, params={"tag": "seo"}).status_code == 403
    assert client.delete(path, headers=writer, params={"tag": "seo"}).json() == {"tags": []}


def test_work_and_task_detail_follow_current_repair_assignment_and_plan(tmp_path):
    from test_repair_progress import seed_repairs

    with TestClient(create_app(f"sqlite:///{tmp_path / 'repair-inbox.db'}")) as client:
        wid, _, _, mid = seed_repairs(client)
        base = f"/api/workspaces/{wid}"
        task_base = base + f"/missions/{mid}/tasks"
        tasks = client.get(task_base).json()
        queue = {item["id"]: item for item in client.get(base + "/work-inbox").json()["items"]}
        assert {task["work_readiness"] for task in tasks} == {
            "ready_to_start", "missing_capability", "waiting_for_dependencies"}
        for task in tasks:
            item = queue[task["id"]]
            detail = client.get(task_base + "/" + task["id"]).json()
            assert detail["owner_issue"] == task["owner_issue"] == item["owner_issue"]
            assert detail["work_readiness"] == task["work_readiness"] == item["work_readiness"]
        patch = next(task for task in tasks if task["work_readiness"] == "missing_capability")
        assert queue[patch["id"]]["unfinished_prerequisites"] and patch["owner_issue"]["required_capabilities"] == ["coding"]
        with client.app.state.security.factory.begin() as session:
            from agentic_company.db import MissionRow
            session.get(MissionRow, mid).proposal_json += " "
        after = client.get(base + "/work-inbox", params={"attention": True}).json()["items"]
        assert {row["id"] for row in after if row["work_readiness"] == "earlier_plan"} == {task["id"] for task in tasks}
        assert client.get(task_base + "/" + patch["id"]).json()["work_readiness"] == "earlier_plan"
