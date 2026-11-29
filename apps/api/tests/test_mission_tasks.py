"""Task graph acceptance: scoped owners, dependencies, real advisory and evidence."""
import json
from datetime import datetime, timedelta, timezone
from hashlib import sha256

from agentic_company.collaboration_worker import process_one as run_adviser
from agentic_company.db import (
    AgentProfileRow, CollaborationRequestRow, MissionApprovalRow, MissionRow, MissionTaskConsultationRow,
    MissionTaskEventRow, MissionTaskRow,
)
from agentic_company.mission_graph import PlanDraft
from agentic_company.mission_task_worker import process_one as reconcile_task
from sqlalchemy import select
from test_delivery import setup_execution


def setup(tmp_path, *, steps=None, database_url=None):
    client, engine, factory, root, base, mid, tid, location = setup_execution(tmp_path, database_url=database_url)
    if steps is not None:
        with factory.begin() as session:
            session.get(MissionRow, mid).proposal_json = PlanDraft(
                summary="Perform a bounded research and implementation project with review.",
                steps=steps, acceptance_criteria=[
                    "Show concrete evidence for each reviewed advisory result",
                ]
            ).model_dump_json()
    wid = client.get(f"{base}/{mid}").json()["workspace_id"]
    task_url = f"{base}/{mid}/tasks"
    org = f"/api/workspaces/{wid}/organization"
    return client, engine, factory, wid, mid, task_url, org


def close(client, engine):
    client.__exit__(None, None, None)
    engine.dispose()


def approve(client, task_url):
    prefix = task_url.rsplit("/tasks", 1)[0]
    r = client.post(prefix + "/approve")
    assert r.status_code == 200, r.text


def agent(client, org, name):
    r = client.post(org + "/agents", json={"name": name, "role": name})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def new(client, task_url, key, owner=None, deps=None):
    r = client.post(task_url, json={
        "task_key": key,
        "title": "Investigate " + key + " with real evidence",
        "expected_result": "Provide grounded specialist recommendations with an audit trail",
        "owner_agent_id": owner, "prerequisite_ids": deps or [],
    })
    assert r.status_code == 201, r.text
    return r.json()


def start(client, task_url, task):
    r = client.post(task_url + "/" + task["id"] + "/start", json={
        "expected_version": task["version"]})
    return r


def test_plan_materialization_is_confirmed_and_idempotent(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path, steps=[
        "Investigate the integration API error",
        "Propose a minimal fix",
        "Verify the change with independent evidence",
    ])
    try:
        assert client.post(url + "/from-plan", json={"confirm": True}).status_code == 409
        approve(client, url)
        assert client.post(url + "/from-plan", json={"confirm": False}).status_code == 422
        result = client.post(url + "/from-plan", json={"confirm": True})
        assert result.status_code == 201, result.text
        rows = result.json()
        assert len(rows) == 3
        assert [x["task_key"] for x in rows] == ["step-01", "step-02", "step-03"]
        assert rows[1]["prerequisite_ids"] == [rows[0]["id"]]
        assert rows[2]["prerequisite_ids"] == [rows[1]["id"]]
        assert rows[1]["readiness"] == "waiting_for_dependencies"
        replay = client.post(url + "/from-plan", json={"confirm": True})
        assert replay.status_code == 201, replay.text
        assert [x["id"] for x in replay.json()] == [x["id"] for x in rows]
        assert len(client.get(url).json()) == 3
        assert all(x["state"] == "pending" for x in rows)
    finally:
        close(client, engine)


def test_materialization_preserves_full_approved_unicode_steps_and_replays(tmp_path):
    steps = ["A" * 53 + "B", "\uff3a" * 160, " Z" + "\uff2b" * 159, "Y" * 400]
    client, engine, factory, wid, mid, url, org = setup(tmp_path, steps=steps)
    try:
        approve(client, url)
        with factory() as session:
            before = session.get(MissionRow, mid).proposal_json
        plan_hash = sha256(before.encode("utf-8")).hexdigest()
        result = client.post(url + "/from-plan", json={"confirm": True})
        assert result.status_code == 201, result.text
        assert [row["title"] for row in result.json()] == steps
        again = client.post(url + "/from-plan", json={"confirm": True})
        assert again.status_code == 201
        assert [row["id"] for row in again.json()] == [row["id"] for row in result.json()]
        with factory() as session:
            assert session.get(MissionRow, mid).proposal_json == before
            assert session.get(MissionApprovalRow, mid).plan_sha256 == plan_hash
            tasks = session.scalars(select(MissionTaskRow).where(MissionTaskRow.mission_id == mid)).all()
            assert len(tasks) == len(steps)
            assert all(task.plan_sha256 == plan_hash for task in tasks)
    finally:
        close(client, engine)


def test_materialization_replays_previous_trimmed_task_without_duplication(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path, steps=["  Review the draft carefully  "])
    try:
        approve(client, url)
        result = client.post(url + "/from-plan", json={"confirm": True})
        assert result.status_code == 201
        task_id = result.json()[0]["id"]
        with factory.begin() as session:
            session.get(MissionTaskRow, task_id).title = "Review the draft carefully"
        repeated = client.post(url + "/from-plan", json={"confirm": True})
        assert repeated.status_code == 201
        assert [row["id"] for row in repeated.json()] == [task_id]
        assert repeated.json()[0]["title"] == "Review the draft carefully"
    finally:
        close(client, engine)


def test_manual_task_requires_exact_plan_and_is_key_idempotent(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        body = {
            "task_key": "api-research", "title": "Check API request contract",
            "expected_result": "Write a grounded response about the failing API",
            "owner_agent_id": None, "prerequisite_ids": [],
        }
        assert client.post(url, json=body).status_code == 409
        approve(client, url)
        r = client.post(url, json=body)
        assert r.status_code == 201
        assert r.json()["readiness"] == "owner_required"
        assert client.post(url, json=body).json()["id"] == r.json()["id"]
        assert client.post(url, json={**body, "title": "Different work"}).status_code == 409
        assert start(client, url, r.json()).status_code == 409
        assert client.get(url + "/" + r.json()["id"]).status_code == 200
        assert client.get(url + "/not-a-valid-id").status_code == 404
    finally:
        close(client, engine)


def test_task_scoping_owner_cas_and_dependency_cycle(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        a = new(client, url, "task-one")
        b = new(client, url, "task-two")
        dev = agent(client, org, "Developer")
        bad = client.post("/api/workspaces", json={
            "name": "External Team", "blueprint_id": "blank",
        }).json()["id"]
        outsider = agent(client, f"/api/workspaces/{bad}/organization", "Foreign Agent")
        assign = url + "/" + a["id"] + "/assign"
        assert client.post(assign, json={"expected_version": 1, "agent_id": outsider}).status_code == 409
        adopted = client.post(assign, json={"expected_version": 1, "agent_id": dev})
        assert adopted.status_code == 200
        assert adopted.json()["version"] == 2
        assert client.post(assign, json={"expected_version": 1, "agent_id": dev}).status_code == 200
        other = agent(client, org, "Manager")
        assert client.post(assign, json={"expected_version": 2, "agent_id": other}).status_code == 409
        link = url + "/" + a["id"] + "/dependencies"
        assert client.post(link, json={
            "expected_version": 2, "prerequisite_id": b["id"],
        }).status_code == 200
        assert client.post(url + "/" + b["id"] + "/dependencies", json={
            "expected_version": 1, "prerequisite_id": a["id"],
        }).status_code == 409  # Cycle
        assert client.post(url + "/" + b["id"] + "/dependencies", json={
            "expected_version": 1, "prerequisite_id": b["id"],
        }).status_code == 409
        assert client.post(url + "/" + b["id"] + "/dependencies", json={
            "expected_version": 1, "prerequisite_id": "other-workspace-id",
        }).status_code == 404
        current = client.get(url + "/" + a["id"]).json()
        assert current["readiness"] == "waiting_for_dependencies"
        assert start(client, url, current).status_code == 409
        assert client.get(f"/api/workspaces/{bad}/missions/{mid}/tasks").status_code == 404
    finally:
        close(client, engine)


def test_real_specialist_advice_becomes_review_ready_then_unblocks_next_task(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev = agent(client, org, "Developer")
        specialist = agent(client, org, "Researcher")
        first = new(client, url, "investigate-error", owner=dev)
        second = new(client, url, "followup-review", owner=dev, deps=[first["id"]])
        assert second["readiness"] == "waiting_for_dependencies"
        inbox = f"/api/workspaces/{wid}/work-inbox"
        query = {"kind": "mission", "q": second["title"], "limit": 1}
        assert client.get(inbox, params=query).json()["items"][0]["unfinished_prerequisites"] == 1
        attention = {"attention": "true", "kind": "mission", "limit": 1}
        assert client.get(inbox, params=attention).json()["items"][0]["id"] == second["id"]
        running = start(client, url, first)
        assert running.status_code == 200
        active = running.json()
        assert active["state"] == "active" and active["attempts"] == 1
        consult = client.post(url + "/" + first["id"] + "/consult", json={
            "expected_version": active["version"], "request_key": "task-investigate-001",
            "to_agent_id": specialist,
            "purpose": "Investigate this failing backend API integration",
            "expected_result": "Report the probable root cause and a safe verification",
        })
        assert consult.status_code == 202, consult.text
        assert client.post(url + "/" + first["id"] + "/consult", json={
            "expected_version": active["version"], "request_key": "task-investigate-001",
            "to_agent_id": specialist,
            "purpose": "Investigate this failing backend API integration",
            "expected_result": "Report the probable root cause and a safe verification",
        }).json()["collaboration_id"] == consult.json()["collaboration_id"]
        assert not reconcile_task(factory)
        assert run_adviser(factory, "sqlite:///unused", adviser=lambda _rid, state: {
            "answer": "Compare the actual HTTP status and the declared schema.",
            "uncertainty": "No network tools were available to inspect the live service.",
        })
        assert reconcile_task(factory)
        assert not reconcile_task(factory)
        proposed = client.get(url + "/" + first["id"]).json()
        assert proposed["state"] == "review_ready"
        assert proposed["evidence_kind"] == "consultation"
        assert len(proposed["evidence_sha256"]) == 64
        assert proposed["owner_agent_id"] == dev
        assert proposed["review_level"] is None
        assert client.get(url + "/" + second["id"]).json()["readiness"] == "waiting_for_dependencies"
        accepted = client.post(url + "/" + first["id"] + "/review", json={
            "expected_version": proposed["version"], "decision": "accepted",
            "note": "Reviewed the specialist recommendation; no code or tests were run.",
        })
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["state"] == "reviewed"
        assert accepted.json()["review_level"] == "advisory_only"
        assert client.get(url + "/" + second["id"]).json()["readiness"] == "ready_to_start"
        assert client.get(inbox, params=query).json()["items"][0]["unfinished_prerequisites"] == 0
        assert client.get(inbox, params=attention).json() == {"items": [], "next_cursor": None}
        # Historical 'reviewed' cannot unblock future work after evidence
        # has been mutated in the database or its run trace disappears.
        with factory.begin() as session:
            row = session.get(CollaborationRequestRow, consult.json()["collaboration_id"])
            row.response = "Tampered advice that was not independently reviewed."
        assert client.get(url + "/" + second["id"]).json()["readiness"] == "waiting_for_dependencies"
        assert client.get(inbox, params=query).json()["items"][0]["unfinished_prerequisites"] == 1
        assert client.get(inbox, params=attention).json()["items"][0]["id"] == second["id"]
        assert start(client, url, second).status_code == 409
        assert len(client.get(url + "/" + first["id"] + "/events").json()) >= 4
    finally:
        close(client, engine)


def test_missing_model_blocks_consultation_but_never_fakes_task_result(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev = agent(client, org, "Developer")
        specialist = agent(client, org, "Researcher")
        t = new(client, url, "research-missing-model", owner=dev)
        active = start(client, url, t).json()
        response = client.post(url + "/" + t["id"] + "/consult", json={
            "expected_version": active["version"], "request_key": "no-key-model-001",
            "to_agent_id": specialist, "purpose": "Explain the production error safely",
            "expected_result": "A brief evidence-driven answer with uncertainty",
        })
        assert response.status_code == 202
        assert run_adviser(factory, "sqlite:///unused",
                           adviser=lambda *_: (_ for _ in ()).throw(RuntimeError("MODEL_NOT_CONFIGURED")))
        assert not reconcile_task(factory)
        state = client.get(url + "/" + t["id"]).json()
        assert state["state"] == "active"
        assert state["evidence_sha256"] is None
        assert state["review_level"] is None
        rid = response.json()["collaboration_id"]
        assert client.post(org + f"/collaborations/{rid}/retry").status_code == 202
        assert run_adviser(factory, "sqlite:///unused", adviser=lambda *_: {
            "answer": "Check exact version, logs, and trace before changing code.",
            "uncertainty": "No direct external tools were used.",
        })
        assert reconcile_task(factory)
        assert client.get(url + "/" + t["id"]).json()["state"] == "review_ready"
    finally:
        close(client, engine)


def test_review_refuses_changed_collaboration_evidence(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev = agent(client, org, "Developer")
        researcher = agent(client, org, "Researcher")
        task = new(client, url, "evidence-control", owner=dev)
        active = start(client, url, task).json()
        q = client.post(url + "/" + task["id"] + "/consult", json={
            "expected_version": active["version"], "request_key": "evidence-request-001",
            "to_agent_id": researcher,
            "purpose": "Inspect the interface assumptions in this project",
            "expected_result": "Report one reliable independent diagnostic next step",
        })
        assert q.status_code == 202
        assert run_adviser(factory, "sqlite:///unused", adviser=lambda *_: {
            "answer": "Verify the upstream response status and structured body."
        })
        assert reconcile_task(factory)
        ready = client.get(url + "/" + task["id"]).json()
        with factory.begin() as session:
            row = session.get(CollaborationRequestRow, q.json()["collaboration_id"])
            row.response = "Substituted answer not authorized by the original evidence"
        check = client.post(url + "/" + task["id"] + "/review", json={
            "expected_version": ready["version"], "decision": "accepted",
            "note": "Verified this exact evidence should not be mutable after review.",
        })
        assert check.status_code == 409
        assert client.get(url + "/" + task["id"]).json()["state"] == "review_ready"
    finally:
        close(client, engine)


def test_review_note_and_version_are_required(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        t = new(client, url, "rejected-work")
        assert client.post(url + "/" + t["id"] + "/review", json={
            "expected_version": t["version"], "decision": "accepted", "note": "fake work",
        }).status_code == 422
        assert client.post(url + "/" + t["id"] + "/review", json={
            "expected_version": t["version"], "decision": "accepted",
            "note": "There is no real consultation evidence",
        }).status_code == 409
    finally:
        close(client, engine)


def test_exhausted_consultation_requires_explicit_bounded_rework(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev = agent(client, org, "Developer")
        researcher = agent(client, org, "Researcher")
        task = new(client, url, "consultation-recovery", owner=dev)
        current = start(client, url, task).json()
        consultation = client.post(url + "/" + task["id"] + "/consult", json={
            "expected_version": current["version"], "request_key": "bounded-retry-001",
            "to_agent_id": researcher,
            "purpose": "Diagnose a failing API request from the available information",
            "expected_result": "Identify uncertainty and one safe next diagnostic",
        })
        assert consultation.status_code == 202
        rid = consultation.json()["collaboration_id"]
        missing = lambda *_: (_ for _ in ()).throw(RuntimeError("MODEL_NOT_CONFIGURED"))
        assert run_adviser(factory, "sqlite:///unused", adviser=missing)
        assert not reconcile_task(factory)
        assert client.post(org + f"/collaborations/{rid}/retry").status_code == 202
        assert run_adviser(factory, "sqlite:///unused", adviser=missing)
        assert reconcile_task(factory)  # Two attempts exhausted, never invent advice.
        invalid = client.get(url + "/" + task["id"]).json()
        assert invalid["state"] == "active"
        assert invalid["consultation_state"] == "blocked"
        assert invalid["evidence_sha256"] is None
        rework = client.post(url + "/" + task["id"] + "/request-rework", json={
            "expected_version": invalid["version"], "decision": "changes_required",
            "note": "The model endpoint was not configured; a new specialist run is needed.",
        })
        assert rework.status_code == 200, rework.text
        assert rework.json()["state"] == "needs_changes"
        resumed = start(client, url, rework.json())
        assert resumed.status_code == 200
        assert resumed.json()["attempts"] == 2
        again = client.post(url + "/" + task["id"] + "/consult", json={
            "expected_version": resumed.json()["version"], "request_key": "bounded-retry-002",
            "to_agent_id": researcher,
            "purpose": "Retry diagnosis with configured model and reviewed context",
            "expected_result": "Return grounded and traceable specialist advice",
        })
        assert again.status_code == 202
        assert run_adviser(factory, "sqlite:///unused", adviser=lambda *_: {
            "answer": "Compare the request payload and documented API contract before editing."
        })
        assert reconcile_task(factory)
        ready = client.get(url + "/" + task["id"]).json()
        assert ready["state"] == "review_ready" and ready["attempts"] == 2
        assert ready["consultation_id"] == again.json()["collaboration_id"]
    finally:
        close(client, engine)


def test_unknown_consultation_is_reconciled_into_task_without_retry(tmp_path):
    from agentic_company.db import CollaborationRunRow
    client, engine, factory, _, _, url, org = setup(tmp_path)
    try:
        approve(client, url)
        owner, specialist = agent(client, org, "Owner"), agent(client, org, "Specialist")
        task = start(client, url, new(client, url, "unknown-consultation", owner=owner)).json()
        path = url + "/" + task["id"]
        request = {"expected_version": task["version"], "request_key": "unknown-advice-001",
                   "to_agent_id": specialist, "purpose": "Investigate the outcome from available evidence",
                   "expected_result": "Return scoped advice with uncertainty"}
        queued = client.post(path + "/consult", json=request)
        assert queued.status_code == 202
        rid = queued.json()["collaboration_id"]
        with factory.begin() as session:
            session.get(CollaborationRequestRow, rid).state = "unknown"
            session.get(CollaborationRunRow, rid).state = "unknown"
        assert reconcile_task(factory) and not reconcile_task(factory)
        result = client.get(path).json()
        assert result["state"] == "active" and result["consultation_state"] == "blocked"
        assert result["consultation_error"] == "CONSULTATION_OUTCOME_UNKNOWN"
        assert result["evidence_sha256"] is None
        assert client.post(org + f"/collaborations/{rid}/retry").status_code == 409
        assert client.post(path + "/consult", json={**request, "request_key": "unknown-advice-002"}).status_code == 409
        assert client.post(path + "/request-rework", json={
            "expected_version": result["version"], "decision": "changes_required",
            "note": "Attempting rework with unreconciled provider usage."}).status_code == 409
    finally:
        close(client, engine)


def test_task_consultation_count_stops_additional_model_requests(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        owner = agent(client, org, "Owner")
        specialist = agent(client, org, "Specialist")
        task = start(client, url, new(client, url, "consult-limit", owner=owner)).json()
        with factory.begin() as session:
            base_time = datetime.now(timezone.utc)
            for index in range(6):
                request = CollaborationRequestRow(
                    workspace_id=wid, mission_id=mid, from_agent_id=owner,
                    to_agent_id=specialist, kind="consult",
                    request_key=f"bounded-consult-{index}",
                    purpose="Review one bounded result", expected_result="Return grounded advice",
                    state="answered", response="Recorded fixture advice with enough detail",
                )
                session.add(request)
                session.flush()
                session.add(MissionTaskConsultationRow(
                    task_id=task["id"], workspace_id=wid, mission_id=mid,
                    collaboration_id=request.id, state="answered",
                    created_at=base_time + timedelta(seconds=index),
                ))
            session.get(MissionTaskRow, task["id"]).attempts = 2
        current = client.get(url + "/" + task["id"]).json()
        assert (current["consultation_count"], current["consultation_limit"]) == (6, 6)
        blocked = client.post(url + "/" + task["id"] + "/consult", json={
            "expected_version": current["version"], "request_key": "bounded-consult-7",
            "to_agent_id": specialist, "purpose": "Ask another specialist question",
            "expected_result": "Return another bounded specialist answer",
        })
        assert blocked.status_code == 409
        assert blocked.json()["detail"] == "Task consultation limit reached"
        with factory.begin() as session:
            latest = session.scalar(select(MissionTaskConsultationRow).where(
                MissionTaskConsultationRow.task_id == task["id"]
            ).order_by(MissionTaskConsultationRow.created_at.desc()).limit(1))
            latest.state = "waiting"
            session.get(CollaborationRequestRow, latest.collaboration_id).state = "pending"
            replay_id = latest.collaboration_id
        replay = client.post(url + "/" + task["id"] + "/consult", json={
            "expected_version": current["version"], "request_key": "bounded-consult-5",
            "to_agent_id": specialist, "purpose": "Review one bounded result",
            "expected_result": "Return grounded advice",
        })
        assert replay.status_code == 202
        assert replay.json()["collaboration_id"] == replay_id
        assert client.get(url + "/" + task["id"]).json()["consultation_count"] == 6
        another = start(client, url, new(client, url, "other-consult", owner=owner)).json()
        assert another["consultation_count"] == 0
        permitted = client.post(url + "/" + another["id"] + "/consult", json={
            "expected_version": another["version"], "request_key": "case0003",
            "to_agent_id": specialist, "purpose": "Ask a scoped specialist question",
            "expected_result": "Return advice for only this other Task",
        })
        assert permitted.status_code == 202
        assert client.get(url + "/" + another["id"]).json()["consultation_count"] == 1
    finally:
        close(client, engine)


def test_task_handoff_adoption_requires_accepted_mission_handoff(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        sender = agent(client, org, "Developer")
        receiver = agent(client, org, "QA Reviewer")
        assert client.post(f"/api/workspaces/{wid}/missions/{mid}/owner",
                           json={"agent_id": sender}).status_code == 200
        task = new(client, url, "handoff-proof", owner=sender)
        req = client.post(org + "/collaborations", json={
            "request_key": "handoff-proof-001", "mission_id": mid,
            "from_agent_id": sender, "to_agent_id": receiver, "kind": "handoff",
            "purpose": "Transfer accountability for scoped evidence review",
            "expected_result": "Recipient explicitly confirms the ownership handoff",
        })
        assert req.status_code == 201, req.text
        tid = task["id"]
        route = url + "/" + tid + "/adopt-handoff"
        assert client.post(route, json={
            "expected_version": 1, "collaboration_id": req.json()["id"]
        }).status_code == 409
        reply = client.post(org + f"/collaborations/{req.json()['id']}/respond", json={
            "actor_agent_id": receiver, "accepted": True,
            "result": "I accept the Mission accountability for this verified handoff.",
        })
        assert reply.status_code == 200
        accepted = client.post(route, json={
            "expected_version": 1, "collaboration_id": req.json()["id"]
        })
        assert accepted.status_code == 200, accepted.text
        assert accepted.json()["owner_agent_id"] == receiver
        assert accepted.json()["version"] == 2
        assert client.post(route, json={
            "expected_version": 1, "collaboration_id": req.json()["id"]
        }).status_code == 409
    finally:
        close(client, engine)


def test_source_plan_change_blocks_task_operations(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev = agent(client, org, "Developer")
        task = new(client, url, "approved-plan-check", owner=dev)
        with factory.begin() as session:
            mission = session.get(MissionRow, mid)
            mission.proposal_json = "{}"
        assert start(client, url, task).status_code == 409
        assert client.post(url + "/" + task["id"] + "/assign", json={
            "agent_id": dev, "expected_version": task["version"]
        }).status_code == 409
        assert client.get(url + "/" + task["id"]).json()["state"] == "pending"
    finally:
        close(client, engine)


def test_dynamic_capability_routing_prefers_less_busy_agent(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        r1 = client.post(org + "/agents", json={
            "name": "Researcher Alpha", "role": "Investigator",
            "capabilities": ["research", "debugging"],
        }).json()["id"]
        r2 = client.post(org + "/agents", json={
            "name": "Researcher Beta", "role": "Investigator",
            "capabilities": ["research", "debugging"],
        }).json()["id"]
        busy = new(client, url, "busy-investigation", owner=r1)
        assert start(client, url, busy).status_code == 200
        task = new(client, url, "dynamic-assignment")
        endpoint = url + "/" + task["id"] + "/auto-assign"
        assert client.post(endpoint, json={
            "expected_version": task["version"],
            "required_capabilities": ["python"],  # no false fallback
        }).status_code == 409
        assert client.get(url + "/" + task["id"]).json()["owner_agent_id"] is None
        assert client.post(endpoint, json={
            "expected_version": task["version"],
            "required_capabilities": ["research", "RESEARCH"],
        }).status_code == 422
        routed = client.post(endpoint, json={
            "expected_version": task["version"],
            "required_capabilities": ["Research", "debugging"],
        })
        assert routed.status_code == 200, routed.text
        assert routed.json()["owner_agent_id"] == r2
        assert routed.json()["version"] == task["version"] + 1
        assert client.post(endpoint, json={
            "expected_version": task["version"],
            "required_capabilities": ["research"],
        }).status_code == 409
        assert client.get(url + "/" + task["id"] + "/events").json()[-1]["event_kind"] == "capability_assigned"
    finally:
        close(client, engine)

def test_postgres_graph_lock_is_stable_and_scoped_to_one_mission():
    from unittest.mock import Mock

    from agentic_company.mission_tasks import lock_task_graph, task_graph_lock_key

    first = task_graph_lock_key("mission-alpha")
    assert first == task_graph_lock_key("mission-alpha")
    assert first != task_graph_lock_key("mission-beta")
    assert -(2 ** 63) <= first < (2 ** 63)

    postgres = Mock()
    postgres.connection.return_value.dialect.name = "postgresql"
    lock_task_graph(postgres, "mission-alpha")
    postgres.execute.assert_called_once()
    sql, params = postgres.execute.call_args.args
    assert str(sql) == "SELECT pg_advisory_xact_lock(:lock_key)"
    assert params == {"lock_key": first}

    sqlite = Mock()
    sqlite.connection.return_value.dialect.name = "sqlite"
    lock_task_graph(sqlite, "mission-alpha")
    sqlite.execute.assert_not_called()
