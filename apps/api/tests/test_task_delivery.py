"""Real source/edit/static QA pipeline tests, no trusted functional QA claims."""
from agentic_company.db import MissionPatchDraftRow
from agentic_company.mission_executor import process_one as execute_one
from agentic_company.patch_model_worker import process_one as model_one
from agentic_company.patch_snapshot_worker import process_one as snapshot_one
from agentic_company.qa_worker import process_one as qa_one
from agentic_company.task_delivery_worker import process_one as delivery_one
from test_delivery import setup_execution
from agentic_company.mission_delivery import digest


def setup_task(tmp_path, *, database_url=None):
    client, engine, factory, root, base, mid, tree_id, location = setup_execution(tmp_path, database_url=database_url)
    wid = client.get(base + "/" + mid).json()["workspace_id"]
    org = "/api/workspaces/" + wid + "/organization"
    agent = client.post(org + "/agents", json={
        "name": "Developer", "role": "Developer", "capabilities": ["coding"],
    }).json()["id"]
    task_url = base + "/" + mid + "/tasks"
    return client, engine, factory, root, base, mid, tree_id, location, task_url, agent


def new_active_task(client, base, mid, task_url, agent):
    assert client.post(base + "/" + mid + "/approve").status_code == 200
    created = client.post(task_url, json={
        "task_key": "code-task", "title": "Fix documentation example",
        "expected_result": "Change the README documentation with exact evidence",
        "owner_agent_id": agent,
    })
    assert created.status_code == 201, created.text
    task = created.json()
    result = client.post(task_url + "/" + task["id"] + "/start", json={
        "expected_version": task["version"],
    })
    assert result.status_code == 200, result.text
    return result.json()


def develop_body(task, tree_id):
    return {
        "expected_version": task["version"], "worktree_id": tree_id,
        "file_path": "README.md", "instruction": "Fix the documented broken example safely",
        "consent_send_source_to_model": True, "confirm": True,
    }


def test_task_development_needs_exact_consent_and_unique_mission_scope(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location, url, agent = setup_task(tmp_path)
    try:
        task = new_active_task(client, base, mid, url, agent)
        endpoint = url + "/" + task["id"] + "/develop"
        payload = develop_body(task, tree_id)
        assert client.get(endpoint).json() is None
        assert client.post(endpoint, json={**payload, "confirm": False}).status_code == 422
        assert client.post(endpoint, json={
            **payload, "consent_send_source_to_model": False
        }).status_code == 422
        assert client.post(endpoint, json={**payload, "file_path": ".env"}).status_code == 422
        first = client.post(endpoint, json=payload)
        assert first.status_code == 202, first.text
        assert first.json()["state"] == "proposal_queued"
        assert first.json()["functional_tests"] == "not_run"
        assert first.json()["release_ready"] is False
        assert client.post(endpoint, json=payload).json()["patch_id"] == first.json()["patch_id"]
        assert client.post(endpoint, json={
            **payload, "instruction": "Change another file instead"
        }).status_code == 409
    finally:
        client.__exit__(None, None, None)
        engine.dispose()


def test_human_approved_agent_patch_flows_into_static_qa_but_no_done(tmp_path):
    client, engine, factory, root, base, mid, tree_id, location, url, agent = setup_task(tmp_path)
    try:
        task = new_active_task(client, base, mid, url, agent)
        endpoint = url + "/" + task["id"] + "/develop"
        queued = client.post(endpoint, json=develop_body(task, tree_id))
        assert queued.status_code == 202, queued.text
        assert snapshot_one(factory, root)
        assert model_one(factory, "sqlite:///unused", suggest=lambda _draft, state: {
            "replacement": "After: working example\n",
            "rationale": "Replace the broken documentation with a reproducible working example.",
            "suggested_tests": ["Check Markdown content"],
        })
        proposed = client.get(base + "/" + mid + "/patch-draft").json()
        assert proposed["state"] == "proposed"
        assert delivery_one(factory)
        assert client.get(endpoint).json()["state"] == "awaiting_patch_approval"
        assert not delivery_one(factory)
        assert client.get(url + "/" + task["id"]).json()["state"] == "active"
        accepted = client.post(base + "/" + mid + "/patch-draft/accept", json={
            "proposal_id": proposed["id"],
            "expected_proposal_sha256": proposed["proposed_sha256"],
            "confirm": True,
        })
        assert accepted.status_code == 202, accepted.text
        assert delivery_one(factory)
        assert client.get(endpoint).json()["state"] == "awaiting_execution"
        assert execute_one(factory, root)
        assert delivery_one(factory)
        linked = client.get(endpoint).json()
        assert linked["state"] == "qa_queued"
        assert linked["execution_id"] == accepted.json()["execution_id"]
        assert qa_one(factory, root)
        assert delivery_one(factory)
        final = client.get(endpoint).json()
        assert final["state"] == "functional_qa_required"
        assert final["static_qa_state"] == "blocked"
        assert len(final["qa_evidence_sha256"]) == 64
        assert final["functional_tests"] == "not_run"
        assert final["release_ready"] is False
        assert (location / "README.md").read_text() == "After: working example\n"
        assert digest((location / "README.md").read_text()) == proposed["proposed_sha256"]
        assert client.get(url + "/" + task["id"]).json()["state"] == "active"
        assert client.get(url + "/" + task["id"]).json()["evidence_sha256"] is None
    finally:
        client.__exit__(None, None, None)
        engine.dispose()
