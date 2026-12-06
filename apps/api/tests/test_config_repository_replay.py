"""Verify one reviewed ref movement and identical replay timestamps across database engines."""

from uuid import uuid4

from test_model_connections import master_key  # noqa: F401
from test_run_capabilities import bundle  # noqa: F401
from test_skills import propose
from test_workspace_invitations import parallel


def test_atomic_agent_and_skill_commit_and_branch_compare_and_swap(bundle):
    client, wid = bundle["client"], bundle["wid"]
    root = f"/api/workspaces/{wid}"
    repo = root + "/version-control"
    skill = propose(client, root + "/skills").json()
    agent = client.post(root + "/organization/agents", json={
        "name": "Policy editor", "role": "Writer", "skills": [skill["slug"]],
    })
    assert agent.status_code == 201, agent.text
    agent_id, skill_slug = agent.json()["id"], skill["slug"]

    def reference(view):
        return {key: view[key] for key in ("schema_version", "workspace_id", "resource_kind", "resource_id",
                                          "revision_id", "revision_number", "content_sha256")}

    agent_ref = reference(client.get(f"{root}/organization/agents/{agent_id}/revisions/1").json())
    skill_ref = reference(client.get(f"{repo}/skills/{skill_slug}/revisions").json()["items"][0])
    assert client.post(repo + "/initialize", json={"request_id": str(uuid4())}).status_code == 201
    assert client.post(repo + "/branches", json={"request_id": str(uuid4()), "name": "acceptance", "source": "main",
                       "expected_source_generation": 1, "expected_source_head": None}).status_code == 201
    branch = repo + "/branches/acceptance"

    def body(entries, message):
        return {"request_id": str(uuid4()), "expected_generation": 1, "expected_head": None,
                "message": message, "entries": entries}

    for entries, status in (
        ([agent_ref], 409),
        ([skill_ref, {**agent_ref, "workspace_id": str(uuid4())}], 404),
        ([skill_ref, {**agent_ref, "resource_kind": "private_artifact"}], 422),
    ):
        result = client.post(branch + "/commits", json=body(entries, "Incomplete candidate"))
        assert result.status_code == status, result.text
    assert len(client.get(branch + "/history").json()["items"]) == 1

    first = body([skill_ref, agent_ref], "First exact snapshot")
    second = body([agent_ref, skill_ref], "Second exact snapshot")
    responses = parallel(lambda: client.post(branch + "/commits", json=first),
                         lambda: client.post(branch + "/commits", json=second))
    assert sorted(result.status_code for result in responses) == [201, 409]
    winner = next(i for i, result in enumerate(responses) if result.status_code == 201)
    event = responses[winner].json()
    replay = client.post(branch + "/commits", json=(first, second)[winner])
    assert replay.status_code == 201 and replay.json() == event, replay.text
    history = client.get(branch + "/history").json()["items"]
    assert len(history) == 2 and history[0] == event
    assert event["created_at"].endswith("Z") or event["created_at"].endswith("+00:00")
    tree = client.get(repo + "/commits/" + event["head_commit_id"]).json()["tree"]
    assert {entry["revision"]["revision_id"] for entry in tree["entries"]} == {
        agent_ref["revision_id"], skill_ref["revision_id"],
    }
    assert tree["dependency_lock"] == [{"agent_id": agent_id, "skill_revision": skill_ref}]
