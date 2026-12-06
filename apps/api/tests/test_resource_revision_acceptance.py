"""Verify Agent and Skill revision history through their public API routes."""

import os

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from agentic_company.db import SkillRevisionRow
from agentic_company.main import create_app
from test_skills import MANIFEST, activate, evaluate, propose
from test_workspace_invitations import parallel


@pytest.fixture
def workspace_api(tmp_path, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    app = create_app(api_url or f"sqlite:///{tmp_path / 'revision.db'}")
    with TestClient(app) as client:
        roots = []
        for name in ("Research team", "Unrelated team"):
            created = client.post("/api/workspaces", json={"name": name, "blueprint_id": "blank"})
            assert created.status_code == 201, created.text
            roots.append(f"/api/workspaces/{created.json()['id']}")
        yield client, app.state.security.factory, roots


def test_agent_revision_history_preserves_original_and_has_one_cas_winner(workspace_api):
    client, _, (root, other_root) = workspace_api
    agents = root + "/organization/agents"
    created = client.post(agents, json={"name": "Researcher", "role": "Literature review"})
    assert created.status_code == 201, created.text
    agent_id = created.json()["id"]
    path = f"{agents}/{agent_id}"
    before = client.get(path + "/revisions/1")
    assert before.status_code == 200 and before.json()["definition"]["role"] == "Literature review"
    digest = before.json()["content_sha256"]

    def edit(role):
        return client.put(path, json={"expected_version": 1, "role": role, "capabilities": ["research"]})

    outcomes = parallel(lambda: edit("Research lead"), lambda: edit("Evidence reviewer"))
    assert sorted(result.status_code for result in outcomes) == [200, 409], [result.text for result in outcomes]
    winner = next(result.json() for result in outcomes if result.status_code == 200)
    assert winner["id"] == agent_id and winner["version"] == 2

    historical = client.get(path + "/revisions/1").json()
    current = client.get(path + "/revisions/2").json()
    assert historical["content_sha256"] == digest
    assert historical["definition"]["role"] == "Literature review"
    assert current["definition"]["role"] == winner["role"] and current["content_sha256"] != digest
    assert client.get(path + "/revisions/3").status_code == 404
    assert client.get(path.replace(root, other_root) + "/revisions").status_code == 404


def test_skill_history_reuses_actually_activated_revision_and_rejects_foreign_refs(workspace_api):
    client, _, (root, other_root) = workspace_api
    skills = root + "/skills"
    history = f"{root}/version-control/skills/{MANIFEST['slug']}"
    first = propose(client, skills)
    assert first.status_code == 201, first.text
    first = first.json()
    assert evaluate(client, skills, first).status_code == 200
    assert activate(client, skills, first).status_code == 200
    revised = propose(client, skills, {**MANIFEST, "instructions": MANIFEST["instructions"] + " Cite one finding."}, 1)
    assert revised.status_code == 201, revised.text
    second = revised.json()
    assert evaluate(client, skills, second).status_code == 200
    foreign = propose(client, other_root + "/skills").json()
    assert evaluate(client, other_root + "/skills", foreign).status_code == 200
    versions = client.get(history + "/revisions").json()["items"]
    assert [(entry["revision_id"], entry["active"]) for entry in versions] == [
        (second["id"], False), (first["id"], True),
    ]
    assert versions[1]["content_sha256"] == first["content_sha256"]
    params = {"from_revision": first["id"], "to_revision": second["id"]}
    diff = client.get(history + "/revision-diff", params=params)
    assert diff.status_code == 200, diff.text
    assert [field["field"] for field in diff.json()["changes"]] == ["instructions"]
    denied = client.get(history + "/revision-diff", params={**params, "to_revision": foreign["id"]})
    assert denied.status_code == 404, denied.text
    assert activate(client, skills, second, generation=1).status_code == 200
    updated = client.get(history + "/revisions").json()["items"]
    assert [entry["active"] for entry in updated] == [True, False]


def test_skill_corrupted_legacy_revision_cannot_appear_as_usable(workspace_api):
    client, factory, (root, _) = workspace_api
    wid = root.rsplit("/", 1)[-1]
    skills = root + "/skills"
    first = propose(client, skills).json()
    assert evaluate(client, skills, first).status_code == 200
    assert activate(client, skills, first).status_code == 200

    owner = os.getenv("AGENTIC_COMPANY_TEST_QA_OWNER_URL")
    if os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL"):
        assert owner
    engine = create_engine(owner) if owner else factory.kw["bind"]
    try:
        # Simulate damaged historical storage, then read via the restricted API.
        with Session(engine) as session, session.begin():
            row = session.scalar(select(SkillRevisionRow).filter_by(id=first["id"], workspace_id=wid))
            row.content_sha256 = "0" * 64
    finally:
        if owner:
            engine.dispose()

    history = client.get(f"{root}/version-control/skills/{first['slug']}/revisions").json()["items"]
    assert history == [{"revision_number": 1, "available": False,
                        "evaluation_state": "schema_valid", "active": False}]
    failure = activate(client, skills, {**first, "content_sha256": "0" * 64}, generation=1)
    assert failure.status_code == 409, failure.text
