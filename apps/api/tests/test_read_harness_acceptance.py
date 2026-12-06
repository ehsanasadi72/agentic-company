"""Verify the finite read-harness policy from confirmation through a scoped call."""
from uuid import uuid4

import pytest

from agentic_company.db import ModelBudgetRow, ModelRunRow
from agentic_company.native_work_policy import checked_native_work_policy
from agentic_company.tool_models import ToolInvocationRow
from test_chat_execution_path import start_body
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_model_profiles import profile
from test_run_capabilities import bundle, dispatch, proposal  # noqa: F401


@pytest.mark.parametrize("provider_case", ["allowed", "unoffered_read"])
def test_read_harness_is_versioned_and_cannot_expand_confirmed_authority(bundle, provider_case):
    client, wid = bundle["client"], bundle["wid"]
    ids = list(bundle["grants"])
    start = bundle["path"] + "/start"

    def quote(harness, **changes):
        return client.get(bundle["readiness"], params={"turn_id": bundle["turn"],
            "tool_grant_ids": ids, "harness_profile": harness, **changes}).json()

    ready = quote("fast", output_tokens=128)
    assert ready["ready"], ready
    caps = ready["capability_bundle"]
    policy = caps["harness_profile"]
    assert policy["version"] == 1 and policy["review"] == "operator_confirmed_quote"
    assert policy["max_delegations"] == 0 and policy["effect"] == "read"
    assert caps["model_call_limit"] == policy["max_model_calls"] == 2
    digests = {caps["quote_sha256"]}
    for name in ("research", "engineering", "high_assurance"):
        alternate = quote(name, output_tokens=128)
        assert alternate["ready"], alternate
        digests.add(alternate["capability_bundle"]["quote_sha256"])
    assert len(digests) == 4
    assert quote("fast", output_tokens=257)["ready"] is False
    assert client.get(bundle["readiness"], params={"harness_profile": "fast"}).status_code == 422

    confirmation = {**start_body(ready), "harness_profile": "fast", "output_tokens": 128,
        "tool_grant_ids": ids, "confirm_workspace_read": True,
        "expected_context_sha256": ready["context_sha256"], "expected_capability_sha256": caps["sha256"],
        "expected_native_quote_sha256": caps["quote_sha256"]}
    assert client.post(start, json={**confirmation, "harness_profile": "research"}).status_code == 409
    assert client.post(start, json={**confirmation, "tool_grant_ids": [str(uuid4())]}).status_code == 409
    assert client.post(start, json={**confirmation, "confirm_workspace_read": False}).status_code == 422
    assert client.post(start, json={**confirmation,
        "confirm_max_reservation_microusd": confirmation["confirm_max_reservation_microusd"] + 1}).status_code == 409
    with bundle["factory"]() as session:
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0

    queued = client.post(start, json=confirmation)
    assert queued.status_code == 202, queued.text
    run_id = queued.json()["run_id"]
    sends = []

    def send(_url, _secret, payload, **_kwargs):
        sends.append(payload)
        if provider_case == "unoffered_read":
            return proposal(bundle, key="repository_inspect")
        return proposal(bundle) if len(sends) == 1 else answer(bundle["model"])

    result = dispatch(bundle, run_id, send)
    blocked = provider_case == "unoffered_read"
    assert result.state == ("unknown" if blocked else "completed"), result
    assert len(sends) == (1 if blocked else 2)
    assert sends[0]["tool_choice"] == "auto"
    if not blocked:
        assert sends[1]["tool_choice"] == "none"
    with bundle["factory"]() as session:
        saved = checked_native_work_policy(session.get(ModelRunRow, run_id))
        assert saved.manifest.harness_profile.model_dump(mode="json") == policy
        invoked = session.query(ToolInvocationRow).filter_by(run_id=run_id).count()
        assert invoked == (0 if blocked else 1)
        assert session.get(ModelBudgetRow, wid).reserved_microusd == (
            ready["max_reservation_microusd"] if blocked else 0)


def test_read_harness_rejects_a_model_without_the_tool_capability(bundle):
    client, wid = bundle["client"], bundle["wid"]
    connections = f"/api/workspaces/{wid}/model-connections"
    provider = client.get(connections).json()[0]
    profiles = f"{connections}/{provider['id']}/models"
    created = client.post(profiles, json={**profile(), "model_id": "cx/no-tools",
        "tool_calling_enabled": False})
    assert created.status_code == 201, created.text
    binding = f"{connections}/agent-bindings/{bundle['agent']}"
    expected = {"expected_version": 1, "expected_model_version": 1, "expected_connection_version": 1}
    changed = client.put(binding, json={**expected, "model_id": created.json()["id"]})
    assert changed.status_code == 200, changed.text
    before = client.get(bundle["readiness"], params={"turn_id": bundle["turn"],
        "tool_grant_ids": bundle["grants"], "harness_profile": "engineering"})
    assert before.status_code == 200, before.text
    assert before.json()["ready"] is False
    assert before.json()["setup_blocker"] == "MODEL_TOOLS_UNSUPPORTED"
    with bundle["factory"]() as session:
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
