"""Verify current authorization across native Run reads and artifact-derived records."""
import os
from uuid import uuid4

import pytest
from sqlalchemy import select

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
    with secured_client(database_url, signing_key) as client:
        yield client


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
    executor = f"/api/workspaces/{wid}/projects/{project}/execution/executors/{fixture['member']}"
    enrolled = client.put(executor, headers=fixture["admin"], json={"expected_version": 0, "enabled": True})
    assert enrolled.status_code == 200
    version = enrolled.json()["version"]
    run_id = fixture["run"]
    unrelated_id = str(uuid4())
    with fixture["factory"].begin() as session:
        run = session.get(ModelRunRow, run_id)
        run.request_key = session.get(ConversationTurnRow, fixture["turn"]).request_key
        session.add(ProjectConversationRow(workspace_id=wid, conversation_id=fixture["conversation"], project_id=project))
        session.add(ProjectRunRow(workspace_id=wid, run_id=run_id,
                                  conversation_id=fixture["conversation"], executor_version=version))
        session.add(ProjectBudgetRow(workspace_id=wid, project_id=project, limit_microusd=100,
                                     reserved_microusd=run.budget_microusd, spent_microusd=0, version=1))
        session.add(ModelRunRow(id=unrelated_id, workspace_id=wid, request_key=str(uuid4()), agent_id=run.agent_id,
                                budget_microusd=1, config_snapshot_json="{}", state="queued", version=1))
        session.flush()
        for item in (run_id, unrelated_id):
            record_run_state(session, wid, item, 1, "queued")
    path = fixture["path"]
    assert client.post(path + "/pause", headers=owner).status_code == 200
    stream = "/ag-ui/events"
    surfaces = ("", "/events", "/trace", "/history", f"/history/{run_id}/events", stream)
    for suffix in surfaces:
        response = client.get(path + suffix, headers=owner)
        assert response.status_code == 200, (suffix, response.text)
        assert response.headers["cache-control"] == "no-store"
        assert "never expose configuration" not in response.text
        assert client.get(path + suffix, headers=fixture["admin"]).status_code == 404
        assert client.get((path + suffix).replace(wid, other_wid, 1), headers=owner).status_code == 404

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
