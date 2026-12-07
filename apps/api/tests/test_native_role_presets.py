"""Verify specialist preparation, exact replay and explicit model authority."""
from copy import deepcopy
from uuid import uuid4

import pytest

from test_model_connections import body, master_key  # noqa: F401
from test_model_profiles import profile
from test_security import grant, signing_key, workspace  # noqa: F401
from test_workspace_invitations import oidc_workspace  # noqa: F401


@pytest.fixture
def owner(oidc_workspace):
    client = oidc_workspace.admin
    subject = "preset-owner-" + oidc_workspace.wid
    grant(client, oidc_workspace.token, oidc_workspace.wid, subject, "admin")
    client.headers.update({"Authorization": "Bearer " + oidc_workspace.token(subject)})
    return client, oidc_workspace.url


def reviewed_team(client, root, template):
    route = root + "/organization/templates/" + template + "/apply"
    preview = client.post(route, json={"dry_run": True})
    assert preview.status_code == 200, preview.text
    plan = preview.json()
    assert plan["version"] == 1 and not plan["conflicts"]
    confirmed = {"expected_plan_sha256": plan["plan_sha256"]}
    applied = client.post(route, json=confirmed)
    assert applied.status_code == 201, applied.text
    return route, plan, confirmed, applied.json()


@pytest.mark.parametrize(("template", "presets"), [
    ("research-writing-v1", {"researcher": "tool_use", "writer": "balanced"}),
    ("engineering-verification-v1", {"engineer": "tool_use", "reviewer": "structured_output"}),
])
def test_reviewed_specialists_match_preview_and_replay_after_customization(owner, template, presets):
    api, root = owner
    route, plan, confirmation, team = reviewed_team(api, root, template)
    assert {r["key"]: r["suggested_model_preset"] for r in plan["agents"]} == presets
    profiles = {a["id"]: a for a in api.get(root + "/organization/agents").json()}
    for role in plan["agents"]:
        aid = team["agent_ids"][role["key"]]
        agent = profiles[aid]
        assert agent["name"] == role["name"] and agent["role"] == role["title"]
        assert agent["capabilities"] == role["capabilities"] and agent["skills"] == role["skills"] == []
        assert role["suggested_guidance"] and role["setup_required"]
        binding = root + "/model-connections/agent-bindings/" + aid
        status = api.get(binding, params={"include_consultation_readiness": True}).json()
        assert status["model_profile_id"] is None and not status["execution_available"]
        assert not status["consultation_readiness"]["ready"] and status["consultation_readiness"]["blocker"]
        assert api.get(binding + "/presets").json()["items"] == []
        assert api.get(root + "/organization/agents/" + aid + "/tool-grants").json()["items"] == []
    path = root + "/organization/agents/" + aid
    updated = api.put(path, json={"role": "Manual specialist", "expected_version": 1, "enabled": False})
    assert updated.status_code == 200
    replay = api.post(route, json=confirmation)
    assert replay.status_code == 200 and replay.json() == team
    current = api.get(root + "/organization/agents").json()
    assert len(current) == len(profiles)
    assert next(a for a in current if a["id"] == aid) == updated.json()


def model(api, root):
    connections = root + "/model-connections"
    provider = api.post(connections, json=body())
    assert provider.status_code == 201, provider.text
    created = api.post(connections + "/" + provider.json()["id"] + "/models", json={**profile(), "tool_calling_enabled": False})
    assert created.status_code == 201, created.text
    return created.json()["id"]


def test_suggested_preset_requires_scoped_authorized_explicit_binding(owner, oidc_workspace, master_key):
    api, root = owner
    _, _, _, team = reviewed_team(api, root, "research-writing-v1")
    binding = root + "/model-connections/agent-bindings/" + team["agent_ids"]["writer"]
    other_id = workspace(api, oidc_workspace.token, "Outside preset workspace")
    grant(api, oidc_workspace.token, other_id, "preset-owner-" + oidc_workspace.wid, "admin")
    other = "/api/workspaces/" + other_id
    value = {"expected_version": 0, "expected_model_version": 1, "expected_connection_version": 1}
    for invalid in [str(uuid4()), model(api, other)]:
        assert api.put(binding, json={**value, "model_id": invalid}).status_code == 404
    selected = model(api, root)
    grant(api, oidc_workspace.token, oidc_workspace.wid, "review-member", "reviewer")
    reader = {"Authorization": "Bearer " + oidc_workspace.token("review-member")}
    assert api.put(binding, json={**value, "model_id": selected}, headers=reader).status_code == 403
    mapped = api.put(binding, json={**value, "model_id": selected})
    assert mapped.status_code == 200 and mapped.json()["model_profile_id"] == selected
    preset = {**value, "model_profile_id": selected}
    assert api.put(binding + "/presets/balanced", json=preset, headers=reader).status_code == 403
    assert api.put(binding + "/presets/tool_use", json=preset).status_code == 422
    accepted = api.put(binding + "/presets/balanced", json=preset)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["model_profile_id"] == selected
    assert api.get(binding + "/presets").json()["items"] == [accepted.json()]


def test_upgrade_preserves_specialist_customization_and_rejects_grant_metadata(owner):
    api, root = owner
    templates = root + "/organization/templates"
    role = {"key": "writer", "title": "Writer", "capabilities": ["writing"]}
    definition = {"name": "Reviewed writing", "team_name": "Writing team", "roles": [role]}
    for prohibited in ["model_id", "tool_grants"]:
        invalid = {**definition, "roles": [{**role, prohibited: "outside-template-authority"}]}
        assert api.post(templates, json={"definition": invalid}).status_code == 422
    first = api.post(templates, json={"definition": definition})
    assert first.status_code == 201
    _, _, _, team = reviewed_team(api, root, first.json()["id"])
    aid = team["agent_ids"]["writer"]
    update = {"expected_version": 1, "role": "Writer", "capabilities": ["editing"], "enabled": False}
    assert api.put(root + "/organization/agents/" + aid, json=update).status_code == 200
    incoming = deepcopy(definition)
    incoming["roles"][0]["title"] = "Senior writer"
    revised = api.post(templates + "/" + first.json()["id"] + "/revise",
                       json={"definition": incoming, "expected_version": 1})
    assert revised.status_code == 201
    route = templates + "/" + revised.json()["id"] + "/apply"
    upgrade = {"upgrade_team_id": team["team_id"]}
    preview = api.post(route, json={**upgrade, "dry_run": True}).json()
    assert not preview["conflicts"]
    confirm = {**upgrade, "expected_plan_sha256": preview["plan_sha256"]}
    first_apply = api.post(route, json=confirm)
    assert first_apply.status_code == 200 and first_apply.json()["agent_ids"] == team["agent_ids"]
    assert api.post(route, json=confirm).json() == first_apply.json()
    current = next(a for a in api.get(root + "/organization/agents").json() if a["id"] == aid)
    assert current["role"] == "Senior writer" and current["capabilities"] == ["editing"]
    assert not current["enabled"]
