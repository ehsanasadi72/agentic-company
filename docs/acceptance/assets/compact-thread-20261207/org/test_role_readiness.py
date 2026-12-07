"""Acceptance probes for truthful role and declared Skill setup."""
import pytest

from test_model_connections import master_key  # noqa: F401
from test_native_role_presets import model, owner, reviewed_team  # noqa: F401
from test_security import grant, signing_key, workspace  # noqa: F401
from test_skills import activate, evaluate, propose
from test_workspace_invitations import oidc_workspace  # noqa: F401


@pytest.mark.parametrize("disabled", [False, True], ids=["unpriced", "disabled"])
def test_unready_named_model_preset_never_advertises_execution(owner, master_key, disabled):
    api, root = owner
    _, _, _, team = reviewed_team(api, root, "research-writing-v1")
    writer = team["agent_ids"]["writer"]
    binding = root + "/model-connections/agent-bindings/" + writer
    selected = model(api, root)
    versions = {"expected_version": 0, "expected_model_version": 1, "expected_connection_version": 1}
    assert api.put(binding, json={**versions, "model_id": selected}).status_code == 200
    configured = api.put(binding + "/presets/balanced", json={**versions, "model_profile_id": selected})
    assert configured.status_code == 200
    if disabled:
        result = api.put(root + "/organization/agents/" + writer,
                         json={"role": "Writer", "expected_version": 1, "enabled": False})
        assert result.status_code == 200 and not result.json()["enabled"]
    quote = api.get(binding, params={"include_consultation_readiness": True}).json()
    assert not quote["consultation_readiness"]["ready"] and quote["consultation_readiness"]["blocker"]
    named = api.get(binding + "/presets").json()["items"][0]
    assert named["execution_available"] is False, (disabled, quote["consultation_readiness"], named["execution_available"])


@pytest.mark.parametrize("foreign", [False, True], ids=["missing", "foreign-only"])
def test_template_preview_or_apply_identifies_unavailable_declared_skill(owner, oidc_workspace, foreign):
    api, root = owner
    slug = "incident-diagnosis"
    if foreign:
        other_id = workspace(api, oidc_workspace.token, "Other Skill workspace")
        grant(api, oidc_workspace.token, other_id, "preset-owner-" + oidc_workspace.wid, "admin")
        other = "/api/workspaces/" + other_id
        skills = other + "/skills"
        revision = propose(api, skills)
        assert revision.status_code == 201
        assert evaluate(api, skills, revision.json()).status_code == 200
        assert activate(api, skills, revision.json()).status_code == 200
    role = {"key": "writer", "title": "Writer", "skills": [slug]}
    templates = root + "/organization/templates"
    template = api.post(templates, json={"definition": {"name": "Declared Skill", "team_name": "New team",
                                                        "roles": [role]}})
    assert template.status_code == 201
    route = templates + "/" + template.json()["id"] + "/apply"
    response = api.post(route, json={"dry_run": True})
    if response.status_code in {404, 409, 422}:
        return
    assert response.status_code == 200
    plan = response.json()
    if plan["conflicts"] or plan["agents"][0].get("setup_required"):
        return
    applied = api.post(route, json={"expected_plan_sha256": plan["plan_sha256"]})
    assert applied.status_code in {404, 409, 422}, (foreign, plan["agents"], applied.status_code)
