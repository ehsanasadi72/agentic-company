"""Reproduce the observed missing-input status on bounded Task admission."""
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.oidc import SecuritySettings
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_native_decisions import ask_for_region, envelope
from test_task_document_returns import attachment
from test_task_native_execution import native_task, start_task  # noqa: F401


def test_task_status_does_not_offer_missing_input_as_a_deliverable(native_task):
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
    assert turn["decision"]["origin"]["task_id"] is None and turn["decision"]["origin"]["task_version"] is None
    current = client.get(task_url).json()
    response = client.post(documents, json=attachment({"child": current, "turn_id": admitted["turn_id"],
        "content": turn["response_text"]}))
    assert response.status_code == 409 and "missing input" in response.text, response.text
    # The Work UI uses this digest as its condition for offering attachment.
    assert client.get(path).json()["response_sha256"] is None
