"""Contract tests for actual autonomous specialist advisory, without fake production fallback."""
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from langgraph.checkpoint.memory import InMemorySaver

from agentic_company import collaboration_worker
from agentic_company.advisory_attempt import read_advisory_trace
from agentic_company.advisory_payload import advisory_messages, advisory_messages_sha256
from agentic_company.collaboration_graph import AdvisoryAnswer, build_advice_graph
from agentic_company.collaboration_worker import (
    claim, finish, process_one, recover_expired,
)
from agentic_company.db import AgentProfileRow, CollaborationRequestRow, CollaborationRunRow, make_session_factory
from agentic_company.main import create_app


def setup(tmp_path):
    url = "sqlite:///" + str(tmp_path / "consult.db")
    client = TestClient(create_app(url))
    client.__enter__()
    wid = client.post("/api/workspaces", json={"name": "Research Team", "blueprint_id": "collaborative-team"}).json()["id"]
    base = f"/api/workspaces/{wid}/organization"
    dev = client.post(base + "/agents", json={"name": "Developer", "role": "Python Developer"}).json()["id"]
    researcher = client.post(base + "/agents", json={
        "name": "Researcher", "role": "Tech Researcher", "capabilities": ["API debugging"]
    }).json()["id"]
    body = {
        "request_key": "investigate-001", "from_agent_id": dev, "to_agent_id": researcher,
        "kind": "consult", "purpose": "Investigate a failing API integration path",
        "expected_result": "Explain the likely cause and propose the next diagnostic step",
    }
    cr = client.post(base + "/collaborations", json=body)
    assert cr.status_code == 201
    engine, factory = make_session_factory(url)
    return client, engine, factory, url, wid, base, cr.json()["id"], researcher


def close(client, engine):
    client.__exit__(None, None, None)
    engine.dispose()


def test_advisory_is_a_real_langgraph_node_with_saved_state():
    saver = InMemorySaver()
    graph = build_advice_graph(lambda state: AdvisoryAnswer(
        answer="Inspect the upstream API response and the version of its client library.",
        uncertainty="I cannot inspect the live service with the current tools.",
    ), saver)
    data = {
        "purpose": "Debug a failing API", "expected_result": "Likely root cause and next step",
        "specialist_role": "Researcher", "capabilities": ["API analysis"],
    }
    config = {"configurable": {"thread_id": "consultation-test"}}
    result = graph.invoke(data, config)
    assert result["advice"]["answer"].startswith("Inspect")
    assert graph.get_state(config).values["advice"]["uncertainty"].startswith("I cannot")


def test_nested_organization_consult_keeps_its_existing_parent_semantics(tmp_path):
    client, engine, factory, url, wid, base, rid, target = setup(tmp_path)
    try:
        with factory.begin() as session:
            parent = session.get(CollaborationRequestRow, rid)
            nested = CollaborationRequestRow(
                workspace_id=wid, mission_id=None, parent_id=rid,
                from_agent_id=target, to_agent_id=parent.from_agent_id,
                kind="consult", request_key="nested-advice-001",
                purpose="Continue the organization consultation with a second specialist",
                expected_result="Return a bounded diagnostic recommendation",
                state="pending")
            session.add(nested)
            session.flush()
            nested_id = nested.id
            session.add(CollaborationRunRow(collaboration_id=nested_id,
                workspace_id=wid, state="queued", attempts=0))
        for _ in range(2):
            assert process_one(factory, url, adviser=lambda *_: {
                "answer": "Review the scoped request and its recorded evidence before deciding.",
                "uncertainty": "No external tool was used.",
            })
        with factory() as session:
            assert session.get(CollaborationRequestRow, nested_id).state == "answered"
            assert session.get(CollaborationRunRow, nested_id).state == "completed"
    finally:
        close(client, engine)


def test_consultation_worker_answers_and_preserves_accountability(tmp_path):
    client, engine, factory, url, wid, base, rid, target = setup(tmp_path)
    try:
        assert client.get(base + f"/collaborations/{rid}/run").json()["state"] == "queued"
        calls = []
        assert process_one(factory, url, adviser=lambda cid, ctx: (
            calls.append((cid, ctx["specialist_role"])) or {
                "answer": "Read the failing request headers and compare the API contract.",
                "uncertainty": "I have no direct network or repository tool access.",
            }
        ))
        assert calls == [(rid, "Tech Researcher")]
        assert process_one(factory, url, adviser=lambda *_: (_ for _ in ()).throw(AssertionError("duplicate"))) is False
        result = client.get(base + "/collaborations").json()[0]
        assert result["state"] == "answered"
        assert "no direct network" in result["response"]
        run = client.get(base + f"/collaborations/{rid}/run").json()
        assert run["state"] == "completed"
        assert run["attempts"] == 1
        with factory() as session:
            row = session.get(CollaborationRunRow, rid)
            assert "profile_version" in row.trace_json
    finally:
        close(client, engine)


def test_missing_credentials_are_blocked_not_a_fake_answer(tmp_path):
    client, engine, factory, url, wid, base, rid, target = setup(tmp_path)
    try:
        def missing(*_):
            raise RuntimeError("MODEL_NOT_CONFIGURED")
        assert process_one(factory, url, adviser=missing)
        assert client.get(base + f"/collaborations/{rid}/run").json()["state"] == "blocked"
        relation = client.get(base + "/collaborations").json()[0]
        assert relation["state"] == "blocked"
        assert relation["response"] is None
        retry = client.post(base + f"/collaborations/{rid}/retry")
        assert retry.status_code == 202
        assert process_one(factory, url, adviser=missing)
        assert client.get(base + f"/collaborations/{rid}/run").json()["attempts"] == 2
        assert client.post(base + f"/collaborations/{rid}/retry").status_code == 409
    finally:
        close(client, engine)


def test_expired_consultation_and_late_result_are_fenced(tmp_path):
    client, engine, factory, url, wid, base, rid, target = setup(tmp_path)
    try:
        initial = datetime.now(timezone.utc)
        first = claim(factory, current=initial)
        assert first is not None
        assert claim(factory, current=initial) is None
        assert recover_expired(factory, current=initial + timedelta(seconds=121)) == 1
        assert not finish(
            factory, rid, first[1], agent_id=target, agent_version=first[4],
            answer=AdvisoryAnswer(answer="Invalid late model result for a revoked run."),
        )
        assert client.get(base + "/collaborations").json()[0]["response"] is None
        assert client.post(base + f"/collaborations/{rid}/retry").status_code == 202
        assert process_one(factory, url, adviser=lambda _rid, _ctx: {
            "answer": "Re-run a narrowly scoped, independently verified diagnostic.",
            "uncertainty": "",
        })
        assert client.get(base + "/collaborations").json()[0]["state"] == "answered"
    finally:
        close(client, engine)


def test_profile_mutation_invalidates_inflight_advisory_reply(tmp_path):
    client, engine, factory, url, wid, base, rid, target = setup(tmp_path)
    try:
        started = claim(factory)
        assert started
        update = client.put(base + f"/agents/{target}", json={
            "expected_version": 1, "role": "Research Lead",
            "capabilities": ["review"], "skills": [], "enabled": True,
        })
        assert update.status_code == 200
        assert not finish(factory, rid, started[1], agent_id=target, agent_version=1,
                          answer=AdvisoryAnswer(answer="A reply from a stale profile should not be accepted."))
        assert client.get(base + "/collaborations").json()[0]["response"] is None
    finally:
        close(client, engine)


@pytest.mark.parametrize("failure", ["timeout", "process_exit", "legacy_interrupted", "legacy_queued"])
def test_unknown_advisory_outcome_can_never_retry_same_request(tmp_path, monkeypatch, failure):
    client, engine, factory, url, _, base, rid, _ = setup(tmp_path)
    sends = []

    def provider(_url, _rid, context, *, before_send):
        digest = advisory_messages_sha256(advisory_messages(context))
        before_send(digest)
        with factory() as session:
            trace = read_advisory_trace(session.get(CollaborationRunRow, rid).trace_json)
            assert trace == {"dispatch_phase": "started", "payload_sha256": digest}
        sends.append(rid)
        # A second invocation of the same graph node cannot cross the fence.
        with pytest.raises(RuntimeError, match="ADVISORY_CLAIM_STALE"):
            before_send(digest)
        if failure == "process_exit":
            raise SystemExit("simulated worker exit")
        raise TimeoutError("synthetic provider timeout")

    monkeypatch.setattr(collaboration_worker, "postgres_advice", provider)
    try:
        if failure == "process_exit":
            with pytest.raises(SystemExit, match="simulated worker exit"):
                process_one(factory, url)
            assert recover_expired(factory, current=datetime.now(timezone.utc) + timedelta(seconds=121)) == 1
        elif failure.startswith("legacy_"):
            with factory.begin() as session:
                row = session.get(CollaborationRunRow, rid)
                row.state = "queued" if failure == "legacy_queued" else "interrupted"
                row.attempts = 1
                row.error_code = "ADVISORY_INTERRUPTED" if failure == "legacy_interrupted" else None
                row.trace_json = None
            if failure == "legacy_queued":
                assert not process_one(factory, url)
        else:
            assert process_one(factory, url)

        run = client.get(base + f"/collaborations/{rid}/run").json()
        if failure != "legacy_interrupted":
            assert run["state"] == "unknown" and run["error_code"] == "ADVISORY_OUTCOME_UNKNOWN"
            collaboration = client.get(base + "/collaborations").json()[0]
            assert collaboration["state"] == "unknown" and collaboration["response"] is None
        denied = client.post(base + f"/collaborations/{rid}/retry")
        assert denied.status_code == 409 and "outcome unknown" in denied.json()["detail"]
        assert not process_one(factory, url)
        assert sends == ([] if failure.startswith("legacy_") else [rid])
        assert run["attempts"] == 1
    finally:
        close(client, engine)
