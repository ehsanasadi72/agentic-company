"""Exercise bounded Work search over current Task, document and Knowledge identities."""
import os
from uuid import uuid4

import pytest

from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.oidc import SecuritySettings
from test_chat_tool_dispatch import answer
from test_knowledge_sources import source
from test_mission_tasks import approve, close, new, setup
from test_model_connections import master_key  # noqa: F401
from test_project_execution import enroll
from test_task_document_returns import attachment
from test_task_native_execution import native_task, start_task  # noqa: F401


def test_work_search_rechecks_exact_document_and_project_scope(native_task):
    client, factory, models, wid, task_url, task, documents, model = native_task
    root = f"/api/workspaces/{wid}"
    search = root + "/work-search"
    _, admitted = start_task(client, factory, wid, task_url + "/native-run", task)
    provider = answer(model)
    outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, admitted["run_id"],
        send=lambda *_args, **_kwargs: provider)
    assert outcome.state == "completed", outcome
    current = client.get(task_url).json()
    payload = attachment({"child": current, "turn_id": admitted["turn_id"],
        "content": provider["choices"][0]["message"]["content"]})
    recorded = client.post(documents, json={**payload, "title": "Investigate recorded result"})
    assert recorded.status_code == 201, recorded.text
    document = recorded.json()
    sources = root + "/knowledge/sources"
    published = client.post(sources, json=source("Investigate corpus",
        "Investigate the controlled test corpus across the workflow.", "workspace"))
    assert published.status_code == 201, published.text
    knowledge = published.json()
    private = client.post(root + "/memory", json={"request_id": str(uuid4()), "kind": "fact",
        "content": "Investigate internal-synthetic-marker"})
    assert private.status_code == 201, private.text

    initial = client.get(search, params={"q": "Investigate"})
    assert initial.status_code == 200 and initial.headers["Cache-Control"] == "no-store", initial.text
    results = initial.json()
    assert results["coverage"] == "bounded" and "total" not in results and len(results["tasks"]) <= 20
    assert {row["id"] for row in results["tasks"]} == {task["id"]}
    assert "internal-synthetic-marker" not in initial.text
    assert any(hit["source_id"] == knowledge["id"] for hit in results["knowledge"])
    ordinary = client.get(root + "/knowledge/search", params={"q": "Investigate"})
    assert ordinary.status_code == 200 and any(
        hit["source_id"] == knowledge["id"] for hit in ordinary.json()["items"]), ordinary.text
    assert len(results["documents"]) == 1
    item = results["documents"][0]
    assert item["id"] == document["id"] and item["revision"] == document["revision"]
    assert item["content_sha256"] == document["content_sha256"]
    preview_path = f"{documents}/{item['id']}/preview"
    pins = {"revision": item["revision"], "sha256": item["content_sha256"]}
    visible = client.get(preview_path, params=pins)
    assert visible.status_code == 200 and visible.json()["content"] == "A recorded answer", visible.text
    assert client.get(search, params={"q": "x" * 121}).status_code == 422
    assert client.get(search, params={"q": "Investigate", "tasks_after": "0"*64 + ":" + task["id"]}).status_code == 422

    project, execution = enroll(client, root, "Work search access")
    link = client.put(f"{root}/projects/{project}/tasks/{task['id']}")
    assert link.status_code == 200, link.text
    linked = client.get(search, params={"q": "Investigate"}).json()
    assert {row["id"] for row in linked["tasks"]} == {task["id"]}
    assert linked["documents"] == []  # The existing output is pinned to the original Task scope.
    revoked = client.put(execution + "/executors/local-operator", json={"enabled": False, "expected_version": 1})
    assert revoked.status_code == 200, revoked.text
    result = client.get(search, params={"q": "Investigate"}).json()
    assert result["tasks"] == result["documents"] == []
    preview = client.get(preview_path, params=pins)
    assert preview.status_code in {403, 404, 409} and "A recorded answer" not in preview.text
    removed = client.delete(sources + "/" + knowledge["id"], params={"expected_version": 1})
    assert removed.status_code == 204, removed.text
    assert client.get(search, params={"q": "Investigate"}).json()["knowledge"] == []
    assert client.get(root + "/knowledge/search", params={"q": "Investigate"}).json()["items"] == []


@pytest.fixture
def search_mission(tmp_path, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, _, wid, _, tasks, _ = setup(tmp_path, database_url=api_url)
    try:
        approve(client, tasks)
        yield client, wid, tasks
    finally:
        close(client, engine)


def test_work_search_cursor_uses_current_workspace_query_and_visible_anchor(search_mission):
    client, wid, tasks = search_mission
    root = f"/api/workspaces/{wid}"
    search = root + "/work-search"
    ids = {new(client, tasks, f"page-fixture-{position}")["id"] for position in range(22)}
    state = client.get(search, params={"q": "page-fixture"})
    assert state.status_code == 200, state.text
    first = state.json()
    cursor = first["task_next_cursor"]
    assert len(first["tasks"]) == 20 and cursor is not None
    next_page = client.get(search, params={"q": "page-fixture", "tasks_after": cursor})
    assert next_page.status_code == 200, next_page.text
    second = next_page.json()
    second_ids = {row["id"] for row in second["tasks"]}
    first_ids = {row["id"] for row in first["tasks"]}
    assert first_ids.isdisjoint(second_ids) and first_ids | second_ids == ids
    assert second["task_next_cursor"] is None

    elsewhere = client.post("/api/workspaces", json={"name": "Search scope fixture", "blueprint_id": "blank"})
    assert elsewhere.status_code == 201, elsewhere.text
    foreign = search.replace(wid, elsewhere.json()["id"])
    assert client.get(foreign, params={"q": "page-fixture"}).json()["tasks"] == []
    assert client.get(foreign, params={"q": "page-fixture", "tasks_after": cursor}).status_code == 422
    assert client.get(search, params={"q": "page-fi", "tasks_after": cursor}).status_code == 422

    project, execution = enroll(client, root, "Revoked page anchor")
    anchor = first["tasks"][-1]["id"]
    linked = client.put(f"{root}/projects/{project}/tasks/{anchor}")
    assert linked.status_code == 200, linked.text
    disabled = client.put(execution + "/executors/local-operator", json={"enabled": False, "expected_version": 1})
    assert disabled.status_code == 200, disabled.text
    rejected = client.get(search, params={"q": "page-fixture", "tasks_after": cursor})
    assert rejected.status_code == 409, rejected.text
