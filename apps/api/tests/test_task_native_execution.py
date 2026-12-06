"""Verify explicit native Task scope and ordinary admission isolation."""
from hashlib import sha256
import os
from uuid import uuid4

import pytest

from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.db import MissionRow, MissionTaskRow, ModelBudgetReservationRow, ModelBudgetRow, ModelRunCallRow
from agentic_company.oidc import SecuritySettings
from agentic_company.task_native_models import TaskNativeAdmissionRow
from test_chat_tool_dispatch import answer
from agentic_company.task_interaction_worker import process_one
from test_mission_tasks import agent, approve, close, new, setup, start
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup as configure_model
from test_task_document_returns import attachment, worker_sessions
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
        approve(client, tasks)
        specialist = agent(client, org, "Task specialist")
        delegated = getattr(request, "param", False)
        lead = agent(client, org, "Lead") if delegated else specialist
        task = new(client, tasks, "native-execution", owner=lead)
        with factory() as session:
            mission = session.get(MissionRow, mid)
            original = mission.objective
            plan_hash = sha256(mission.proposal_json.encode()).hexdigest()
        documents = tasks.removesuffix("/tasks") + "/documents"
        contracts = tasks.removesuffix("/tasks") + "/contracts"
        draft = client.post(contracts, json={
            "request_id": str(uuid4()), "expected_revision": 0, "source_plan_sha256": plan_hash,
            "change_summary": "Review the native execution contract.",
            "contract": {"original_request": original, "objective": original,
                "requirements": [{"id": "REQ-TASK", "statement": "Return one scoped research result."}],
                "criteria": [{"id": "CRIT-TASK", "requirement_id": "REQ-TASK", "check_id": "CHECK-TASK",
                    "description": "Review the actual scoped result.", "evidence_class": "artifact"}]},
        })
        assert draft.status_code == 201, draft.text
        pin = {"expected_contract_sha256": draft.json()["contract_sha256"]}
        items = [{"target_kind": kind, "target_id": target, "task_ids": [task["id"]], "check_ids": ["CHECK-TASK"]}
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


def start_task(client, factory, wid, path, task):
    request = {"expected_task_version": task["version"], "output_tokens": 128}
    before = client.post(path + "/quote", json=request)
    assert before.status_code == 200, before.text
    quote = before.json()
    assert quote["task_attempt"] == task["attempts"] + 1 and quote["model_call_limit"] == 1
    assert quote["contract_sha256"] == task["contract_sha256"]
    with factory() as session:
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == 0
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
