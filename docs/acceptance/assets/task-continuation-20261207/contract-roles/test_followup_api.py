"""Integration gates for named readiness and digest-bound template setup changes."""
from uuid import uuid4

import pytest

from agentic_company.db import ModelBudgetReservationRow, ModelConnectionRow, ModelRunRow, SkillRevisionRow
from test_model_connections import body, master_key  # noqa: F401
from test_model_profiles import profile
from test_native_role_presets import owner, reviewed_team  # noqa: F401
from test_security import signing_key  # noqa: F401
from test_skills import activate, evaluate, propose
from test_workspace_invitations import oidc_workspace  # noqa: F401


@pytest.mark.parametrize(("damage", "blocker"), [
    ("model", "MODEL_DISABLED"), ("provider", "CONNECTION_DISABLED"),
    ("credential", "CREDENTIAL_UNAVAILABLE"), ("quota", "AGENT_MODEL_QUOTA_EXCEEDED")])
def test_named_readiness_tracks_live_setup_without_spend(owner, oidc_workspace, master_key, damage, blocker):
    api, root = owner
    wid = oidc_workspace.wid
    _, _, _, team = reviewed_team(api, root, "research-writing-v1")
    agent = team["agent_ids"]["writer"]
    providers = root + "/model-connections"
    provider = api.post(providers, json=body())
    assert provider.status_code == 201, provider.text
    provider_path = providers + "/" + provider.json()["id"]
    model = api.post(provider_path + "/models", json=profile())
    assert model.status_code == 201, model.text
    model_id = model.json()["id"]
    path = provider_path + "/models/" + model_id
    binding = providers + "/agent-bindings/" + agent
    versions = {"expected_version": 0, "expected_model_version": 1, "expected_connection_version": 1}
    assert api.put(binding, json={**versions, "model_id": model_id}).status_code == 200
    presets = binding + "/presets"
    selected = api.put(presets + "/balanced", json={**versions, "model_profile_id": model_id})
    assert selected.status_code == 200, selected.text

    def listed():
        result = api.get(presets)
        assert result.status_code == 200, result.text
        item = result.json()["items"][0]
        assert item["configured_enabled"] and item["model_profile_id"] == model_id
        return item["execution_available"], item["execution_blocker"]

    assert listed() == (False, "CAPACITY_NOT_CONFIGURED")
    pins = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
    assert api.put(path + "/capacity", json={**pins, "context_tokens": 4096,
            "output_tokens": 128, "source_kind": "operator_contract"}).status_code == 200
    assert listed() == (False, "PRICE_NOT_CONFIGURED")
    assert api.put(path + "/pricing", json={**pins, "input_microusd_per_million": 1000000,
            "output_microusd_per_million": 1000000}).status_code == 200
    budget = providers + "/budget-policy/current"
    assert api.put(budget, json={"expected_version": 0, "limit_microusd": 100}).status_code == 200
    assert listed() == (False, "BUDGET_EXCEEDED")
    assert api.put(budget, json={"expected_version": 1, "limit_microusd": 10000}).status_code == 200
    before = api.get(budget).json()
    assert listed() == (True, None)
    if damage == "model":
        result = api.post(path + "/disable", json={"expected_version": 1, "expected_connection_version": 1})
        assert result.status_code == 200, result.text
    elif damage == "provider":
        assert api.post(provider_path + "/disable", json={"expected_version": 1}).status_code == 200
    elif damage == "credential":
        with oidc_workspace.factory.begin() as s:
            s.get(ModelConnectionRow, provider.json()["id"]).credential_envelope = "invalid-fixture-envelope"
    else:
        with oidc_workspace.factory.begin() as s:
            for _ in range(16):
                run = ModelRunRow(workspace_id=wid, agent_id=agent, request_key=str(uuid4()),
                                  budget_microusd=1, config_snapshot_json="{}")
                s.add(run)
                s.flush()
                s.add(ModelBudgetReservationRow(workspace_id=wid, run_id=run.id, reserved_microusd=1))
    assert listed() == (False, blocker)
    assert api.get(budget).json() == before
    with oidc_workspace.factory() as s:
        for cls in (ModelRunRow, ModelBudgetReservationRow):
            assert s.query(cls).filter_by(workspace_id=wid).count() == (16 if damage == "quota" else 0)


def test_scoped_preview_digest_reflects_activation_and_corruption(owner, oidc_workspace):
    api, root = owner
    templates = root + "/organization/templates"
    skills = root + "/skills"
    revision = propose(api, skills)
    assert revision.status_code == 201, revision.text
    revision = revision.json()
    slug = revision["slug"]
    definition = {"name": "Checked role template", "team_name": "Checks", "roles": [
        {"key": "reviewer", "title": "Reviewer", "skills": [slug]}]}
    template = api.post(templates, json={"definition": definition})
    assert template.status_code == 201, template.text
    route = templates + "/" + template.json()["id"] + "/apply"

    def preview():
        response = api.post(route, json={"dry_run": True})
        assert response.status_code == 200, response.text
        return response.json()

    pending = preview()
    assert pending["plan_sha256"] == preview()["plan_sha256"]
    assert any(slug in warning for warning in pending["agents"][0]["setup_required"])
    assert evaluate(api, skills, revision).status_code == 200
    assert activate(api, skills, revision).status_code == 200
    ready = preview()
    assert ready["plan_sha256"] != pending["plan_sha256"]
    assert not any(slug in warning for warning in ready["agents"][0].get("setup_required", []))
    assert api.post(route, json={"expected_plan_sha256": pending["plan_sha256"]}).status_code == 409
    with oidc_workspace.factory.begin() as s:
        s.get(SkillRevisionRow, revision["id"]).content_sha256 = "0" * 64
    damaged = preview()
    assert damaged["plan_sha256"] != ready["plan_sha256"]
    assert any(slug in warning for warning in damaged["agents"][0]["setup_required"])
    assert api.post(route, json={"expected_plan_sha256": ready["plan_sha256"]}).status_code == 409
    assert api.get(root + "/organization/teams").json() == []
