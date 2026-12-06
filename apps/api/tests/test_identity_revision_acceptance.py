"""Verify signed identity mapping and typed Agent/Skill revision access."""
# Baseline scenarios adapted from reviewed fixtures in draft PR #117.
from uuid import uuid4

from test_model_connections import master_key  # noqa: F401
from test_run_capabilities import bundle  # noqa: F401
from test_security import grant, signing_key, workspace  # noqa: F401
from test_workspace_invitations import browser_member, oidc_workspace  # noqa: F401


def test_preview_is_exact_and_conflicts_cannot_grant(oidc_workspace):
    c = oidc_workspace
    issuer = c.app.state.security.settings.issuer
    group = {"kind": "group", "value": "/Review", "role": "viewer"}
    client_role = {"kind": "client_role", "value": "review", "client_id": "workspace", "role": "editor"}
    with browser_member(c, "admin") as admin:
        path = c.url + "/identity/mapping-preview"
        base = {"issuer": issuer, "version": 1, "rules": [group, client_role]}
        assert admin.post(path, json={**base, "issuer": issuer + "/different"}).status_code == 422
        for groups, roles, outcome in [(["/review"], {"wrong": ["review"]}, "unmapped"),
                                       (["/Review"], {}, "matched"),
                                       (["/Review"], {"workspace": ["review"]}, "conflict")]:
            result = admin.post(path, json={**base, "groups": groups, "client_roles": roles})
            assert result.status_code == 200 and result.json()["outcome"] == outcome
            assert not result.json()["applied"]


def test_signed_membership_reconciliation_requires_review_and_preserves_manual_role(oidc_workspace):
    c = oidc_workspace
    manual = "manual-" + uuid4().hex
    grant(c.admin, c.token, c.wid, manual, "editor")
    rules = [{"kind": "group", "value": "/Analysts", "role": "viewer"},
             {"kind": "client_role", "client_id": "workspace", "value": "browse", "role": "viewer"},
             {"kind": "client_role", "client_id": "workspace", "value": "suspended", "effect": "deny"}]
    proposal = {"issuer": c.app.state.security.settings.issuer, "version": 1, "rules": rules}
    route = c.url + "/identity/managed-mapping"
    with browser_member(c, "admin") as admin:
        preview = admin.post(c.url + "/identity/mapping-preview", json=proposal).json()
        reviewed = {**proposal, "expected_proposal_sha256": preview["proposal_sha256"], "enabled": True}
        assert admin.put(route, json={**reviewed, "expected_proposal_sha256": "0"*64}).status_code == 409
        assert admin.put(route, json=reviewed).status_code == 200
        assert admin.put(route, json=reviewed).status_code == 409
        for groups, roles, allowed in [(["/Analysts"], {}, True), (["/analysts"], {}, False),
                                       ([], {"workspace": {"roles": ["browse"]}}, True),
                                       ([], {"another-client": {"roles": ["browse"]}}, False),
                                       (["/Analysts"], {"workspace": {"roles": ["suspended"]}}, False)]:
            c.identity["override"] = {"groups": groups, "resource_access": roles}
            before = admin.get(route + "/members").json()["items"]
            with browser_member(c, "managed-" + uuid4().hex) as member:
                response = member.get(c.url)
                assert (response.status_code == 200) is allowed
                after = admin.get(route + "/members").json()["items"]
                if allowed:
                    added = [member for member in after if member not in before]
                    assert len(added) == 1 and added[0]["source"] == "managed"
                    assert added[0]["policy_version"] == 1 and added[0]["eligible_lease"]
                else:
                    assert after == before
        with browser_member(c, manual) as member:
            assert member.get(c.url).status_code == 200
        with c.factory() as session:
            from agentic_company.security_models import WorkspaceMemberRow
            assert session.query(WorkspaceMemberRow).filter_by(workspace_id=c.wid, role="editor").count() == 1


def test_agent_diff_and_dependency_metadata_require_current_workspace_membership(oidc_workspace):
    c = oidc_workspace
    base = c.url + "/organization/agents"
    agent = c.admin.post(base, headers=c.bearer, json={"name":"Product editor","role":"Writer"}).json()["id"]
    path = base + "/" + agent
    assert c.admin.put(path, headers=c.bearer, json={"expected_version":1,"role":"Editor"}).status_code == 200
    diff = c.admin.get(path+"/revision-diff", headers=c.bearer, params={"from_version":1,"to_version":2})
    assert diff.status_code == 200 and diff.json()["changes"] == [{"field":"role","before":"Writer","after":"Editor"}]
    with browser_member(c,"outsider-"+uuid4().hex) as stranger:
        for route,params in [("/revisions",{}),("/revision-diff",{"from_version":1,"to_version":2}),("/revision-dependencies",{"version":1})]:
            denied = stranger.get(path+route,params=params)
            assert denied.status_code in (403,404) and "Product editor" not in denied.text


def test_two_skill_revisions_diff_and_current_dependency_resolution(bundle):
    from test_skills import MANIFEST, activate, evaluate, propose

    client = bundle["client"]
    root = "/api/workspaces/" + bundle["wid"]
    skills = root + "/skills"
    first = propose(client, skills).json()
    assert evaluate(client, skills, first).status_code == 200
    assert activate(client, skills, first).status_code == 200
    updated = {**MANIFEST, "title": "Revised incident guide"}
    second = propose(client, skills, updated, version=1).json()
    history = root + "/version-control/skills/" + first["slug"]
    params = {"from_revision":first["id"], "to_revision":second["id"]}
    view = client.get(history + "/revision-diff", params=params)
    assert view.status_code == 200
    assert view.json()["changes"] == [{"field":"title","before":MANIFEST["title"],"after":updated["title"]}]
    assert view.json()["to"]["revision_id"] == second["id"]
    page = client.get(history + "/revisions", params={"limit":1}).json()
    assert len(page["items"]) == 1 and page["next_before_version"] == 2
    assert client.get(history + "/revisions", params={"limit":51}).status_code == 422
    agent = client.post(root + "/organization/agents", json={"name":"Triage","role":"Diagnosis","skills":[first["slug"]]}).json()["id"]
    deps = root + "/organization/agents/" + agent + "/revision-dependencies"
    packet = client.get(deps,params={"version":1}).json()
    assert packet["resolution"] == "current_not_historical_lock"
    assert packet["items"][0]["revision"]["revision_id"] == first["id"]
    assert client.post(skills+"/"+first["slug"]+"/deactivate",json={"expected_generation":1,"confirm":True}).status_code == 200
    later = client.get(deps,params={"version":1}).json()
    assert later["agent_revision"] == packet["agent_revision"]
    assert later["items"] == [{"slug":first["slug"],"state":"unavailable","revision":None}]


def test_skill_diff_is_bounded_and_denies_an_unrelated_signed_member(oidc_workspace):
    from test_skills import MANIFEST, propose

    c = oidc_workspace
    other = workspace(c.admin, c.token, "Unrelated revision workspace")
    subject = "outsider-" + uuid4().hex
    grant(c.admin, c.token, other, subject, "viewer")
    before = ("Original synthetic context. " * 200)[:4000]
    after = ("Replacement synthetic context. " * 200)[:4000]
    history = f"{c.url}/version-control/skills/{MANIFEST['slug']}"
    with browser_member(c, "admin") as admin:
        first = propose(admin, c.url + "/skills", {**MANIFEST, "instructions": before})
        assert first.status_code == 201, first.text
        target = {**MANIFEST, "instructions": after}
        assert propose(admin, c.url + "/skills", {**target, "instructions": after + "x"}, version=1).status_code == 422
        second = propose(admin, c.url + "/skills", target, version=1)
        assert second.status_code == 201, second.text
        params = {"from_revision": first.json()["id"], "to_revision": second.json()["id"]}
        diff = admin.get(history + "/revision-diff", params=params)
        assert diff.status_code == 200 and diff.headers["Cache-Control"] == "no-store", diff.text
        assert diff.json()["changes"] == [{"field": "instructions", "before": before.strip(), "after": after.strip()}]
        assert len(diff.content) < 9_000

    with browser_member(c, subject) as outsider:
        for route, query in [("/revisions", {}), ("/revision-diff", params)]:
            denied = outsider.get(history + route, params=query)
            assert denied.status_code in (403, 404) and before not in denied.text
        foreign_ref = outsider.get(history.replace(c.wid, other) + "/revision-diff", params=params)
        assert foreign_ref.status_code == 404
