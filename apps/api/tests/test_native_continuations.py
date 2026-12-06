"""Recheck scope, exact durable proof and current quote before a continuation sends."""

import os

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ModelBudgetRow, ModelRunCallRow, ModelRunRow
from agentic_company.provider_egress import ProviderEgressError
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_run_capabilities import admission, bundle, dispatch, proposal, queue, quote  # noqa: F401


def paused_with_read(bundle):
    parent = queue(bundle, bundle["grants"])
    sent = []

    def interrupted(_url, _key, payload, **_kwargs):
        sent.append(payload)
        if len(sent) == 1:
            return proposal(bundle)
        stopped = bundle["client"].post(bundle["path"] + "/run/pause")
        assert stopped.status_code == 200, stopped.text
        raise ProviderEgressError("PROVIDER_NOT_SENT", outcome_unknown=False)

    dispatch(bundle, parent, interrupted)
    assert len(sent) == 2
    with bundle["factory"]() as session:
        assert session.get(ModelRunRow, parent).state == "paused"
    return parent


def test_resume_quote_cannot_be_used_for_another_turn_or_workspace(bundle):
    client, path, grants = bundle["client"], bundle["path"], bundle["grants"]
    parent = paused_with_read(bundle)
    body = admission(bundle, grants)
    _, other_turns, other_turn, _ = prepared_turn(client, bundle["wid"], bundle["agent"])
    response = client.post(f"{other_turns}/{other_turn['id']}/start", json=body)
    assert response.status_code == 409, response.text
    created_workspace = client.post("/api/workspaces", json={"name": "Separate tenant", "blueprint_id": "blank"})
    assert created_workspace.status_code == 201, created_workspace.text
    across = path.replace(bundle["wid"], created_workspace.json()["id"])
    denied = client.post(across + "/start", json=body)
    assert denied.status_code == 404, denied.text

    with bundle["factory"]() as session:
        assert session.query(ModelRunRow).filter_by(resume_from_run_id=parent).count() == 0



def test_paused_before_first_send_resumes_once_and_stays_with_its_turn(bundle):
    client, path, grants = bundle["client"], bundle["path"], bundle["grants"]
    parent = queue(bundle, grants)
    paused = client.post(path + "/run/pause")
    assert paused.status_code == 200, paused.text
    body = admission(bundle, grants)
    _, other_turns, other_turn, _ = prepared_turn(client, bundle["wid"], bundle["agent"])
    response = client.post(f"{other_turns}/{other_turn['id']}/start", json=body)
    assert response.status_code == 409, response.text
    created_workspace = client.post("/api/workspaces", json={"name": "Separate tenant", "blueprint_id": "blank"})
    assert created_workspace.status_code == 201, created_workspace.text
    across = path.replace(bundle["wid"], created_workspace.json()["id"])
    denied = client.post(across + "/start", json=body)
    assert denied.status_code == 404, denied.text

    child = queue(bundle, grants)
    assert child != parent
    assert client.post(path + "/start", json=body).json()["run_id"] == child
    calls = []

    def send(_url, _key, payload, **_kwargs):
        calls.append(payload)
        assert any("No provider call was sent before the pause" in item["content"] for item in payload["messages"])
        return answer(bundle["model"])

    assert dispatch(bundle, parent, send).state == "not_claimed"
    assert dispatch(bundle, child, send).state == "completed"
    assert len(calls) == 1


@pytest.mark.parametrize("damage", ["parent-call-manifest", "checkpoint-digest", "other-turn-parent"])
def test_worker_withholds_continuation_when_committed_boundary_is_invalid(bundle, damage):
    parent = paused_with_read(bundle)
    child = queue(bundle, bundle["grants"])
    foreign_parent = None
    if damage == "other-turn-parent":
        conv, turns, turn, _ = prepared_turn(bundle["client"], bundle["wid"], bundle["agent"])
        readiness = f"/api/workspaces/{bundle['wid']}/conversations/{conv['id']}/readiness"
        grants = tuple(bundle["issue"](key) for key in ("knowledge.search", "knowledge.artifact_excerpt"))
        unrelated = {**bundle, "grants": grants, "turn": turn["id"], "readiness": readiness,
                     "path": f"{turns}/{turn['id']}"}
        foreign_parent = paused_with_read(unrelated)

    # This fixture writes corrupted storage using the disposable schema owner.
    # Actual dispatch below is still performed under the restricted model role.
    owner = os.getenv("AGENTIC_COMPANY_TEST_QA_OWNER_URL")
    if os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL"):
        assert owner
    engine = create_engine(owner) if owner else bundle["factory"].kw["bind"]
    try:
        with Session(engine) as session, session.begin():
            if damage == "parent-call-manifest":
                session.get(ModelRunCallRow, (parent, 1)).context_manifest_sha256 = "0" * 64
            elif damage == "checkpoint-digest":
                session.get(ModelRunRow, child).resume_checkpoint_sha256 = "0" * 64
            else:
                session.get(ModelRunRow, child).resume_from_run_id = foreign_parent
    finally:
        if owner:
            engine.dispose()

    def unexpected_send(*_args, **_kwargs):
        pytest.fail("A changed checkpoint must not reach transport")

    outcome = dispatch(bundle, child, unexpected_send)
    assert outcome.state == "blocked" and outcome.reason == "RESUME_REVIEW_REQUIRED", outcome
    assert dispatch(bundle, child, unexpected_send).state == "not_claimed"
    with bundle["factory"]() as session:
        assert session.get(ModelRunCallRow, (child, 1)) is None
        assert session.get(ModelRunRow, parent).state == "paused"
        assert session.get(ModelBudgetRow, bundle["wid"]).reserved_microusd == 0


def test_price_change_after_pause_cannot_increase_reserved_allowance(bundle):
    parent = paused_with_read(bundle)
    client, wid = bundle["client"], bundle["wid"]
    previous = admission(bundle, bundle["grants"])
    connections = f"/api/workspaces/{wid}/model-connections"
    provider = client.get(connections).json()[0]["id"]
    changed = client.put(f"{connections}/{provider}/models/{bundle['model_record']}/pricing", json={
        "expected_revision": 1, "expected_connection_version": 1, "expected_model_version": 1,
        "input_microusd_per_million": 2_000, "output_microusd_per_million": 2_000,
    })
    assert changed.status_code == 200, changed.text
    assert client.post(bundle["path"] + "/start", json=previous).status_code == 409
    ready = quote(bundle, bundle["grants"]).json()
    if ready["ready"]:
        refreshed = admission(bundle, bundle["grants"])
        rejected = client.post(bundle["path"] + "/start", json=refreshed)
        assert rejected.status_code == 409, rejected.text
    with bundle["factory"]() as session:
        assert session.query(ModelRunRow).filter_by(resume_from_run_id=parent).count() == 0
        assert session.get(ModelBudgetRow, wid).reserved_microusd == 0


def test_worker_reports_changed_checkpoint_as_requiring_review(bundle, monkeypatch):
    parent = paused_with_read(bundle)
    child = queue(bundle, bundle["grants"])
    worker_engine = bundle["factory"].kw["bind"]
    fixture_owner = os.getenv("AGENTIC_COMPANY_TEST_QA_OWNER_URL")
    if os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL"):
        assert fixture_owner
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_model_worker")
    engine = create_engine(fixture_owner) if fixture_owner else worker_engine
    try:
        with Session(engine) as session, session.begin():
            session.get(ModelRunRow, child).resume_checkpoint_sha256 = "0" * 64
    finally:
        if fixture_owner:
            engine.dispose()

    def unexpected_send(*_args, **_kwargs):
        pytest.fail("A changed checkpoint must not reach transport")

    worker = ChatModelWorker(worker_engine.url.render_as_string(hide_password=False),
                             ConversationAuthoritySettings("local"), send=unexpected_send)
    try:
        assert worker.run_once()
        assert not worker.run_once()
    finally:
        worker.engine.dispose()

    view = bundle["client"].get(bundle["path"] + "/run").json()
    with bundle["factory"]() as session:
        assert session.get(ModelRunRow, parent).state == "paused"
        assert session.get(ModelRunRow, child).state == "cancelled"
        assert session.get(ModelRunCallRow, (child, 1)) is None
        assert session.get(ModelBudgetRow, bundle["wid"]).reserved_microusd == 0
    assert view["blocked_reason"] == "RESUME_REVIEW_REQUIRED", view["blocked_reason"]
