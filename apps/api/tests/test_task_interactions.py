"""Task-scoped collaboration contracts: no silent owner or QA transitions."""
import os
import pytest
from agentic_company.task_interaction_worker import process_one as reconcile_interaction
from test_mission_tasks import agent, approve, close, new, setup, start


def set_mission_owner(client, wid, mid, aid):
    response = client.post(f"/api/workspaces/{wid}/missions/{mid}/owner",
                           json={"agent_id": aid})
    assert response.status_code == 200, response.text


def relate(client, org, actor, target, kind):
    response = client.post(org + "/relations", json={
        "source_id": actor, "target_id": target, "kind": kind,
    })
    assert response.status_code == 201, response.text


def create_interaction(client, url, task, kind, target, key):
    return client.post(url + "/" + task["id"] + "/interactions", json={
        "expected_version": task["version"],
        "to_agent_id": target, "kind": kind, "request_key": key,
        "purpose": "Investigate and deliver a bounded specialist result",
        "expected_result": "Return the findings to the original accountable owner",
    })


def reply(client, org, collaboration_id, recipient, accepted=True):
    result = client.post(org + "/collaborations/" + collaboration_id + "/respond", json={
        "actor_agent_id": recipient, "accepted": accepted,
        "result": "Accepted the bounded request; no production actions taken",
    })
    assert result.status_code == 200, result.text
    return result.json()


def test_delegation_creates_bounded_child_without_parent_completion(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev, researcher = agent(client, org, "Developer"), agent(client, org, "Researcher")
        relate(client, org, dev, researcher, "delegates_to")
        parent = new(client, url, "parent-investigation", owner=dev)
        parent = start(client, url, parent).json()
        created = create_interaction(
            client, url, parent, "delegate", researcher, "delegate-task-001")
        assert created.status_code == 202, created.text
        link = created.json()
        assert link["state"] == "waiting" and link["child_task_id"] is None
        assert create_interaction(client, url, parent, "delegate", researcher,
                                  "delegate-task-001").json()["collaboration_id"] == link["collaboration_id"]
        assert not reconcile_interaction(factory)
        reply(client, org, link["collaboration_id"], researcher)
        assert reconcile_interaction(factory)
        assert not reconcile_interaction(factory)
        final = client.get(url + "/" + parent["id"] + "/interactions").json()[0]
        assert final["state"] == "child_created" and final["child_task_id"]
        child = client.get(url + "/" + final["child_task_id"]).json()
        assert child["owner_agent_id"] == researcher and child["state"] == "pending"
        assert child["evidence_sha256"] is None
        original = client.get(url + "/" + parent["id"]).json()
        assert original["state"] == "active" and original["owner_agent_id"] == dev
        assert original["waiting_for_delegated_child_ids"] == [child["id"]]
        with factory.begin() as session:
            from agentic_company.db import MissionTaskRow
            session.get(MissionTaskRow, child["id"]).state = "reviewed"
        forged = client.get(url + "/" + parent["id"]).json()
        assert forged["waiting_for_delegated_child_ids"] == [child["id"]]
        # A status bit without independently verified evidence must not clear the gate.

    finally:
        close(client, engine)


def test_nested_delegation_stops_at_three_hops_and_keeps_parent_owner(tmp_path):
    from agentic_company.db import CollaborationRequestRow

    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        first, second = agent(client, org, "First"), agent(client, org, "Second")
        relate(client, org, first, second, "delegates_to")
        relate(client, org, second, first, "delegates_to")
        parent = start(client, url, new(client, url, "hop-root-task", owner=first)).json()
        current = parent
        for hop in (1, 2, 3):
            recipient = second if hop % 2 else first
            created = create_interaction(client, url, current, "delegate", recipient,
                                         f"delegate-hop-{hop:03d}")
            assert created.status_code == 202, created.text
            relation_id = created.json()["collaboration_id"]
            with factory() as session:
                assert session.get(CollaborationRequestRow, relation_id).hops == hop
            reply(client, org, relation_id, recipient)
            assert reconcile_interaction(factory)
            link = client.get(url + "/" + current["id"] + "/interactions").json()[0]
            assert link["state"] == "child_created"
            assert client.get(url + "/" + current["id"]).json()["owner_agent_id"] == (
                first if hop == 1 else second if hop == 2 else first)
            current = client.get(url + "/" + link["child_task_id"]).json()
            assert current["owner_agent_id"] == recipient
            assert current["delegation_depth"] == hop
            assert current["delegation_hop_limit"] == 3
        blocked = create_interaction(client, url, current, "delegate", first,
                                     "delegate-hop-004")
        assert blocked.status_code == 409
        assert "hop limit" in blocked.json()["detail"]
        assert client.get(url + "/" + current["id"] + "/interactions").json() == []
        assert client.get(url + "/" + parent["id"]).json()["state"] == "active"
    finally:
        close(client, engine)


def test_worker_rejects_tampered_delegation_hop_before_child_creation(tmp_path):
    from agentic_company.db import CollaborationRequestRow

    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        owner, recipient = agent(client, org, "Owner"), agent(client, org, "Recipient")
        relate(client, org, owner, recipient, "delegates_to")
        parent = start(client, url, new(client, url, "tampered-hop-task", owner=owner)).json()
        created = create_interaction(client, url, parent, "delegate", recipient,
                                     "delegate-tampered-001")
        assert created.status_code == 202
        relation_id = created.json()["collaboration_id"]
        reply(client, org, relation_id, recipient)
        with factory.begin() as session:
            session.get(CollaborationRequestRow, relation_id).hops = 2
        assert reconcile_interaction(factory)
        link = client.get(url + "/" + parent["id"] + "/interactions").json()[0]
        assert link["state"] == "invalid" and link["child_task_id"] is None
        assert link["error_code"] == "TASK_DELEGATION_DEPTH_EXCEEDED"
    finally:
        close(client, engine)


def test_handoff_updates_task_only_after_accepted_recipient_response(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev, maintainer = agent(client, org, "Developer"), agent(client, org, "Maintainer")
        set_mission_owner(client, wid, mid, dev)
        task = new(client, url, "handoff-ready", owner=dev)
        task = start(client, url, task).json()
        pending = create_interaction(client, url, task, "handoff", maintainer,
                                     "handoff-task-001")
        assert pending.status_code == 202, pending.text
        assert client.get(url + "/" + task["id"]).json()["owner_agent_id"] == dev
        assert not reconcile_interaction(factory)
        reply(client, org, pending.json()["collaboration_id"], maintainer)
        assert reconcile_interaction(factory)
        changed = client.get(url + "/" + task["id"]).json()
        assert changed["owner_agent_id"] == maintainer
        assert changed["state"] == "active" and changed["evidence_sha256"] is None
        mission_owner = client.get(f"/api/workspaces/{wid}/missions/{mid}/owner").json()
        assert mission_owner["agent_id"] == maintainer
        assert client.get(url + "/" + task["id"] + "/interactions").json()[0]["state"] == "applied"
    finally:
        close(client, engine)


def test_escalation_and_report_require_relation_and_do_not_grant_authority(tmp_path):
    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev, manager = agent(client, org, "Developer"), agent(client, org, "Manager")
        task = new(client, url, "escalate-api", owner=dev)
        endpoint = url + "/" + task["id"] + "/interactions"
        assert create_interaction(client, url, task, "escalate", manager,
                                  "escalate-task-001").status_code == 409
        relate(client, org, dev, manager, "reports_to")
        escalated = create_interaction(client, url, task, "escalate", manager,
                                       "escalate-task-001")
        assert escalated.status_code == 202, escalated.text
        reply(client, org, escalated.json()["collaboration_id"], manager)
        assert reconcile_interaction(factory)
        reported = create_interaction(client, url, task, "report", manager,
                                      "report-task-001")
        assert reported.status_code == 202
        reply(client, org, reported.json()["collaboration_id"], manager, False)
        assert reconcile_interaction(factory)
        rows = client.get(endpoint).json()
        assert [row["state"] for row in rows] == ["acknowledged", "declined"]
        current = client.get(url + "/" + task["id"]).json()
        assert current["state"] == "pending" and current["owner_agent_id"] == dev
        assert current["evidence_sha256"] is None
    finally:
        close(client, engine)


def test_parent_advisory_review_cannot_bypass_accepted_child(tmp_path):
    from agentic_company.collaboration_worker import process_one as run_adviser
    from agentic_company.mission_task_worker import process_one as reconcile_advice

    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        owner, specialist = agent(client, org, "Accountable"), agent(client, org, "Specialist")
        relate(client, org, owner, specialist, "delegates_to")
        parent = new(client, url, "parent-review-guard", owner=owner)
        parent = start(client, url, parent).json()
        response = create_interaction(client, url, parent, "delegate", specialist,
                                      "delegate-review-gate-001")
        assert response.status_code == 202, response.text
        collaboration_id = response.json()["collaboration_id"]
        reply(client, org, collaboration_id, specialist)
        assert reconcile_interaction(factory)

        reviewer = agent(client, org, "Parent adviser")
        task_url = url + "/" + parent["id"]
        current = client.get(task_url).json()
        consultation = client.post(task_url + "/consult", json={
            "expected_version": current["version"],
            "request_key": "parent-review-advice",
            "to_agent_id": reviewer,
            "purpose": "Review the parent's advisory work",
            "expected_result": "Record an independent recommendation for the parent",
        })
        assert consultation.status_code == 202, consultation.text
        assert run_adviser(factory, str(engine.url), adviser=lambda *_: {
            "answer": "The parent can prepare a review. The delegated child still needs independent review.",
        })
        assert reconcile_advice(factory)
        current = client.get(task_url).json()
        assert current["state"] == "review_ready"
        blocked = client.post(url + "/" + parent["id"] + "/review", json={
            "expected_version": current["version"],
            "decision": "accepted",
            "note": "Accepting parent before delegated child is independently reviewed",
        })
        assert blocked.status_code == 409, blocked.text
        assert "Delegated child" in blocked.json()["detail"]
        assert client.get(url + "/" + parent["id"]).json()["state"] == "review_ready"
    finally:
        close(client, engine)



def test_delegation_returns_real_child_advisory_proof_before_parent_review(tmp_path):
    from agentic_company.collaboration_worker import process_one as run_adviser
    from agentic_company.mission_task_worker import process_one as reconcile_advice
    from agentic_company.db import CollaborationRequestRow, TaskDelegationReturnRow

    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev, specialist = agent(client, org, "Developer"), agent(client, org, "Specialist")
        relate(client, org, dev, specialist, "delegates_to")
        parent = new(client, url, "delegated-return-parent", owner=dev)
        parent = start(client, url, parent).json()
        consultation = client.post(url + "/" + parent["id"] + "/consult", json={
            "expected_version": parent["version"],
            "request_key": "case0004",
            "to_agent_id": specialist,
            "purpose": "Investigate the parent task before delegating a scoped subtask",
            "expected_result": "Provide traceable advisory findings for the owner",
        })
        assert consultation.status_code == 202, consultation.text
        assert run_adviser(factory, "sqlite:///unused", adviser=lambda *_: {
            "answer": "Review the API boundaries and restrict the change surface.",
            "uncertainty": "No repository execution was performed.",
        })
        assert reconcile_advice(factory)
        parent = client.get(url + "/" + parent["id"]).json()
        assert parent["state"] == "review_ready"
        delegation = create_interaction(client, url, parent, "delegate", specialist,
                                        "delegation-return-001")
        assert delegation.status_code == 202, delegation.text
        link_id = delegation.json()["collaboration_id"]
        reply(client, org, link_id, specialist)
        assert reconcile_interaction(factory)
        link = client.get(url + "/" + parent["id"] + "/interactions").json()[0]
        assert link["state"] == "child_created" and link["return_status"] == "awaiting_child_review"
        child_id = link["child_task_id"]
        assert child_id in client.get(url + "/" + parent["id"]).json()["waiting_for_delegated_child_ids"]

        def accept_parent():
            latest = client.get(url + "/" + parent["id"]).json()
            return client.post(url + "/" + parent["id"] + "/review", json={
                "expected_version": latest["version"],
                "decision": "accepted",
                "note": "Independently reviewed the delegation return and parent advice.",
            })

        assert accept_parent().status_code == 409
        child = client.get(url + "/" + child_id).json()
        child = start(client, url, child).json()
        child_consult = client.post(url + "/" + child_id + "/consult", json={
            "expected_version": child["version"],
            "request_key": "child-evidence-101",
            "to_agent_id": dev,
            "purpose": "Produce the delegated child investigation with model trace",
            "expected_result": "Return concrete, separately reviewable advice to owner",
        })
        assert child_consult.status_code == 202, child_consult.text
        assert run_adviser(factory, "sqlite:///unused", adviser=lambda *_: {
            "answer": "The delegated result is to validate endpoint status and response schema.",
            "uncertainty": "No external tool or repository code was executed.",
        })
        assert reconcile_advice(factory)
        pending = client.get(url + "/" + child_id).json()
        assert pending["state"] == "review_ready"
        assert not reconcile_interaction(factory)
        accepted = client.post(url + "/" + child_id + "/review", json={
            "expected_version": pending["version"],
            "decision": "accepted",
            "note": "Reviewed exact child advice trace; no software QA claimed.",
        })
        assert accepted.status_code == 200, accepted.text
        assert reconcile_interaction(factory)
        assert not reconcile_interaction(factory)
        returned = client.get(url + "/" + parent["id"] + "/interactions").json()[0]
        assert returned["state"] == "returned" and returned["return_status"] == "verified"
        receipt = returned["child_return"]
        assert receipt["review_version"] == accepted.json()["version"]
        assert receipt["evidence_sha256"] == accepted.json()["evidence_sha256"]
        assert receipt["release_ready"] is False
        assert not client.get(url + "/" + parent["id"]).json()["waiting_for_delegated_child_ids"]
        with factory() as session:
            assert session.get(TaskDelegationReturnRow, link_id).receipt_sha256 == receipt["receipt_sha256"]

        with factory.begin() as session:
            row = session.get(CollaborationRequestRow, child_consult.json()["collaboration_id"])
            original = row.response
            row.response = "Tampered consultation after return receipt issued"
        assert accept_parent().status_code == 409
        assert client.get(url + "/" + parent["id"] + "/interactions").json()[0]["return_status"] == "stale"
        with factory.begin() as session:
            session.get(CollaborationRequestRow, child_consult.json()["collaboration_id"]).response = original
        reviewed = accept_parent()
        assert reviewed.status_code == 200, reviewed.text
        assert reviewed.json()["state"] == "reviewed"
        assert reviewed.json()["review_level"] == "advisory_only"
    finally:
        close(client, engine)


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
@pytest.mark.parametrize("tamper_stage", ["none", "claim", "finish"])
def test_parent_consultation_uses_only_a_verified_child_return(tmp_path, monkeypatch, backend, tamper_stage):
    from agentic_company.collaboration_worker import process_one as run_adviser
    from agentic_company.mission_task_worker import process_one as reconcile_advice
    from agentic_company.db import CollaborationRequestRow, CollaborationRunRow, make_session_factory

    if backend == "postgres":
        if not (os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL") and os.getenv("AGENTIC_COMPANY_TEST_DB_ADVISORY_URL")):
            pytest.skip("Disposable API and advisory PostgreSQL URLs are required")
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, factory, wid, mid, url, org = setup(
        tmp_path, database_url=os.environ["AGENTIC_COMPANY_TEST_DB_API_URL"] if backend == "postgres" else None)
    try:
        approve(client, url)
        owner, specialist = agent(client, org, "Owner"), agent(client, org, "Specialist")
        relate(client, org, owner, specialist, "delegates_to")
        parent = start(client, url, new(client, url, "continued-parent", owner=owner)).json()
        delegation = create_interaction(client, url, parent, "delegate", specialist,
                                        "continue-child-001")
        assert delegation.status_code == 202
        return_id = delegation.json()["collaboration_id"]
        reply(client, org, return_id, specialist)
        assert reconcile_interaction(factory)
        child_id = client.get(url + "/" + parent["id"] + "/interactions").json()[0]["child_task_id"]
        request = {
            "expected_version": parent["version"], "request_key": "case0005",
            "to_agent_id": specialist, "purpose": "Continue the parent task using reviewed child evidence",
            "expected_result": "Summarize the next bounded step for the owner",
            "delegation_return_id": return_id,
        }
        consult_url = url + "/" + parent["id"] + "/consult"
        assert client.post(consult_url, json=request).status_code == 409
        child = start(client, url, client.get(url + "/" + child_id).json()).json()
        child_consult = client.post(url + "/" + child_id + "/consult", json={
            "expected_version": child["version"], "request_key": "case0006",
            "to_agent_id": owner, "purpose": "Examine the delegated child requirement with trace",
            "expected_result": "Provide bounded evidence for independent review",
        })
        assert child_consult.status_code == 202
        for _ in range(10):
            with factory() as session:
                if session.get(CollaborationRequestRow,
                    child_consult.json()["collaboration_id"]).state == "answered":
                    break
            assert run_adviser(factory, "sqlite:///unused", adviser=lambda *_: {
                "answer": "The reviewed child found a narrow, testable API adjustment.",
                "uncertainty": "No external action was taken.",
            })
        for _ in range(10):
            if client.get(url + "/" + child_id).json()["state"] == "review_ready":
                break
            assert reconcile_advice(factory)
        child = client.get(url + "/" + child_id).json()
        reviewed_child = client.post(url + "/" + child_id + "/review", json={
            "expected_version": child["version"], "decision": "accepted",
            "note": "Reviewed the child trace independently for advisory use.",
        })
        assert reviewed_child.status_code == 200, reviewed_child.text
        assert reconcile_interaction(factory)
        assert client.get(url + "/" + parent["id"] + "/interactions").json()[0]["return_status"] == "verified"
        queued = client.post(consult_url, json=request)
        assert queued.status_code == 202, queued.text
        assert client.post(consult_url, json={**request,
            "request_key": "case0007"}).status_code == 409
        observed = []

        def tamper_child():
            with factory.begin() as session:
                session.get(CollaborationRequestRow,
                    child_consult.json()["collaboration_id"]).response = "Tampered child advice"

        if tamper_stage == "claim":
            tamper_child()

        def adviser(_, context):
            observed.append(context["delegated_return"])
            if tamper_stage == "finish":
                tamper_child()
            return {"answer": "The parent can now plan a bounded follow-up from the reviewed child.",
                    "uncertainty": "The child return is advice, not approval to deploy."}

        adviser_factory = factory
        adviser_engine = None
        if backend == "postgres":
            monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_advisory_worker")
            adviser_engine, adviser_factory = make_session_factory(
                os.environ["AGENTIC_COMPANY_TEST_DB_ADVISORY_URL"],
                expected_role="agentic_company_advisory_worker")
        try:
            assert run_adviser(adviser_factory, "sqlite:///unused", adviser=adviser) is (tamper_stage != "claim")
        finally:
            if adviser_engine is not None:
                adviser_engine.dispose()
        if tamper_stage != "none":
            with factory() as session:
                assert session.get(CollaborationRequestRow,
                    queued.json()["collaboration_id"]).state == "invalid"
                assert session.get(CollaborationRunRow,
                    queued.json()["collaboration_id"]).state == "invalid"
            assert client.get(url + "/" + parent["id"]).json()["state"] == "active"
            return
        assert len(observed) == 1
        assert observed[0]["child_task_id"] == child_id
        assert "narrow, testable API adjustment" in observed[0]["answer"]
        assert reconcile_advice(factory)
        continued = client.get(url + "/" + parent["id"]).json()
        assert continued["state"] == "review_ready" and continued["owner_agent_id"] == owner
    finally:
        close(client, engine)


def test_parent_cannot_accept_while_delegation_awaits_recipient(tmp_path):
    from agentic_company.collaboration_worker import process_one as run_adviser
    from agentic_company.mission_task_worker import process_one as reconcile_advice

    client, engine, factory, wid, mid, url, org = setup(tmp_path)
    try:
        approve(client, url)
        dev, specialist = agent(client, org, "Developer"), agent(client, org, "Specialist")
        relate(client, org, dev, specialist, "delegates_to")
        parent = new(client, url, "pending-delegation-review", owner=dev)
        parent = start(client, url, parent).json()
        consultation = client.post(url + "/" + parent["id"] + "/consult", json={
            "expected_version": parent["version"], "request_key": "pending-parent-1001",
            "to_agent_id": specialist,
            "purpose": "Diagnose the scoped upstream API failure",
            "expected_result": "Return independently traceable advisory diagnosis",
        })
        assert consultation.status_code == 202
        assert run_adviser(factory, "sqlite:///unused", adviser=lambda *_: {
            "answer": "Verify the upstream API response contract and status code."
        })
        assert reconcile_advice(factory)
        parent = client.get(url + "/" + parent["id"]).json()
        delegated = create_interaction(client, url, parent, "delegate", specialist,
                                        "pending-delegation-1001")
        assert delegated.status_code == 202
        pending = client.get(url + "/" + parent["id"]).json()
        assert delegated.json()["collaboration_id"] in pending["waiting_for_delegated_child_ids"]
        payload = {
            "expected_version": pending["version"], "decision": "accepted",
            "note": "This advice cannot finish with a pending recipient decision.",
        }
        endpoint = url + "/" + parent["id"] + "/review"
        assert client.post(endpoint, json=payload).status_code == 409
        reply(client, org, delegated.json()["collaboration_id"], specialist, accepted=False)
        assert reconcile_interaction(factory)
        assert client.get(url + "/" + parent["id"]).json()["waiting_for_delegated_child_ids"] == []
        accepted = client.post(endpoint, json=payload)
        assert accepted.status_code == 200 and accepted.json()["state"] == "reviewed"
    finally:
        close(client, engine)
