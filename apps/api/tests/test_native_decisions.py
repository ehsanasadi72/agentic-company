"""Verify typed native responses and withheld claims through ordinary chat."""

import json
from uuid import uuid4

import pytest

from agentic_company.native_decisions import NATIVE_DECISION_PREFIX
from test_chat_execution_path import start_body
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_run_capabilities import bundle, dispatch  # noqa: F401


def envelope(value):
    return NATIVE_DECISION_PREFIX + "\n" + json.dumps(value)


def ask_for_region():
    return {
        "schema_version": 1, "kind": "input_required", "question": "Which sales region should I use?",
        "answer_schema": {"type": "object", "required": ["region"], "additionalProperties": False,
            "properties": {"region": {"type": "string", "title": "Region", "maxLength": 120}}},
    }


def run_decision(bundle, path, turn, content):
    client = bundle["client"]
    ready = client.get(bundle["readiness"], params={"turn_id": turn}).json()
    assert ready["ready"], ready
    response = client.post(path + "/start", json=start_body(ready))
    assert response.status_code == 202, response.text
    run_id = response.json()["run_id"]
    result = answer(bundle["model"])
    result["choices"][0]["message"]["content"] = content
    observed = []

    def send(_url, _key, _payload, **_kwargs):
        observed.append(run_id)
        return result

    assert dispatch(bundle, run_id, send).state == "completed"
    assert dispatch(bundle, run_id, send).state == "not_claimed"
    assert observed == [run_id]
    turns = path.rsplit("/", 1)[0]
    return next(row for row in client.get(turns).json()["items"] if row["id"] == turn)


@pytest.mark.parametrize("kind", ["plain", "missing-input", "unknown-output", "duplicate-fields", "sensitive-field"])
def test_decision_is_saved_or_withheld_according_to_exact_envelope(bundle, kind):
    expected = None
    if kind == "plain":
        content = "A plain research response."
    elif kind == "missing-input":
        content = envelope(ask_for_region())
    elif kind == "unknown-output":
        content = envelope({"schema_version": 1, "kind": "final", "summary": "A document is ready.",
                            "output_refs": [{"output_ref": f"document:{uuid4()}", "content_sha256": "a" * 64}]})
        expected = "NATIVE_OUTPUT_UNAVAILABLE"
    elif kind == "duplicate-fields":
        content = (NATIVE_DECISION_PREFIX + "\n"
                   '{"schema_version":1,"kind":"input_required","kind":"final"}')
        expected = "NATIVE_DECISION_INVALID"
    else:
        content = envelope({**ask_for_region(), "question": "What is the operator password?"})
        expected = "NATIVE_DECISION_INVALID"

    visible = run_decision(bundle, bundle["path"], bundle["turn"], content)
    if expected:
        assert visible["blocked_reason"] == expected
        assert not visible["response_available"] and visible["response_text"] is None
        assert visible.get("decision") is None
    elif kind == "missing-input":
        assert visible["waiting_reason"] == {"code": "INPUT_REQUIRED", "resumable": True}
        assert visible["decision"]["kind"] == "input_required"
        assert visible["decision"]["answer_schema"]["required"] == ["region"]
    else:
        assert visible["response_available"] and visible["response_text"] == content
        assert visible.get("decision") is None


def test_repeated_typed_question_is_bounded_in_a_single_conversation(bundle):
    client = bundle["client"]
    path, turn = bundle["path"], bundle["turn"]
    turns = path.rsplit("/", 1)[0]
    messages = turns.removesuffix("/turns") + "/messages"
    for index in range(3):
        if index:
            message = client.post(messages, json={"request_id": str(uuid4()), "content": "Use the west region."})
            assert message.status_code == 201, message.text
            queued = client.post(turns, json={"request_id": str(uuid4()), "message_id": message.json()["id"]})
            assert queued.status_code == 201, queued.text
            turn = queued.json()["id"]
            path = f"{turns}/{turn}"
        visible = run_decision(bundle, path, turn, envelope(ask_for_region()))
        if index < 2:
            assert visible["decision"]["kind"] == "input_required"
        else:
            assert visible["blocked_reason"] == "NATIVE_DECISION_REPEAT_LIMIT"
            assert not visible["response_available"] and visible.get("decision") is None
