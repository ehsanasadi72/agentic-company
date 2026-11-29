"""Phase 3 E2E: unrelated workspaces cannot exchange Teams, Skills or Agent consultations."""
import json

from fastapi.testclient import TestClient
from agentic_company.collaboration_worker import process_one
from agentic_company.db import CollaborationRequestRow, CollaborationRunRow, make_session_factory
from agentic_company.main import create_app

WORKLOADS = [
    ("Incident Operations", "autonomous-company", "company", "incident-triage",
     "Triage API incidents", "Analyze supplied incident symptoms without executing any commands.",
     "Diagnose an API regression from supplied response codes and traces."),
    ("Editorial Review", "collaborative-team", "team", "editorial-review",
     "Review editorial copy", "Review supplied content for clarity and consistency without using tools.",
     "Review article wording and identify ambiguous claims in the excerpt."),
]


def test_two_independent_workloads_keep_agent_skill_and_consult_scopes(tmp_path):
    url = "sqlite:///" + str(tmp_path / "two_workloads.db")
    with TestClient(create_app(url)) as client:
        contexts = {}
        workloads = []
        for title, blueprint, template, slug, skill_title, instruction, purpose in WORKLOADS:
            created = client.post("/api/workspaces", json={"name": title, "blueprint_id": blueprint})
            assert created.status_code == 201, created.text
            wid = created.json()["id"]
            org = f"/api/workspaces/{wid}/organization"
            skills = f"/api/workspaces/{wid}/skills"
            team = client.post(org + f"/templates/{template}/apply", json={})
            assert team.status_code == 201, team.text
            manifest = {"slug": slug, "title": skill_title,
                        "description": "Bounded advisory guidance for this workspace only.",
                        "instructions": instruction, "mode": "advisory_prompt",
                        "scope": "consultation"}
            created_rev = client.post(skills + "/revisions", json={
                "expected_latest_version": 0, "manifest": manifest})
            assert created_rev.status_code == 201, created_rev.text
            rev = created_rev.json()
            assert client.post(skills + f"/{slug}/revisions/{rev['id']}/evaluate").status_code == 200
            activated = client.post(skills + f"/{slug}/activate", json={
                "revision_id": rev["id"], "content_sha256": rev["content_sha256"],
                "expected_generation": 0, "confirm": True})
            assert activated.status_code == 200, activated.text
            agents = []
            for name, skill_slugs in [("Accountable Owner", []), ("Specialist Advisor", [slug])]:
                agent = client.post(org + "/agents", json={
                    "name": name, "role": name, "skills": skill_slugs})
                assert agent.status_code == 201, agent.text
                agents.append(agent.json()["id"])
            request = client.post(org + "/collaborations", json={
                "request_key": "consult-" + slug + "-001",
                "from_agent_id": agents[0], "to_agent_id": agents[1],
                "kind": "consult", "purpose": purpose,
                "expected_result": "Provide practical, uncertainty-aware guidance for this request.",
            })
            assert request.status_code == 201, request.text
            workloads.append((wid, slug, rev, request.json()["id"], org, skills))

        first, second = workloads
        assert client.get(second[5] + f"/{first[1]}/revisions").json() == []
        assert client.get(first[5] + f"/{second[1]}/revisions").json() == []
        assert client.post(second[5] + f"/{first[1]}/activate", json={
            "revision_id": first[2]["id"], "content_sha256": first[2]["content_sha256"],
            "expected_generation": 0, "confirm": True,
        }).status_code == 404

        engine, factory = make_session_factory(url)
        try:
            def adviser(rid, ctx):
                contexts[rid] = ctx
                return {
                    "answer": "The supplied evidence suggests checking the acceptance conditions first.",
                    "uncertainty": "No actual repository tools or external data were inspected.",
                }
            assert process_one(factory, url, adviser=adviser)
            assert process_one(factory, url, adviser=adviser)
            assert not process_one(factory, url, adviser=adviser)
            assert set(contexts) == {first[3], second[3]}
            for wid, slug, rev, rid, org, skills in workloads:
                assert len(contexts[rid]["active_skills"]) == 1
                assert contexts[rid]["active_skills"][0]["slug"] == slug
                assert contexts[rid]["active_skills"][0]["content_sha256"] == rev["content_sha256"]
                with factory() as session:
                    trace = json.loads(session.get(CollaborationRunRow, rid).trace_json)
                    request = session.get(CollaborationRequestRow, rid)
                    assert request.workspace_id == wid and request.state == "answered"
                    assert trace["skill_revisions"] == [{
                        "slug": slug, "version": 1,
                        "content_sha256": rev["content_sha256"],
                    }]
                assert client.get(skills).json()[0]["slug"] == slug
        finally:
            engine.dispose()
