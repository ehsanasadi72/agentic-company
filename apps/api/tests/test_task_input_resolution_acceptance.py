"""Validate a native Task question and its explicit, separately priced answer attempt."""
from dataclasses import replace
from hashlib import sha256
import json
import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from agentic_company.db import ModelBudgetReservationRow, ModelRunCallRow, NativeDecisionRow
from test_workspace_invitations import parallel

from agentic_company.task_native_models import TaskNativeAdmissionRow
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.oidc import SecuritySettings
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_native_decisions import ask_for_region, envelope
from test_security import grant, secured_client, signing_key  # noqa: F401
from test_task_document_returns import attachment, review
from test_task_native_execution import native_task, rework_body, start_task  # noqa: F401


def test_task_status_does_not_offer_missing_input_as_a_deliverable(native_task, signing_key, monkeypatch):
    client, factory, models, wid, task_url, task, documents, model = native_task
    path = task_url + "/native-run"
    _, admitted = start_task(client, factory, wid, path, task)
    missing = ask_for_region()
    response = answer(model)
    response["choices"][0]["message"]["content"] = envelope(missing)
    outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, admitted["run_id"],
        send=lambda *_args, **_kwargs: response)
    assert outcome.state == "completed", outcome
    turns = f"/api/workspaces/{wid}/conversations/{admitted['conversation_id']}/turns"
    turn = next(item for item in client.get(turns).json()["items"] if item["id"] == admitted["turn_id"])
    assert turn["decision"]["kind"] == "input_required"
    assert turn["decision"]["origin"]["task_id"] == task["id"]
    current = client.get(task_url).json()
    denied_rework = client.post(path + "/rework", json=rework_body(current, admitted["run_id"]))
    assert denied_rework.status_code == 409, denied_rework.text
    message = client.post(turns.removesuffix("/turns") + "/messages", json={"request_id": str(uuid4()),
                                                                          "content": "Use North"})
    assert message.status_code == 409, message.text
    response = client.post(documents, json=attachment({"child": current, "turn_id": admitted["turn_id"],
        "content": turn["response_text"]}))
    assert response.status_code == 409, response.text
    # The Work UI uses this digest as its condition for offering attachment.
    assert client.get(path).json()["response_sha256"] is None
    status = client.get(path).json()
    question = status["input_request"]
    assert question["task_version"] == turn["decision"]["origin"]["task_version"] == current["version"]
    assert question["run_id"] == admitted["run_id"] and question["question"] == missing["question"]
    expected_schema = missing["answer_schema"]
    expected_schema["properties"]["region"].update(minLength=1, description="")
    assert question["answer_schema"] == expected_schema and question["can_answer"]
    resolution = {"run_id": admitted["run_id"], "decision_sha256": question["decision_sha256"],
                  "answer": {"region": "North"}}
    payload = {"expected_task_version": current["version"], "output_tokens": 128, "input_resolution": resolution}
    for invalid in ({}, {"region": True}, {"region": "x" * 121}, {"region": "North", "other": 1}):
        rejected = client.post(path + "/quote", json={**payload, "input_resolution": {**resolution, "answer": invalid}})
        assert rejected.status_code in {409, 422}, rejected.text
    for changed in (
        {**payload, "expected_task_version": current["version"] - 1},
        {**payload, "input_resolution": {**resolution, "run_id": str(uuid4())}},
        {**payload, "input_resolution": {**resolution, "decision_sha256": "0" * 64}},
        {**payload, "output_tokens": 129},
    ):
        rejected = client.post(path + "/quote", json=changed)
        assert rejected.status_code == 409, rejected.text
    from agentic_company import task_native_admission
    current_admission = task_native_admission.admission_for_agent
    for field in ("config_sha256", "price_revision_id", "capacity_revision_id", "currency",
                  "input_token_bound", "reservation_amount", "skill_pins_sha256"):
        def changed_quote(*args, **kwargs):
            result = current_admission(*args, **kwargs)
            original = getattr(result, field)
            changed = original + 1 if isinstance(original, int) else "changed"
            return replace(result, **{field: changed})

        with monkeypatch.context() as drift:
            if field == "skill_pins_sha256":
                drift.setattr(task_native_admission, "prompt_skills_for_agent",
                              lambda *args: SimpleNamespace(revisions=[1], pin="changed"))
            else:
                drift.setattr(task_native_admission, "admission_for_agent", changed_quote)
            rejected = client.post(path + "/quote", json=payload)
            assert rejected.status_code == 409 and "reviewed model or budget envelope" in rejected.text, field
    quoted = client.post(path + "/quote", json=payload)
    assert quoted.status_code == 200, quoted.text
    quote = quoted.json()
    with factory() as session:
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == 1
    assert client.get(task_url).json()["version"] == current["version"]
    body = {**payload, "request_id": str(uuid4()), "expected_quote_sha256": quote["quote_sha256"],
            "confirm_reservation_amount": quote["reservation_amount"], "budget_unit": quote["budget_unit"],
            "confirm_provider_send": True}
    # Simulate refusal after preparing the linked Run and before publishing the admission.
    from fastapi import HTTPException
    from agentic_company import chat_run_preparation
    prepare = chat_run_preparation.prepare_linked_chat_run

    def refuse_after_preparation(*args, **kwargs):
        prepare(*args, **kwargs)
        raise HTTPException(409, "Injected admission failure")

    with monkeypatch.context() as fault:
        fault.setattr(chat_run_preparation, "prepare_linked_chat_run", refuse_after_preparation)
        rejected = client.post(path, json=body)
        assert rejected.status_code == 409 and "Injected admission failure" in rejected.text
    assert client.get(task_url).json()["version"] == current["version"]
    with factory() as session:
        assert session.query(ModelBudgetReservationRow).filter_by(workspace_id=wid).count() == 1
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == 1
    attempts = parallel(lambda: client.post(path, json=body), lambda: client.post(path, json=body))
    assert all(r.status_code in {202, 409} for r in attempts)
    confirmed = next(r for r in attempts if r.status_code == 202)
    assert confirmed.json()["run_id"] != admitted["run_id"]
    replay = client.post(path, json=body)
    assert replay.status_code == 202 and replay.json() == confirmed.json()
    with factory() as session:
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == 2
        first = session.query(ModelBudgetReservationRow).filter_by(run_id=admitted["run_id"]).one()
        second = session.query(ModelBudgetReservationRow).filter_by(run_id=confirmed.json()["run_id"]).one()
        assert first.state == "settled" and second.state == "reserved"
        assert session.query(ModelRunCallRow).filter_by(run_id=confirmed.json()["run_id"]).count() == 0
    assert "North" in quote["prompt"]
    next_run = confirmed.json()
    complete = answer(model)
    outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, next_run["run_id"],
                                         send=lambda *_args, **_kwargs: complete)
    assert outcome.state == "completed"
    content = complete["choices"][0]["message"]["content"]
    updated = client.get(task_url).json()
    attached = client.post(documents, json=attachment({"child": updated, "turn_id": next_run["turn_id"],
                                                       "content": content}))
    assert attached.status_code == 201, attached.text
    assert attached.json()["source_refs"]["task_delivery"]["native_admission"]["quote_sha256"] == quote["quote_sha256"]
    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    db_url = factory.kw["bind"].url.render_as_string(hide_password=False)
    with secured_client(db_url, signing_key) as (secured, _, token, _):
        grant(secured, token, wid, "answer-reviewer", "reviewer")
        secured.headers["Authorization"] = "Bearer " + token("answer-reviewer")
        verdict = review(secured, documents, attached.json())
        assert verdict.status_code == 201, verdict.text
        assert verdict.json()["decision"] == "accepted"



def test_each_question_requires_a_new_confirmation_and_stops_at_attempt_limit(native_task):
    client, factory, models, wid, task_url, task, _, model = native_task
    path = task_url + "/native-run"
    _, admitted = start_task(client, factory, wid, path, task)
    answers = []
    for attempt in range(1, 4):
        response = answer(model)
        response["choices"][0]["message"]["content"] = envelope(ask_for_region())
        outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, admitted["run_id"],
                                              send=lambda *_args, **_kwargs: response)
        assert outcome.state == "completed"
        status = client.get(path).json()
        question = status["input_request"]
        assert question["task_attempt"] == attempt and question["can_answer"] == (attempt < 3)
        payload = {"expected_task_version": question["task_version"], "output_tokens": 128,
                   "input_resolution": {"run_id": admitted["run_id"], "decision_sha256": question["decision_sha256"],
                                        "answer": {"region": f"Region {attempt}"}}}
        quoted = client.post(path + "/quote", json=payload)
        if attempt == 3:
            assert quoted.status_code == 409, quoted.text
            break
        assert quoted.status_code == 200, quoted.text
        quote = quoted.json()
        answers.append(payload["input_resolution"]["answer"])
        packet = json.loads(quote["prompt"].split("\n", 1)[1])
        assert [item["answer"] for item in packet["input_resolutions"]] == answers
        body = {**payload, "request_id": str(uuid4()), "expected_quote_sha256": quote["quote_sha256"],
                "confirm_reservation_amount": quote["reservation_amount"], "budget_unit": quote["budget_unit"],
                "confirm_provider_send": True}
        result = client.post(path, json=body)
        assert result.status_code == 202, result.text
        admitted = result.json()
    with factory() as session:
        reservations = session.query(ModelBudgetReservationRow).filter_by(workspace_id=wid).all()
        assert len(reservations) == 3 and all(row.state == "settled" for row in reservations)


@pytest.mark.parametrize("scenario", ["legacy-receipt", "unknown-settlement", "changed-manifest"])
def test_input_continuation_rechecks_parent_history(native_task, scenario):
    client, factory, models, wid, task_url, task, _, model = native_task
    path = task_url + "/native-run"
    _, parent = start_task(client, factory, wid, path, task)
    response = answer(model)
    response["choices"][0]["message"]["content"] = envelope(ask_for_region())
    outcome = dispatch_reserved_chat_run(models, SecuritySettings(), wid, parent["run_id"],
                                         send=lambda *_args, **_kwargs: response)
    assert outcome.state == "completed"
    question = client.get(path).json()["input_request"]
    digest = question["decision_sha256"]
    owner = os.getenv("AGENTIC_COMPANY_TEST_QA_OWNER_URL")
    if os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL"):
        assert owner
    engine = create_engine(owner) if owner else factory.kw["bind"]
    try:
        with Session(engine) as session, session.begin():
            if scenario == "legacy-receipt":
                row = session.get(NativeDecisionRow, (wid, parent["turn_id"]))
                packet = json.loads(row.decision_json)
                packet["origin"].update(task_id=None, task_version=None)
                legacy = json.dumps(packet, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                digest = sha256(legacy.encode()).hexdigest()
                row.decision_json, row.decision_sha256 = legacy, digest
            elif scenario == "unknown-settlement":
                session.query(ModelBudgetReservationRow).filter_by(run_id=parent["run_id"]).one().state = "unknown"
            else:
                session.get(ModelRunCallRow, (parent["run_id"], 1)).context_manifest_sha256 = "0" * 64
    finally:
        if owner:
            engine.dispose()
    payload = {"expected_task_version": question["task_version"], "output_tokens": 128,
               "input_resolution": {"run_id": parent["run_id"], "decision_sha256": digest, "answer": {"region": "West"}}}
    quoted = client.post(path + "/quote", json=payload)
    assert quoted.status_code == (200 if scenario == "legacy-receipt" else 409), quoted.text
    with factory() as session:
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == 1
        if scenario == "legacy-receipt":
            stored = session.get(NativeDecisionRow, (wid, parent["turn_id"]))
            assert (stored.decision_json, stored.decision_sha256) == (legacy, digest)


@pytest.mark.parametrize(("field", "valid", "invalid"), [
    ({"type": "boolean"}, True, [1, "true", None]),
    ({"type": "integer", "minimum": 1, "maximum": 4}, 2, [True, 2.0, "2", 5]),
    ({"type": "number", "minimum": 1, "maximum": 4}, 1.5, ["2", float("inf"), float("nan"), 0]),
    ({"type": "string", "maxLength": 10, "enum": ["East", "West"]}, "East", ["east", "", "North"]),
])
def test_exact_answer_types(field, valid, invalid):
    from agentic_company.native_decisions import NativeDecisionError, parse_native_decision, validate_input_answer

    missing = ask_for_region()
    missing["answer_schema"]["properties"]["region"] = {**field, "title": "Region"}
    decision = parse_native_decision(envelope(missing))
    assert validate_input_answer(decision, {"region": valid}) == {"region": valid}
    for rejected in invalid:
        with pytest.raises(NativeDecisionError):
            validate_input_answer(decision, {"region": rejected})


@pytest.mark.parametrize("native_task,change", [(True, "parent"), (False, "contract"), (False, "owner"),
                                                (False, "task-version")], indirect=["native_task"])
def test_changed_generation_after_answer_quote_cannot_reserve(native_task, change):
    from agentic_company.db import MissionTaskRow

    client, factory, models, wid, task_url, task, _, model = native_task
    path = task_url + "/native-run"
    quote, parent = start_task(client, factory, wid, path, task)
    response = answer(model)
    response["choices"][0]["message"]["content"] = envelope(ask_for_region())
    assert dispatch_reserved_chat_run(models, SecuritySettings(), wid, parent["run_id"],
                                      send=lambda *_args, **_kwargs: response).state == "completed"
    question = client.get(path).json()["input_request"]
    payload = {"expected_task_version": question["task_version"], "output_tokens": 128,
               "input_resolution": {"run_id": parent["run_id"], "decision_sha256": question["decision_sha256"],
                                    "answer": {"region": "West"}}}
    result = client.post(path + "/quote", json=payload)
    assert result.status_code == 200, result.text
    quoted = result.json()
    with factory.begin() as session:
        target = session.get(MissionTaskRow, task["id"])
        if change == "parent":
            session.get(MissionTaskRow, quote["parent_task_id"]).version += 1
        elif change == "contract":
            target.contract_sha256 = "0" * 64
        elif change == "owner":
            target.owner_agent_id = None
        else:
            target.version += 1
    body = {**payload, "request_id": str(uuid4()), "expected_quote_sha256": quoted["quote_sha256"],
            "confirm_reservation_amount": quoted["reservation_amount"], "budget_unit": quoted["budget_unit"],
            "confirm_provider_send": True}
    refused = client.post(path, json=body)
    assert refused.status_code == 409, refused.text
    with factory() as session:
        assert session.query(TaskNativeAdmissionRow).filter_by(workspace_id=wid).count() == 1
        held = session.query(ModelBudgetReservationRow).filter_by(workspace_id=wid).one()
        assert held.run_id == parent["run_id"] and held.state == "settled"
