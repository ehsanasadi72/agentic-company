"""Verify current authorization across native Run reads and artifact-derived records."""
import os
from uuid import uuid4

import pytest
from sqlalchemy import select, text

from agentic_company.db import ConversationTurnRow, ModelRunRow
from agentic_company.project_scope_models import ProjectBudgetRow, ProjectConversationRow, ProjectRunRow
from agentic_company.run_events import ModelRunStateEventRow, record_run_state
from test_knowledge_lifecycle import pinned
from test_managed_artifacts import upload
from test_native_run_projection import private_run  # noqa: F401
from test_security import grant, secured as sqlite_security, secured_client, signing_key, workspace  # noqa: F401


@pytest.fixture
def secured(request, signing_key, monkeypatch):
    database_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if not database_url:
        yield request.getfixturevalue("sqlite_security")
        return
    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with secured_client(database_url, signing_key) as context:
        _, app, _, _ = context
        with app.state.security.factory() as session:
            assert session.bind.dialect.name == "postgresql"
            assert session.scalar(text("SELECT current_user")) == "agentic_company_api"
        yield context


def test_native_run_surfaces_reauthorize_owner_project_and_reconnect_cursor(private_run):
    fixture = private_run
    client, token = fixture["client"], fixture["token"]
    wid, owner = fixture["wid"], fixture["owner"]
    project_body = {"request_id": str(uuid4()), "name": "Primary assigned project"}
    project_response = client.post(f"/api/workspaces/{wid}/projects", headers=owner, json=project_body)
    assert project_response.status_code == 201
    project = project_response.json()["id"]
    other_wid = workspace(client, token, "Separate workspace")
    grant(client, token, other_wid, "member", "editor")
    assert client.post(f"/api/workspaces/{other_wid}/projects", headers=owner,
        json={**project_body, "request_id": str(uuid4()), "name": "Separate assigned project"}).status_code == 201
    second_project = client.post(f"/api/workspaces/{wid}/projects", headers=owner,
        json={"request_id": str(uuid4()), "name": "Second assigned project"})
    assert second_project.status_code == 201
    second_project_id = second_project.json()["id"]
    assignments = {}
    for project_id in (project, second_project_id):
        executor_path = f"/api/workspaces/{wid}/projects/{project_id}/execution/executors/{fixture['member']}"
        enrolled = client.put(executor_path, headers=fixture["admin"], json={"expected_version": 0, "enabled": True})
        assert enrolled.status_code == 200
        assignments[project_id] = (executor_path, enrolled.json()["version"])
    executor, version = assignments[project]
    run_id = fixture["run"]
    with fixture["factory"]() as session:
        agent_id = session.get(ModelRunRow, run_id).agent_id
    base = f"/api/workspaces/{wid}/conversations"
    second_conversation = client.post(base, headers=owner,
        json={"request_id": str(uuid4()), "title": "Second private fixture", "agent_id": agent_id})
    assert second_conversation.status_code == 201
    second_conversation_id = second_conversation.json()["id"]
    second_path = f"{base}/{second_conversation_id}"
    second_message = client.post(second_path + "/messages", headers=owner,
        json={"request_id": str(uuid4()), "content": "Second Project request"})
    assert second_message.status_code == 201
    second_turn = client.post(second_path + "/turns", headers=owner,
        json={"request_id": str(uuid4()), "message_id": second_message.json()["id"]})
    assert second_turn.status_code == 201
    second_turn_id = second_turn.json()["id"]
    second_path += f"/turns/{second_turn_id}/run"
    unrelated_id = str(uuid4())
    with fixture["factory"].begin() as session:
        run = session.get(ModelRunRow, run_id)
        other_turn = session.get(ConversationTurnRow, second_turn_id)
        run.request_key = session.get(ConversationTurnRow, fixture["turn"]).request_key
        session.add(ProjectConversationRow(workspace_id=wid, conversation_id=fixture["conversation"], project_id=project))
        session.add(ProjectRunRow(workspace_id=wid, run_id=run_id,
                                  conversation_id=fixture["conversation"], executor_version=version))
        session.add(ProjectBudgetRow(workspace_id=wid, project_id=project, limit_microusd=100,
                                     reserved_microusd=run.budget_microusd, spent_microusd=0, version=1))
        session.add(ModelRunRow(id=unrelated_id, workspace_id=wid, request_key=other_turn.request_key, agent_id=agent_id,
                                budget_microusd=1, config_snapshot_json="{}", state="queued", version=1))
        session.add(ProjectConversationRow(workspace_id=wid, conversation_id=second_conversation_id,
                                           project_id=second_project_id))
        session.add(ProjectRunRow(workspace_id=wid, run_id=unrelated_id, conversation_id=second_conversation_id,
                                  executor_version=assignments[second_project_id][1]))
        session.flush()
        other_turn.run_id, other_turn.state, other_turn.blocked_reason = unrelated_id, "queued", ""
        for item in (run_id, unrelated_id):
            record_run_state(session, wid, item, 1, "queued")
    path = fixture["path"]
    assert client.post(path + "/pause", headers=owner).status_code == 200
    stream = "/ag-ui/events"
    surfaces = ("", "/events", "/trace", "/history", f"/history/{run_id}/events", stream)
    assert client.get(second_path, headers=owner).json()["id"] == unrelated_id
    for suffix in surfaces:
        response = client.get(path + suffix, headers=owner)
        assert response.status_code == 200, (suffix, response.text)
        assert response.headers["cache-control"] == "no-store"
        assert "never expose configuration" not in response.text
        assert client.get(path + suffix, headers=fixture["admin"]).status_code == 404
        assert client.get((path + suffix).replace(wid, other_wid, 1), headers=owner).status_code == 404
        assert client.get(path.replace(fixture["turn"], second_turn_id, 1) + suffix, headers=owner).status_code == 404

    for role in ("viewer", "editor", "reviewer"):
        grant(client, token, wid, f"separate-{role}", role)
        headers = {"Authorization": "Bearer " + token(f"separate-{role}")}
        for suffix in surfaces:
            assert client.get(path + suffix, headers=headers).status_code == 404
    with fixture["factory"]() as session:
        own_cursor = session.scalar(select(ModelRunStateEventRow.id).filter_by(run_id=run_id, run_version=1))
        unrelated_cursor = session.scalar(select(ModelRunStateEventRow.id).filter_by(run_id=unrelated_id))
    replay = client.get(path + stream, headers={**owner, "Last-Event-ID": f"{run_id}:{own_cursor}"})
    assert replay.status_code == 200 and '"state":"paused"' in replay.text
    assert f"id: {run_id}:{own_cursor}\n" not in replay.text
    for cursor in (f"{unrelated_id}:{unrelated_cursor}", f"{run_id}:{unrelated_cursor}"):
        assert client.get(path + stream, headers={**owner, "Last-Event-ID": cursor}).status_code == 409
    assert client.get(path + "/trace", headers=owner, params={"run_id": unrelated_id}).status_code == 404
    assert client.get(path + f"/history/{unrelated_id}/events", headers=owner).status_code == 404

    revoked = client.put(executor, headers=fixture["admin"], json={"expected_version": version, "enabled": False})
    assert revoked.status_code == 200
    for suffix in surfaces:
        response = client.get(path + suffix, headers=owner)
        assert response.status_code == 404 and run_id not in response.text
    for action in ("/pause", "/cancel"):
        assert client.post(path + action, headers=owner).status_code == 404
    assert client.get(second_path, headers=owner).json()["id"] == unrelated_id


def test_shared_artifact_revocation_invalidates_current_citation_download_and_export(secured):
    client, _, token, _ = secured
    wid, other_wid = workspace(client, token), workspace(client, token, "Other source workspace")
    grant(client, token, wid, "reader", "viewer")
    grant(client, token, other_wid, "reader", "viewer")
    admin = {"Authorization": "Bearer " + token()}
    reader = {"Authorization": "Bearer " + token("reader")}
    created = upload(client, wid, b"Shared fixture SKU-52", headers=admin, visibility="workspace")
    assert created.status_code == 201
    artifact_id = created.json()["id"]
    prefix = f"/api/workspaces/{wid}"
    imported = client.post(prefix + "/knowledge/sources/from-artifact", headers=admin,
        json={"request_id": str(uuid4()), "title": "Shared artifact source", "artifact_id": artifact_id})
    assert imported.status_code == 201
    source_id = imported.json()["id"]
    hit = client.get(prefix + "/knowledge/search", headers=reader, params={"q": "SKU-52"}).json()["items"][0]
    citation = {key: hit[key] for key in ("source_id", "revision", "content_sha256", "start", "end", "quote")}
    assert citation["source_id"] == source_id
    verify = prefix + "/knowledge/citations/verify"
    export = prefix + f"/knowledge/sources/{source_id}/export"
    artifact = prefix + f"/artifacts/{artifact_id}"
    assert client.post(verify, headers=reader, json=citation).status_code == 200
    assert client.get(export, headers=reader, params=pinned()).status_code == 200
    assert client.get(artifact + "/content", headers=reader).content == b"Shared fixture SKU-52"
    assert client.post(verify.replace(wid, other_wid, 1), headers=reader, json=citation).status_code == 404
    assert client.get(export.replace(wid, other_wid, 1), headers=reader, params=pinned()).status_code == 404
    assert client.delete(artifact, headers=admin).status_code == 204
    assert client.post(verify, headers=reader, json=citation).status_code == 404
    assert client.get(export, headers=reader, params=pinned()).status_code == 404
    assert client.get(artifact + "/content", headers=reader).status_code == 404
