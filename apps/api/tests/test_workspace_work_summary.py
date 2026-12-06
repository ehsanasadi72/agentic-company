"""The inbox summary is scoped business-work evidence, not an execution metric."""
from datetime import datetime, timedelta, timezone
import os
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from agentic_company.db import (
    AgentProfileRow,
    ConversationMessageRow,
    ConversationRow,
    ConversationTurnRow,
    ModelRunRow,
    MissionTaskRow,
    ProjectRow,
    ProjectTaskLinkRow,
)
from agentic_company.main import create_app
from agentic_company.project_scope_models import ProjectConversationRow, ProjectExecutorRow, ProjectRunRow
from agentic_company.worker_observation import record
from agentic_company.workspace_work_summary import work_column
from test_native_run_projection import private_run  # noqa: F401
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_summary_matches_filtered_work_and_preserves_recorded_outcomes(tmp_path, monkeypatch):
    database_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if database_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with TestClient(create_app(database_url or f"sqlite:///{tmp_path / 'work-summary.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "First", "blueprint_id": "blank"}).json()["id"]
        other = client.post("/api/workspaces", json={"name": "Other", "blueprint_id": "blank"}).json()["id"]
        aid, idle, pid = str(uuid4()), str(uuid4()), str(uuid4())
        now = datetime.now(timezone.utc)
        reported, pending, foreign = str(uuid4()), str(uuid4()), str(uuid4())
        current_conversation, other_conversation = str(uuid4()), str(uuid4())
        current_message, other_message = str(uuid4()), str(uuid4())
        current_turn, other_turn = str(uuid4()), str(uuid4())
        current_run, other_run = str(uuid4()), str(uuid4())
        with client.app.state.security.factory.begin() as session:
            if database_url:
                assert session.scalar(text("SELECT current_user")) == "agentic_company_api"
            session.add_all([
                AgentProfileRow(id=aid, workspace_id=wid, name="Assigned", role="Researcher", enabled=True),
                AgentProfileRow(id=idle, workspace_id=wid, name="Idle", role="Writer", enabled=True),
                ProjectRow(id=pid, workspace_id=wid, name="Scoped project",
                           request_key=str(uuid4()), request_digest="a" * 64),
            ])
            session.flush()
            session.add_all([
                MissionTaskRow(id=reported, workspace_id=wid, task_key="reported", title="Reported work",
                               expected_result="Result", state="human_reported_done",
                               owner_principal_id="local-operator", created_at=now),
                MissionTaskRow(id=pending, workspace_id=wid, task_key="pending", title="Pending work",
                               expected_result="Result", owner_agent_id=aid,
                               created_at=now - timedelta(seconds=1)),
                MissionTaskRow(id=foreign, workspace_id=other, task_key="foreign", title="Other work",
                               expected_result="Result", state="blocked", created_at=now),
            ])
            session.flush()
            session.add(ProjectTaskLinkRow(workspace_id=wid, project_id=pid, task_id=pending))
            session.flush()
            session.add_all([
                ConversationRow(id=current_conversation, workspace_id=wid, owner_principal_id="local-operator",
                                request_key=str(uuid4()), title="My private run", agent_id=aid),
                ConversationRow(id=other_conversation, workspace_id=wid, owner_principal_id="another-principal",
                                request_key=str(uuid4()), title="Another private run", agent_id=aid),
            ])
            session.flush()
            session.add_all([
                ConversationMessageRow(id=current_message, workspace_id=wid, conversation_id=current_conversation,
                                       request_key=str(uuid4()), sequence=1, author_principal_id="local-operator",
                                       content="Private prompt"),
                ConversationMessageRow(id=other_message, workspace_id=wid, conversation_id=other_conversation,
                                       request_key=str(uuid4()), sequence=1, author_principal_id="another-principal",
                                       content="Another private prompt"),
                ModelRunRow(id=current_run, workspace_id=wid, request_key=str(uuid4()), agent_id=aid,
                            budget_microusd=40, config_snapshot_json="{}", state="queued"),
                ModelRunRow(id=other_run, workspace_id=wid, request_key=str(uuid4()), agent_id=aid,
                            budget_microusd=40, config_snapshot_json="{}", state="dispatching"),
            ])
            session.flush()
            session.add_all([
                ConversationTurnRow(id=current_turn, workspace_id=wid, conversation_id=current_conversation,
                                    message_id=current_message, request_key=str(uuid4()), state="queued",
                                    blocked_reason="", run_id=current_run),
                ConversationTurnRow(id=other_turn, workspace_id=wid, conversation_id=other_conversation,
                                    message_id=other_message, request_key=str(uuid4()), state="queued",
                                    blocked_reason="", run_id=other_run),
            ])
            session.add(ProjectConversationRow(workspace_id=wid, project_id=pid,
                                               conversation_id=current_conversation))
            session.add(ProjectExecutorRow(workspace_id=wid, project_id=pid,
                                            principal_id="local-operator", enabled=True, version=1))
            session.flush()
            session.add(ProjectRunRow(workspace_id=wid, run_id=current_run,
                                      conversation_id=current_conversation, executor_version=1))
        route = f"/api/workspaces/{wid}/work-inbox"
        default = client.get(route).json()
        assert "summary" not in default
        response = client.get(route, params={"include_summary": True, "limit": 1})
        assert response.is_success, response.text
        assert response.headers["cache-control"] == "no-store"
        body = response.json()
        assert len(body["items"]) == 1 and body["next_cursor"] == reported
        summary = body["summary"]
        assert summary["total"] == 2 and summary["complete"] is True
        assert summary["matched_count"] == 2
        assert summary["board_counts"] == {"todo": 1, "progress": 0, "review": 0, "attention": 0, "outcomes": 1}
        assert summary["recorded_outcomes"] == {"advice_reviewed": 0, "manual_completion_reported": 1}
        assert summary["waiting_decisions"] == 0
        assert summary["blocked_work"] == 0
        assert summary["unverified_reports"] == 0
        assert summary["model_runs"]["available"] is True
        assert summary["model_runs"]["scope"] == "actor_owned_conversations_for_agents_in_filtered_work"
        assert summary["model_runs"]["admitted"] == 1
        assert summary["model_runs"]["running"] == 0
        assert summary["model_runs"]["state_counts"]["queued"] == 1
        assert summary["model_runs"]["state_counts"]["dispatching"] == 0
        assert [row["agent_id"] for row in summary["assigned_agent_profiles"]] == [aid]
        assert summary["assigned_agent_profiles"][0]["board_counts"]["todo"] == 1
        assert summary["assigned_agent_profiles"][0]["model_run_counts"]["queued"] == 1
        assert summary["assigned_agent_profiles"][0]["model_run_counts"]["dispatching"] == 0
        assert summary["assigned_agent_profiles"][0]["enabled"] is True
        assert idle not in response.text and foreign not in response.text
        scoped = client.get(route, params={"project_id": pid, "include_summary": True}).json()
        assert scoped["summary"]["total"] == 1
        assert scoped["summary"]["model_runs"]["admitted"] == 1
        assert [row["id"] for row in scoped["items"]] == [pending]
        with client.app.state.security.factory.begin() as session:
            session.get(ModelRunRow, current_run).state = "unknown"
        unknown = client.get(route, params={"project_id": pid, "include_summary": True}).json()["summary"]
        assert unknown["model_runs"]["state_counts"]["unknown"] == 1
        assert unknown["model_runs"]["state_counts"]["completed"] == 0
        assert unknown["model_runs"]["admitted"] == unknown["model_runs"]["running"] == 0
        executor_path = f"/api/workspaces/{wid}/projects/{pid}/execution/executors/local-operator"
        denied = client.put(executor_path, json={"enabled": False, "expected_version": 1})
        assert denied.status_code == 200, denied.text
        for filters in ({}, {"project_id": pid}):
            withheld = client.get(route, params={**filters, "include_summary": True}).json()["summary"]
            assert not any(withheld["model_runs"]["state_counts"].values())
            assert withheld["assigned_agent_profiles"][0]["model_run_counts"]["unknown"] == 0
        granted = client.put(executor_path, json={"enabled": True, "expected_version": 2})
        assert granted.status_code == 200, granted.text
        replay = client.get(route, params={"project_id": pid, "include_summary": True}).json()["summary"]
        assert replay["model_runs"]["state_counts"]["unknown"] == 0
        mine = client.get(route, params={"owner": "mine", "include_summary": True}).json()
        assert mine["summary"]["total"] == 1
        assert mine["summary"]["assigned_agent_profiles"] == []
        assert client.get(route, params={"after": reported, "include_summary": True}).status_code == 422
        assert client.get(route, params={"after": reported}).json()["items"][0]["id"] == pending
        assert client.get(route, params={"q": "Other", "include_summary": True}).json()["summary"]["total"] == 0


def test_bounded_summary_is_not_a_workspace_total(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'bounded.db'}")) as client:
        wid = client.post("/api/workspaces", json={"name": "Bounded", "blueprint_id": "blank"}).json()["id"]
        now = datetime.now(timezone.utc)
        with client.app.state.security.factory.begin() as session:
            session.add_all([MissionTaskRow(workspace_id=wid, task_key=f"task-{i}", title=f"Task {i}",
                                            expected_result="Result", state="blocked",
                                            created_at=now + timedelta(seconds=i))
                             for i in range(205)])
        route = f"/api/workspaces/{wid}/work-inbox"
        for attention in (False, True):
            response = client.get(route, params={"include_summary": True, "limit": 3, "attention": attention})
            assert response.is_success, response.text
            body = response.json()
            assert len(body["items"]) == 3 and body["next_cursor"]
            summary = body["summary"]
            assert summary["complete"] is False and summary["total"] is None
            assert summary["scanned_count"] == summary["matched_count"] == 200
            assert summary["board_counts"]["attention"] == 200
            assert summary["blocked_work"] == 200
            assert summary["waiting_decisions"] == 0
            assert summary["unverified_reports"] == 0


def test_summary_uses_existing_workspace_authorization(secured):
    client, app, token, _ = secured
    first = workspace(client, token)
    other = workspace(client, token, "Separate")
    grant(client, token, first, "reader", "viewer")
    reader = {"Authorization": "Bearer " + token("reader")}
    with app.state.security.factory.begin() as session:
        session.add_all([
            MissionTaskRow(workspace_id=first, task_key="visible", title="Visible",
                           expected_result="Result"),
            MissionTaskRow(workspace_id=other, task_key="private", title="Separate secret",
                           expected_result="Result", state="blocked"),
        ])
    route = f"/api/workspaces/{first}/work-inbox"
    assert client.get(route, params={"include_summary": True}).status_code == 401
    result = client.get(route, params={"include_summary": True}, headers=reader)
    assert result.is_success, result.text
    assert result.json()["summary"]["total"] == 1
    assert "Separate secret" not in result.text
    denied = client.get(route.replace(first, other), params={"include_summary": True}, headers=reader)
    assert denied.status_code in {403, 404}
    assert "summary" not in denied.json()


def test_summary_rechecks_current_workspace_role_for_project_runs(private_run):
    fixture = private_run
    client, wid, owner = fixture["client"], fixture["wid"], fixture["owner"]
    root = f"/api/workspaces/{wid}"
    with fixture["factory"]() as session:
        agent_id = session.get(ModelRunRow, fixture["run"]).agent_id
    project = client.post(root + "/projects", headers=owner,
                          json={"name": "Scoped summary Project", "request_id": str(uuid4())})
    assert project.status_code == 201, project.text
    pid = project.json()["id"]
    access = client.put(f"{root}/projects/{pid}/execution/executors/{fixture['member']}",
                        headers=fixture["admin"], json={"expected_version": 0, "enabled": True})
    assert access.status_code == 200
    conversation = client.post(root + "/conversations", headers=owner, json={
        "request_id": str(uuid4()), "title": "Unbound private work", "agent_id": agent_id})
    assert conversation.status_code == 201
    cid = conversation.json()["id"]
    message = client.post(f"{root}/conversations/{cid}/messages", headers=owner,
                          json={"request_id": str(uuid4()), "content": "Check the fixture"})
    assert message.status_code == 201
    turn = client.post(f"{root}/conversations/{cid}/turns", headers=owner,
                       json={"request_id": str(uuid4()), "message_id": message.json()["id"]})
    assert turn.status_code == 201
    run_id = str(uuid4())
    with fixture["factory"].begin() as session:
        session.add(MissionTaskRow(workspace_id=wid, task_key="visible",
                                   title="Visible task", expected_result="Result", owner_agent_id=agent_id))
        session.add(ProjectConversationRow(workspace_id=wid, project_id=pid,
                                           conversation_id=fixture["conversation"]))
        session.add(ModelRunRow(id=run_id, workspace_id=wid, request_key=str(uuid4()), agent_id=agent_id,
                                config_snapshot_json="{}", budget_microusd=1, state="dispatching"))
        session.flush()
        session.add(ProjectRunRow(workspace_id=wid, run_id=fixture["run"],
                                  conversation_id=fixture["conversation"], executor_version=access.json()["version"]))
        session.get(ConversationTurnRow, turn.json()["id"]).run_id = run_id
    endpoint = root + "/work-inbox"
    before = client.get(endpoint, headers=owner, params={"include_summary": True}).json()["summary"]
    assert before["model_runs"]["admitted"] == 2 and before["model_runs"]["running"] == 1
    record(fixture["factory"], "chat_model", "configured", now=1)
    stale = client.get(endpoint, headers=owner, params={"include_summary": True}).json()["summary"]
    assert stale["model_runs"] == before["model_runs"]
    assert stale["board_counts"] == before["board_counts"]
    grant(client, fixture["token"], wid, "member", "viewer")
    response = client.get(endpoint, headers=owner, params={"include_summary": True})
    assert response.status_code == 200, response.text
    after = response.json()["summary"]
    assert after["total"] == before["total"] == 1
    assert after["model_runs"]["admitted"] == after["model_runs"]["running"] == 1
    assert after["model_runs"]["state_counts"]["queued"] == 0


def test_projection_precedence_matches_current_work_board():
    assert work_column("reviewed", "earlier_plan", 0, None, None) == "attention"
    assert work_column("pending", None, 1, None, None) == "attention"
    assert work_column("pending", None, 0, {"code": "missing_capability"}, None) == "attention"
    assert work_column("human_reported_done", None, 0, None, None) == "outcomes"
    assert work_column("active", None, 0, None, {"state": "functional_qa_failed"}) == "review"
    assert work_column("active", None, 0, None, {"state": "review_accepted"}) == "progress"
    assert work_column("active", None, 0, None, {"state": "future_unknown"}) == "attention"
