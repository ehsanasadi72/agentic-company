"""The company constitution can only intersect and narrow trusted authority."""
from hashlib import sha256

import pytest

from agentic_company.authorized_routes import WORKSPACE_ROUTE_POLICY
from agentic_company.company_constitution import (
    POLICY_SCHEMA_VERSION,
    POLICY_VERSION,
    PolicyLayer,
    evaluate_policy,
    intersect_policy_layers,
)
from agentic_company.db import MissionApprovalRow, MissionRow
from agentic_company.mission_graph import PlanDraft
from agentic_company.security import allowed
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def layer(level, *, allow=None, deny=(), scopes=(), limits=(), approvals=(), version="test/v1"):
    return PolicyLayer(
        level=level,
        version=version,
        allow_actions=None if allow is None else frozenset(allow),
        deny_actions=frozenset(deny),
        scope_constraints=tuple(scopes),
        limits=tuple(limits),
        required_approvals=frozenset(approvals),
    )


def test_child_allow_set_cannot_widen_platform_actions():
    policy = (layer("platform", allow={"read", "write"}), layer("workspace", allow={"read"}))
    assert evaluate_policy(policy, "read").allowed
    decision = evaluate_policy(policy, "write")
    assert not decision.allowed
    assert decision.reason == "not_in_parent_allow_set"


def test_deny_union_overrides_every_allow_set():
    policy = (
        layer("platform", allow={"read", "delete"}),
        layer("workspace", allow={"read", "delete"}, deny={"delete"}),
        layer("project", allow={"read", "delete"}),
    )
    decision = evaluate_policy(policy, "delete")
    assert not decision.allowed
    assert decision.reason == "explicit_deny"


def test_child_scope_cannot_widen_or_cross_workspace():
    policy = (
        layer("platform", allow={"project.execute"}),
        layer("workspace", allow={"project.execute"}, scopes=(("workspace_id", "w1"),)),
        layer("project", allow={"project.execute"}, scopes=(("project_id", "p1"),)),
    )
    assert evaluate_policy(policy, "project.execute", scope={"workspace_id": "w1", "project_id": "p1"}).allowed
    decision = evaluate_policy(policy, "project.execute", scope={"workspace_id": "w2", "project_id": "p1"})
    assert not decision.allowed
    assert decision.reason == "scope_mismatch"


def test_conflicting_scope_layers_fail_closed():
    policy = (
        layer("platform", allow={"read"}, scopes=(("workspace_id", "w1"),)),
        layer("workspace", allow={"read"}, scopes=(("workspace_id", "w2"),)),
    )
    decision = evaluate_policy(policy, "read", scope={"workspace_id": "w1"})
    assert not decision.allowed
    assert decision.reason == "scope_conflict"


def test_numeric_limits_take_the_most_restrictive_value():
    policy = (
        layer("platform", allow={"execute"}, limits=(("budget_microusd", 1000), ("steps", 8))),
        layer("workspace", allow={"execute"}, limits=(("budget_microusd", 400), ("steps", 5))),
        layer("project", allow={"execute"}, limits=(("budget_microusd", 700),)),
    )
    effective = intersect_policy_layers(policy)
    assert dict(effective.limits) == {"budget_microusd": 400, "steps": 5}


def test_mandatory_approvals_are_unioned_and_cannot_be_removed():
    policy = (
        layer("platform", allow={"release", "external_write"}, approvals={"external_write"}),
        layer("workspace", allow={"release", "external_write"}, approvals={"release"}),
        layer("project", allow={"release", "external_write"}),
    )
    missing = evaluate_policy(policy, "release")
    assert not missing.allowed and missing.reason == "approval_required"
    assert evaluate_policy(policy, "release", approvals={"release"}).allowed
    assert not evaluate_policy(policy, "external_write", approvals={"release"}).allowed
    assert evaluate_policy(policy, "external_write", approvals={"release", "external_write"}).allowed


def test_policy_layer_rejects_unknown_schema_and_bad_limits():
    with pytest.raises(ValueError, match="Unsupported policy schema"):
        PolicyLayer(level="platform", version=POLICY_VERSION, schema_version=POLICY_SCHEMA_VERSION + 1)
    with pytest.raises(ValueError, match="Invalid policy limit"):
        layer("workspace", limits=(("budget_microusd", -1),))


def test_layers_must_be_parent_to_child():
    with pytest.raises(ValueError, match="parent to child"):
        intersect_policy_layers((layer("project"), layer("platform")))


def test_policy_requires_one_platform_root_and_unique_hierarchy_levels():
    with pytest.raises(ValueError, match="platform policy layer must be first"):
        intersect_policy_layers((layer("workspace", allow={"read"}),))
    with pytest.raises(ValueError, match="Policy levels must not repeat"):
        intersect_policy_layers((
            layer("platform", allow={"read"}),
            layer("workspace", allow={"read"}),
            layer("workspace", allow={"read"}),
        ))


def test_policy_without_explicit_parent_allow_set_fails_closed():
    with pytest.raises(ValueError, match="explicit parent allow-set"):
        intersect_policy_layers((layer("platform"),))


def test_workspace_route_authorization_uses_platform_and_live_role_intersection():
    route = "/api/workspaces/{workspace_id}/manual-tasks"
    assert ("POST", "/api/workspaces/{}/manual-tasks") in WORKSPACE_ROUTE_POLICY
    assert allowed("editor", "POST", route)
    assert not allowed("viewer", "POST", route)
    assert allowed("viewer", "GET", "/api/workspaces/{workspace_id}/work-inbox")
    assert not allowed("editor", "POST", "/api/workspaces/{workspace_id}/missions/{mission_id}/approve")
    assert not allowed("admin", "POST", "/api/workspaces/{workspace_id}/unknown")
    assert not allowed(None, "GET", "/api/workspaces/{workspace_id}/work-inbox")


def test_changed_plan_and_revoked_reviewer_cannot_reuse_old_scope(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    reviewer_id = grant(client, token, wid, "policy-reviewer", "reviewer")
    owner_headers = {"Authorization": "Bearer " + token()}
    old_bearer = {"Authorization": "Bearer " + token("policy-reviewer")}
    missions = f"/api/workspaces/{wid}/missions"
    created = client.post(missions, headers=owner_headers, json={
        "objective": "Review the proposed scope for testing a research deliverable",
    })
    assert created.status_code == 201, created.text
    mid = created.json()["id"]
    source = PlanDraft(summary="Prepare an independently reviewable result.", steps=["Inspect evidence"],
                       acceptance_criteria=["Link the reviewed evidence"]).model_dump_json()
    changed = PlanDraft(summary="Prepare an independently reviewable result.", steps=["Change the scope"],
                        acceptance_criteria=["Link the reviewed evidence"]).model_dump_json()
    with app.state.security.factory.begin() as session:
        mission = session.get(MissionRow, mid)
        mission.state = "proposed"
        mission.proposal_json = changed
    route = f"{missions}/{mid}/approve"
    body = {"expected_plan_sha256": sha256(source.encode()).hexdigest()}
    stale = client.post(route, json=body, headers=old_bearer)
    assert stale.status_code == 409, stale.text
    assert client.delete(f"/api/workspaces/{wid}/members/{reviewer_id}", headers=owner_headers).status_code == 204
    with app.state.security.factory.begin() as session:
        session.get(MissionRow, mid).proposal_json = source
    denied = client.post(route, json=body, headers=old_bearer)
    assert denied.status_code == 403, denied.text
    with app.state.security.factory() as session:
        assert session.get(MissionApprovalRow, mid) is None
