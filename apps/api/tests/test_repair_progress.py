"""A disposable Assistant conversation with two separate repair receipts."""
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import func, select

from agentic_company.assistant_intake import prepare_repair_plan, repair_objective
from agentic_company.db import (
    AssistantActionReceiptRow, ConversationTurnRow, MissionRow, MissionTaskRow, ModelRunRow, ProjectMissionLinkRow,
)
from agentic_company.mission_coordination import coordinate_repair
from agentic_company.mission_delivery import digest
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def seed_repairs(client, *, workspace_name="UX2 demo", project_name="Alder Shop",
                 prompt="مشکل نمایش سفارش در موبایل", title="اصلاح نمایش سفارش"):
    workspace = client.post("/api/workspaces", json={"name": workspace_name, "blueprint_id": "blank"}).json()
    wid = workspace["id"]
    base = f"/api/workspaces/{wid}"
    coordinator = client.post(base + "/organization/agents", json={"name": "Store coordinator", "role": "Coordinator"}).json()
    client.post(base + "/organization/agents", json={
        "name": "Independent reviewer", "role": "Quality reviewer", "capabilities": ["quality_assurance"],
    }).raise_for_status()
    client.put(base + "/assistant/settings", json={"agent_id": coordinator["id"], "expected_version": 0}).raise_for_status()
    project = client.post(base + "/projects", json={"name": project_name, "request_id": str(uuid4())}).json()
    first = client.post(base + "/assistant/requests", json={
        "content": prompt, "request_id": str(uuid4()),
    }).json()
    cid = first["conversation"]["id"]
    second = client.post(base + "/assistant/requests", json={
        "content": "در فروشگاه آلدر" if project_name == "Alder Shop" else f"در {project_name}",
        "conversation_id": cid, "request_id": str(uuid4()),
    }).json()
    factory = client.app.state.security.factory
    with factory.begin() as session:
        repairs = []
        for response, mission_title in [(first, "Earlier order layout repair"), (second, title)]:
            turn = session.get(ConversationTurnRow, response["turn"]["id"])
            turn.state = "completed"
            turn.response_text = "A repair plan was saved."
            action = SimpleNamespace(title=mission_title, expected_result="The order details remain legible on mobile.")
            mission = MissionRow(workspace_id=wid, objective=repair_objective(action), state="draft")
            session.add(mission)
            session.flush()
            prepare_repair_plan(session, mission, action)
            session.add(AssistantActionReceiptRow(workspace_id=wid, turn_id=turn.id, index=0,
                proposal_hash="0" * 64, target_id=mission.id))
            repairs.append(mission)
        earlier, scoped = repairs
        session.add(ProjectMissionLinkRow(workspace_id=wid, project_id=project["id"], mission_id=scoped.id))
        session.flush()
        coordinate_repair(session, wid, scoped.id, digest(scoped.proposal_json), actor="local-operator", may_approve=True, expected_project_id=project["id"])
        return wid, cid, earlier.id, scoped.id


def counts(factory):
    with factory() as session:
        return tuple(session.scalar(select(func.count()).select_from(row))
                     for row in (MissionRow, MissionTaskRow, ModelRunRow))


def test_saved_repairs_share_progress_without_running_work(tmp_path):
    from fastapi.testclient import TestClient
    from agentic_company.main import create_app

    with TestClient(create_app(f"sqlite:///{tmp_path / 'ux2.sqlite'}")) as client:
        wid, cid, earlier, scoped = seed_repairs(client)
        base = f"/api/workspaces/{wid}"
        activity_url = base + f"/assistant/conversations/{cid}/activity"
        factory = client.app.state.security.factory
        assert counts(factory) == (2, 3, 0)

        body = client.get(activity_url).json()
        assert body["latest_request"]["response_available"]
        repairs = {repair["id"]: repair for repair in body["repairs"]}
        assert set(repairs) == {earlier, scoped}
        assert repairs[earlier]["progress"]["next_step"]["code"] == "choose_project"
        assert not repairs[earlier]["progress"]["can_prepare"]
        progress = repairs[scoped]["progress"]
        assert progress["project"]["name"] == "Alder Shop"
        assert progress["execution_state"] is None and progress["qa"] is None
        assert progress["next_step"]["code"] == "missing_capability"
        assert progress["next_step"]["required_capabilities"] == ["coding"]
        assert [task["readiness"] for task in progress["tasks"]] == [
            "ready", "missing_capability", "waiting_for_prerequisites",
        ]
        mission_progress = client.get(base + f"/missions/{scoped}/coordinate").json()["progress"]
        assert mission_progress["can_prepare"] and not progress["can_prepare"]
        for key in ("project", "plan_sha256", "next_step", "tasks", "execution_state", "qa"):
            assert mission_progress[key] == progress[key]

        # A new receipt pointing at the same Mission does not crowd out another saved Mission.
        tid = repairs[scoped]["turn_id"]
        with factory.begin() as session:
            session.add(AssistantActionReceiptRow(workspace_id=wid, turn_id=tid, index=1,
                proposal_hash="1" * 64, target_id=scoped))
        assert len(client.get(activity_url).json()["repairs"]) == 2

        # Work can change under the same turn while the conversation is open.
        with factory.begin() as session:
            task = session.get(MissionTaskRow, progress["tasks"][0]["id"])
            task.state = "active"
        refreshed = client.get(activity_url).json()
        assert refreshed["latest_request"] == body["latest_request"]
        assert next(repair for repair in refreshed["repairs"] if repair["id"] == scoped)["progress"]["tasks"][0]["state"] == "active"
        assert counts(factory) == (2, 3, 0)

        # Old task assignments cannot make a changed plan executable.
        with factory.begin() as session:
            mission = session.get(MissionRow, scoped)
            mission.proposal_json += " "
        latest = client.get(base + f"/missions/{scoped}/coordinate").json()
        assert not latest["tasks"]
        assert all("coding" not in blocker for blocker in latest["blockers"])
        stale = latest["progress"]
        assert stale["next_step"]["code"] == "plan_review"
        assert not stale["can_prepare"]
        assert {task["readiness"] for task in stale["tasks"]} == {"earlier_plan"}


def test_repair_progress_respects_workspace_role_and_conversation_scope(secured):
    client, app, token, _ = secured
    client.headers["Authorization"] = "Bearer " + token()
    wid, cid, _, scoped = seed_repairs(client)
    foreign = workspace(client, token, "Other workspace")
    endpoint = f"/api/workspaces/{wid}/missions/{scoped}/coordinate"
    private = f"/api/workspaces/{wid}/assistant/conversations/{cid}/activity"
    assert client.get(endpoint).json()["progress"]["can_prepare"]
    for role in ("viewer", "reviewer"):
        grant(client, token, wid, role, role)
        headers = {"Authorization": "Bearer " + token(role)}
        response = client.get(endpoint, headers=headers)
        assert response.status_code == 200
        progress = response.json()["progress"]
        assert progress["next_step"]["code"] == "missing_capability"
        assert not progress["can_prepare"]
        assert client.post(endpoint, headers=headers, json={"expected_plan_sha256": progress["plan_sha256"]}).status_code == 403
        assert client.get(private, headers=headers).status_code == 404
    assert client.get(endpoint.replace(wid, foreign)).status_code == 404
    assert counts(app.state.security.factory) == (2, 3, 0)

def test_followup_uses_selected_saved_mission_and_stays_read_only(tmp_path):
    from fastapi.testclient import TestClient
    from agentic_company.main import create_app

    with TestClient(create_app(f"sqlite:///{tmp_path / 'followup.sqlite'}")) as client:
        wid, cid, earlier, scoped = seed_repairs(client)
        endpoint = f"/api/workspaces/{wid}/assistant/requests"
        payload = {"request_id": str(uuid4()), "conversation_id": cid, "content": "وضعیت؟"}
        reply = client.post(endpoint, json=payload).json()["turn"]
        assert "Which mission" in reply["response_text"] and reply["run_id"] is None
        named = client.post(endpoint, json={**payload, "request_id": str(uuid4()), "content": "Alder Shop"}).json()
        assert named["repair_reference"]["id"] == scoped and named["repair_reference"]["project_id"]
        assert named["turn"]["run_id"] is None and "Alder Shop" in named["turn"]["response_text"]
        natural = client.post(endpoint, json={**payload, "request_id": str(uuid4()), "repair_mission_id": scoped,
            "content": "دیروز اینو دادم؛ الان کی باید کاری کنه؟"}).json()["turn"]
        assert natural["run_id"] is None and "Alder Shop" in natural["response_text"]
        status_for_project = client.post(endpoint, json={**payload, "request_id": str(uuid4()),
            "content": "وضعیت پروژه Alder Shop چیه؟"}).json()
        assert status_for_project["repair_reference"]["id"] == scoped and status_for_project["turn"]["run_id"] is None
        scoped_status = {**payload, "request_id": str(uuid4()), "repair_mission_id": scoped}
        reply = client.post(endpoint, json=scoped_status).json()["turn"]
        assert "Prepare a focused repair" in reply["response_text"] and reply["run_id"] is None
        assert "Project: Alder Shop." in reply["response_text"]
        assert "No execution recorded." in reply["response_text"]
        assert "Functional QA has not been requested for the current revision." in reply["response_text"]
        assert client.post(endpoint, json=scoped_status).json()["turn"]["id"] == reply["id"]
        assert client.post(endpoint, json={**scoped_status, "repair_mission_id": earlier}).status_code == 409
        assert client.post(endpoint, json={**scoped_status, "repair_mission_id": str(uuid4()),
                                           "request_id": str(uuid4())}).status_code == 404

        clarification = client.post(endpoint, json={**payload, "request_id": str(uuid4()), "content": "منظورم فروشگاه آلدر بود"})
        assert clarification.status_code == 201
        assert counts(client.app.state.security.factory) == (2, 3, 0)


def test_project_changes_require_a_new_confirmation(tmp_path):
    from fastapi.testclient import TestClient
    from agentic_company.main import create_app

    with TestClient(create_app(f"sqlite:///{tmp_path / 'scope.sqlite'}")) as client:
        wid, cid, mid, _ = seed_repairs(client)
        base = f"/api/workspaces/{wid}"
        first = client.get(base + "/projects").json()["items"][0]["id"]
        second = client.post(base + "/projects", json={"name": "Other store", "request_id": str(uuid4())}).json()["id"]
        link = lambda pid: base + f"/projects/{pid}/missions/{mid}"
        endpoint = base + f"/missions/{mid}/coordinate"
        client.put(link(first)).raise_for_status()
        plan = client.get(endpoint).json()["progress"]["plan_sha256"]
        client.delete(link(first)).raise_for_status()
        client.put(link(second)).raise_for_status()
        stale = {"expected_plan_sha256": plan, "expected_project_id": first}
        assert client.post(endpoint, json=stale).status_code == 409
        approval = base + f"/missions/{mid}/approve"
        assert client.post(approval, json=stale).status_code == 409
        assert client.post(approval, json={"expected_plan_sha256": plan}).status_code == 409
        request = {"request_id": str(uuid4()), "conversation_id": cid, "content": "approve",
                   "repair_mission_id": mid, "expected_repair_plan_sha256": plan, "expected_repair_project_id": first}
        declined = client.post(base + "/assistant/requests", json=request).json()["turn"]
        assert "Project changed" in declined["response_text"]
        assert client.get(endpoint).json()["state"] == "proposed"
        assert not client.get(base + f"/missions/{mid}/tasks").json()
        current = {**stale, "expected_project_id": second}
        approved = client.post(approval, json=current)
        assert approved.status_code == 200 and approved.json()["plan_sha256"] == plan
        assert client.post(approval, json=current).json() == approved.json()
        assert not client.get(base + f"/missions/{mid}/tasks").json()
        client.post(endpoint, json=current).raise_for_status()
        tasks = client.get(base + f"/missions/{mid}/tasks").json()
        assert len(tasks) == 3
        client.post(endpoint, json=current).raise_for_status()
        assert client.get(base + f"/missions/{mid}/tasks").json() == tasks
        assert client.delete(link(second)).status_code == 409
        assert client.put(link(first)).status_code == 409
        client.put(link(second)).raise_for_status()
