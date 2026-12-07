"""Verify explicit native Task scope and ordinary admission isolation."""
from hashlib import sha256
import os
from uuid import uuid4

import pytest
from sqlalchemy import event

from agentic_company import chat_dispatch
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.db import (
    ConversationTurnRow, MissionRow, MissionTaskRow, ModelBudgetReservationRow, ModelBudgetRow, ModelRunCallRow,
)
from agentic_company.mission_graph import PlanDependencyEvidence, PlanDraft, PlanTask
from agentic_company.oidc import SecuritySettings
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.task_native_models import TaskNativeAdmissionRow
from test_chat_tool_dispatch import answer
from agentic_company.task_interaction_worker import process_one
from test_mission_tasks import agent, approve, close, new, setup, start
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup as configure_model
from test_project_execution import enroll
from test_task_document_returns import attachment, review, worker_sessions
from test_task_interactions import create_interaction, relate, reply
from test_workspace_invitations import parallel


@pytest.fixture
def native_task(tmp_path, master_key, monkeypatch, request):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    url = api_url or f"sqlite:///{tmp_path / 'task-native.db'}"
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    client, engine, factory, wid, mid, tasks, org = setup(tmp_path, database_url=url)
    try:
        scenario = getattr(request, "param", False)
        typed = scenario == "typed_evidence"
        if typed:
            plan = PlanDraft(summary="Verify explicit dependency evidence boundaries.",
                steps=["Produce and review one document"], acceptance_criteria=["Only matching evidence qualifies"],
                tasks=[PlanTask(key="native-execution", title="Produce source results",
                    deliverable="Produce one exact native source response.")] + [
                    PlanTask(key=kind.replace("_", "-"), title=f"Consume {kind} evidence",
                        deliverable="Use the proof required by the approved plan.",
                        depends_on=["native-execution"],
                        dependency_evidence=[PlanDependencyEvidence(prerequisite_key="native-execution", kind=kind)])
                    for kind in ("advisory", "reviewed_document", "functional_qa")
                ])
            with factory.begin() as session:
                session.get(MissionRow, mid).proposal_json = plan.model_dump_json()
        approve(client, tasks)
        specialist = agent(client, org, "Task specialist")
        delegated = scenario is True
        lead = agent(client, org, "Lead") if delegated else specialist
        if typed:
            materialized = client.post(tasks + "/from-plan", json={"confirm": True})
            assert materialized.status_code == 201, materialized.text
            task = next(item for item in materialized.json() if item["task_key"] == "native-execution")
            assigned = client.post(f"{tasks}/{task['id']}/assign", json={
                "expected_version": task["version"], "agent_id": specialist})
            assert assigned.status_code == 200, assigned.text
            task = assigned.json()
            covered_ids = [item["id"] for item in materialized.json()]
        else:
            task = new(client, tasks, "native-execution", owner=lead)
            covered_ids = [task["id"]]
        with factory() as session:
            mission = session.get(MissionRow, mid)
            original = mission.objective
            plan_hash = sha256(mission.proposal_json.encode()).hexdigest()
        documents = tasks.removesuffix("/tasks") + "/documents"
        contracts = tasks.removesuffix("/tasks") + "/contracts"
        source_fields = {}
        if scenario == "declared-input":
            from test_managed_artifacts import upload

            content = b"Reviewed native input."
            uploaded = upload(client, wid, content, visibility="workspace")
            assert uploaded.status_code == 201, uploaded.text
            source_fields["source_refs"] = [{"kind": "artifact", "object_id": uploaded.json()["id"],
                "revision": "1", "sha256": sha256(content).hexdigest()}]
        draft = client.post(contracts, json={
            "request_id": str(uuid4()), "expected_revision": 0, "source_plan_sha256": plan_hash,
            "change_summary": "Review the native execution contract.",
            "contract": {**source_fields, "original_request": original, "objective": original,
                "requirements": [{"id": "REQ-TASK", "statement": "Return one scoped research result."}],
                "criteria": [{"id": "CRIT-TASK", "requirement_id": "REQ-TASK", "check_id": "CHECK-TASK",
                    "description": "Review the actual scoped result.", "evidence_class": "artifact"}]},
        })
        assert draft.status_code == 201, draft.text
        pin = {"expected_contract_sha256": draft.json()["contract_sha256"]}
        items = [{"target_kind": kind, "target_id": target, "task_ids": covered_ids, "check_ids": ["CHECK-TASK"]}
                 for kind, target in [("requirement", "REQ-TASK"), ("criterion", "CRIT-TASK")]]
        assert client.post(contracts + "/1/coverage", json={**pin, "items": items}).status_code == 200
        approved = client.post(contracts + "/1/approve", json=pin)
        assert approved.status_code == 200, approved.text
        _, _, connections, provider, model = configure_model(client, wid=wid, agent=specialist)
        base = f"{connections}/{provider['id']}/models/{model['id']}"
        changes = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
        assert client.put(base + "/pricing", json={**changes, "input_microusd_per_million": 1000,
            "output_microusd_per_million": 1000}).status_code == 200
        assert client.put(base + "/capacity", json={**changes, "context_tokens": 8192, "output_tokens": 128,
            "source_kind": "operator_contract"}).status_code == 200
        task_url = f"{tasks}/{task['id']}"
        task = client.get(task_url).json()
        with worker_sessions(url, api_url) as (interactions, models):
            if delegated:
                relate(client, org, lead, specialist, "delegates_to")
                started = start(client, tasks, task)
                assert started.status_code == 200, started.text
                collaboration = create_interaction(client, tasks, started.json(), "delegate", specialist, "constrained-leaf")
                assert collaboration.status_code == 202, collaboration.text
                reply(client, org, collaboration.json()["collaboration_id"], specialist)
                assert process_one(interactions)
                child = client.get(task_url + "/interactions").json()[0]["child_task_id"]
                task_url = f"{tasks}/{child}"
                task = client.get(task_url).json()
            yield client, factory, models, wid, task_url, task, documents, model["model_id"]
    finally:
        close(client, engine)


def start_task(client, factory, wid, path, task, *, prior_admissions=0):
    request = {"expected_task_version": task["version"], "output_tokens": 128}
    before = client.post(path + "/quote", json=request)
    assert before.status_code == 200, before.text
    quote = before.json()
    assert quote["task_attempt"] == task["attempts"] + 1 and quote["model_call_limit"] == 1
    assert quote["contract_sha256"] == task["contract_sha256"]
    with factory() as session:
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == prior_admissions
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
    body = {**request, "request_id": str(uuid4()), "expected_quote_sha256": quote["quote_sha256"],
            "confirm_reservation_amount": quote["reservation_amount"], "budget_unit": quote["budget_unit"],
            "confirm_provider_send": True}
    stale = client.post(path, json={**body, "confirm_reservation_amount": quote["reservation_amount"] + 1})
    assert stale.status_code == 409, stale.text
    first, second = parallel(lambda: client.post(path, json=body), lambda: client.post(path, json=body))
    assert {first.status_code, second.status_code} <= {202, 409}, (first.text, second.text)
    admitted = [response.json() for response in (first, second) if response.status_code == 202]
    assert admitted and all(row == admitted[0] for row in admitted)
    replayed = client.post(path, json=body)
    assert replayed.status_code == 202 and replayed.json() == admitted[0], replayed.text
    return quote, admitted[0]


@pytest.mark.parametrize("stale", [False, True])
def test_native_task_admission_pins_attempt_and_fences_worker(native_task, stale):
    client, factory, models, wid, task_url, task, documents, model = native_task
    path = task_url + "/native-run"
    quote, admitted = start_task(client, factory, wid, path, task)
    with factory() as session:
        binding = session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).one()
        assert binding.task_id == task["id"] and binding.task_version == quote["task_version"]
        assert binding.prompt_sha256 == sha256(quote["prompt"].encode()).hexdigest()
        reservation = session.query(ModelBudgetReservationRow).filter_by(run_id=admitted["run_id"]).one()
        assert reservation.state == "reserved" and reservation.reserved_microusd == quote["reservation_amount"]
    turn_path = f"/api/workspaces/{wid}/conversations/{admitted['conversation_id']}/turns/{admitted['turn_id']}"
    assert client.post(turn_path + "/run/pause").status_code == 409
    ready = client.get(f"/api/workspaces/{wid}/conversations/{admitted['conversation_id']}/readiness").json()
    assert ready["ready"] is False
    assert client.post(turn_path + "/start", json={"expected_capacity_revision": 1, "expected_price_revision": 1,
        "confirm_max_reservation_microusd": quote["reservation_amount"]}).status_code == 409
    if stale:
        with factory.begin() as session:
            session.get(MissionTaskRow, task["id"]).version += 1
    response = answer(model)
    content = response["choices"][0]["message"]["content"]
    calls = []

    def send(_url, _key, payload, **_kwargs):
        calls.append(payload)
        return response

    outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, admitted["run_id"], send=send)
    status = client.get(path).json()
    assert status["settlement_state"] == "settled" and not status["delivery_verified"]
    assert client.get(task_url).json()["state"] == "active"
    with factory() as session:
        assert session.query(ModelRunCallRow).filter_by(run_id=admitted["run_id"]).count() == int(not stale)
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
    if stale:
        assert outcome.state == "blocked" and not calls and status["response_sha256"] is None
        return
    assert outcome.state == "completed" and len(calls) == 1
    assert quote["prompt"] in [msg["content"] for msg in calls[0]["messages"] if msg["role"] == "user"]
    assert "tools" not in calls[0]
    assert status["response_sha256"] == sha256(content.encode()).hexdigest()
    current = client.get(task_url).json()
    attached = client.post(documents, json=attachment({"child": current, "turn_id": admitted["turn_id"], "content": content}))
    assert attached.status_code == 201, attached.text
    provenance = attached.json()["source_refs"]["task_delivery"]
    assert provenance["native_admission"]["quote_sha256"] == quote["quote_sha256"]


@pytest.mark.parametrize("native_task", [True], indirect=True)
def test_delegated_leaf_stays_within_its_reviewed_profile(native_task):
    client, factory, models, wid, task_url, task, _, model = native_task
    path = task_url + "/native-run"
    extra = client.post(path + "/quote", json={"expected_task_version": task["version"], "output_tokens": 128,
        "tool_grant_ids": [str(uuid4())]})
    assert extra.status_code == 422, extra.text
    quote, admitted = start_task(client, factory, wid, path, task)
    assert quote["parent_task_id"]
    captured = []

    def send(_url, _key, payload, **_kwargs):
        captured.append(payload)
        return answer(model)

    outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, admitted["run_id"], send=send)
    assert outcome.state == "completed" and len(captured) == 1
    assert "tools" not in captured[0]
    with factory() as session:
        binding = session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).one()
        assert binding.parent_task_id == quote["parent_task_id"] and binding.collaboration_id
        parent = session.get(MissionTaskRow, binding.parent_task_id)
        assert parent.state == "active" and parent.version == binding.parent_task_version


def rework_body(task, run_id):
    return {"expected_task_version": task["version"], "run_id": run_id,
            "note": "Recheck the evidence with the updated fixture requirements.", "confirm": True}


def test_settled_task_rework_requires_a_fresh_exact_admission(native_task):
    client, factory, models, wid, task_url, task, _, model = native_task
    path = task_url + "/native-run"
    first_quote, first = start_task(client, factory, wid, path, task)
    first_id = first["run_id"]
    assert dispatch_reserved_chat_run(models, SecuritySettings(), wid, first_id,
                                      send=lambda *_args, **_kwargs: answer(model)).state == "completed"
    task_at_review = client.get(task_url).json()
    body = rework_body(task_at_review, first_id)
    missing_feedback = client.post(path + "/rework", json={**body, "note": "redo"})
    assert missing_feedback.status_code == 422, missing_feedback.text
    result = client.post(path + "/rework", json=body)
    assert result.status_code == 200 and result.json()["state"] == "needs_changes", result.text
    assert client.post(path + "/rework", json=body).status_code == 409
    with factory() as session:
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == 1
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
    current = client.get(task_url).json()
    second_quote, second = start_task(client, factory, wid, path, current, prior_admissions=1)
    assert second_quote["quote_sha256"] != first_quote["quote_sha256"]
    assert second["run_id"] != first_id and second["task_attempt"] == first["task_attempt"] + 1
    assert dispatch_reserved_chat_run(models, SecuritySettings(), wid, second["run_id"],
                                      send=lambda *_args, **_kwargs: answer(model)).state == "completed"


def test_unknown_native_task_cannot_rework_or_resend(native_task):
    client, factory, models, wid, task_url, task, _, _ = native_task
    path = task_url + "/native-run"
    quote, admitted = start_task(client, factory, wid, path, task)
    calls = []

    def interrupted(*_args, **_kwargs):
        calls.append(True)
        raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)

    run_id = admitted["run_id"]
    assert dispatch_reserved_chat_run(models, SecuritySettings(), wid, run_id, send=interrupted).state == "unknown"
    assert dispatch_reserved_chat_run(models, SecuritySettings(), wid, run_id, send=interrupted).state == "not_claimed"
    current = client.get(task_url).json()
    rejected = client.post(path + "/rework", json=rework_body(current, run_id))
    assert rejected.status_code == 409 and "Reconcile" in rejected.text, rejected.text
    assert client.get(path).json()["state"] == "unknown"
    assert len(calls) == 1
    with factory() as session:
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == 1
        assert session.get(ModelBudgetRow, wid).reserved_microusd == quote["reservation_amount"]


@pytest.mark.parametrize("stage", ["before-send", "after-send"])
def test_worker_rechecks_task_generation_at_provider_boundaries(native_task, monkeypatch, stage):
    client, factory, models, wid, task_url, task, _, model = native_task
    path = task_url + "/native-run"
    _, admitted = start_task(client, factory, wid, path, task)
    run_id = admitted["run_id"]
    calls = []

    def advance_version():
        with factory.begin() as session:
            session.get(MissionTaskRow, task["id"]).version += 1

    if stage == "before-send":
        original = chat_dispatch.claim_linked_chat_dispatch

        def claim_then_change(session, *args, **kwargs):
            result = original(session, *args, **kwargs)
            event.listen(session, "after_commit", lambda _session: advance_version(), once=True)
            return result

        monkeypatch.setattr(chat_dispatch, "claim_linked_chat_dispatch", claim_then_change)

    def send(*_args, **_kwargs):
        calls.append(True)
        advance_version()
        return answer(model)

    outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, run_id, send=send)
    status = client.get(path).json()
    expected_run_state = "completed" if stage == "after-send" else "blocked"
    assert outcome.state == expected_run_state, outcome
    if stage == "before-send":
        assert outcome.reason == "TASK_NATIVE_CHANGED"
    assert status["turn_state"] == expected_run_state
    assert status["blocker"] == "TASK_NATIVE_CHANGED" and status["response_sha256"] is None
    assert status["settlement_state"] == "settled"
    assert len(calls) == int(stage == "after-send")
    with factory() as session:
        reservation = session.query(ModelBudgetReservationRow).filter_by(run_id=run_id).one()
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        # Each nonzero input/output component rounds up independently at the fixture price.
        assert reservation.actual_microusd == (2 if stage == "after-send" else 0)
        recorded = session.query(ModelRunCallRow).filter_by(run_id=run_id, state="recorded").count()
        assert recorded == int(stage == "after-send")


@pytest.mark.parametrize("native_task", ["typed_evidence"], indirect=True)
def test_readiness_distinguishes_reviewed_document_advice_and_qa(native_task):
    client, factory, models, wid, task_url, task, documents, model = native_task
    tasks = task_url.rsplit("/", 1)[0]
    items = client.get(tasks)
    assert items.status_code == 200, items.text
    by_key = {item["task_key"]: item for item in items.json()}

    def blockers(key):
        row = by_key[key]
        response = client.get(f"{tasks}/{row['id']}")
        assert response.status_code == 200, response.text
        return response.json()["dependency_blockers"]

    assert blockers("advisory")[0]["code"] == "ADVISORY_REVIEW_REQUIRED"
    assert blockers("reviewed-document")[0]["code"] == "CURRENT_DOCUMENT_REVIEW_REQUIRED"
    qa_blocker = blockers("functional-qa")[0]
    assert qa_blocker["kind"] == "functional_qa" and qa_blocker["prerequisite_id"] == task["id"]
    _, admitted = start_task(client, factory, wid, task_url + "/native-run", task)
    response = answer(model)
    outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, admitted["run_id"],
        send=lambda *_args, **_kwargs: response)
    assert outcome.state == "completed", outcome
    assert blockers("reviewed-document")[0]["code"] == "CURRENT_DOCUMENT_REVIEW_REQUIRED"
    assert blockers("functional-qa") == [qa_blocker]

    current = client.get(task_url).json()
    output = client.post(documents, json=attachment({"child": current, "turn_id": admitted["turn_id"],
        "content": response["choices"][0]["message"]["content"]}))
    assert output.status_code == 201, output.text
    rejected = review(client, documents, output.json(), decision="rejected")
    assert rejected.status_code == 201, rejected.text
    assert blockers("reviewed-document")[0]["code"] == "CURRENT_DOCUMENT_REVIEW_REQUIRED"
    revised = output.json()
    revised["review_version"] = rejected.json()["review_version"]
    accepted = review(client, documents, revised)
    assert accepted.status_code == 201, accepted.text
    assert blockers("reviewed-document") == []
    assert blockers("advisory")[0]["code"] == "ADVISORY_REVIEW_REQUIRED"
    assert blockers("functional-qa") == [qa_blocker]

    with factory.begin() as session:
        turn = session.get(ConversationTurnRow, admitted["turn_id"])
        original = turn.response_text
        turn.response_text = "A different synthetic result"
    assert blockers("reviewed-document")[0]["code"] == "CURRENT_DOCUMENT_REVIEW_REQUIRED"
    with factory.begin() as session:
        session.get(ConversationTurnRow, admitted["turn_id"]).response_text = original
    assert blockers("reviewed-document") == []

    project, _ = enroll(client, f"/api/workspaces/{wid}", "Other dependency scope")
    link = client.put(f"/api/workspaces/{wid}/projects/{project}/tasks/{task['id']}")
    assert link.status_code == 200, link.text
    assert blockers("reviewed-document")[0]["code"] == "PREREQUISITE_SCOPE_CHANGED"


@pytest.mark.parametrize("native_task", ["typed_evidence"], indirect=True)
def test_unknown_native_result_cannot_satisfy_document_prerequisite(native_task):
    client, factory, models, wid, task_url, task, documents, _ = native_task
    _, admitted = start_task(client, factory, wid, task_url + "/native-run", task)

    def interrupted(*_args, **_kwargs):
        raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)

    result = dispatch_reserved_chat_run(models, SecuritySettings(), wid, admitted["run_id"], send=interrupted)
    assert result.state == "unknown", result
    current = client.get(task_url).json()
    rejected = client.post(documents, json=attachment({"child": current, "turn_id": admitted["turn_id"],
        "content": "An unverified synthetic result"}))
    assert rejected.status_code == 409, rejected.text
    tasks = task_url.rsplit("/", 1)[0]
    items = client.get(tasks).json()
    waiting = next(item for item in items if item["task_key"] == "reviewed-document")
    assert waiting["dependency_blockers"] == [{"prerequisite_id": task["id"],
        "kind": "reviewed_document", "code": "CURRENT_DOCUMENT_REVIEW_REQUIRED"}]
