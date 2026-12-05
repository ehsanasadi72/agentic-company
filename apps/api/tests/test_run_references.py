"""Explicitly selected references are pinned, rechecked and never replayed."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

import agentic_company.chat_dispatch as chat_dispatch
import agentic_company.context_preview as context_preview
from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ModelBudgetRow, ModelRunRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.migration_check import verify_schema
from agentic_company.run_events import ModelRunStateEventRow
from test_chat_dispatch import result
from test_chat_execution_path import start_body
from test_chat_transcript import add_message_turn
from test_knowledge_sources import source
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_model_runs import setup


def configured(client):
    wid, agent, _, provider, model = setup(client)
    base = f"/api/workspaces/{wid}/model-connections/{provider['id']}/models/{model['id']}"
    assert client.put(base + "/pricing", json={"expected_revision": 0,
        "expected_connection_version": 1, "expected_model_version": 1,
        "input_microusd_per_million": 1000,
        "output_microusd_per_million": 1000}).status_code == 200
    assert client.put(base + "/capacity", json={"expected_revision": 0,
        "expected_connection_version": 1, "expected_model_version": 1,
        "context_tokens": 8192, "output_tokens": 128,
        "source_kind": "operator_contract"}).status_code == 200
    return wid, agent, model


def selection(client, wid):
    source_id = client.post(f"/api/workspaces/{wid}/knowledge/sources",
        json=source(content="The warehouse is open", visibility="workspace")).json()["id"]
    hit = client.get(f"/api/workspaces/{wid}/knowledge/search",
        params={"q": "warehouse"}).json()["items"][0]
    memory = client.post(f"/api/workspaces/{wid}/memory", json={
        "request_id": str(uuid4()), "kind": "fact", "content": "Warehouse closes at five"}).json()
    claims = {"knowledge": [{key: hit[key] for key in
        ("source_id", "revision", "content_sha256", "start", "end", "quote")}],
        "memory": [{"record_id": memory["id"], "revision": memory["revision"],
                    "content_sha256": memory["content_sha256"]}]}
    return source_id, memory["id"], claims


def test_selected_references_reach_one_synthetic_dispatch_only_after_confirmation(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'selected.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        source_id, memory_id, claims = selection(client, wid)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        route = f"{turns}/{turn['id']}/start"
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        body = {**start_body(readiness), "selected_references": claims,
                "confirm_reference_send": True}
        assert client.post(route, json={**body, "confirm_reference_send": False}).status_code == 422
        assert client.post(route, json={**body, "confirm_reference_send": True,
            "selected_references": None}).status_code == 422
        started = client.post(route, json=body)
        assert started.status_code == 202, started.text
        run_id = started.json()["run_id"]
        assert client.post(route, json=body).json()["run_id"] == run_id
        assert client.post(route, json=start_body(readiness)).status_code == 409
        assert client.post(route, json={**body, "selected_references": {"knowledge": claims["knowledge"]}}).status_code == 409
        engine, factory = make_session_factory(url)
        with factory() as session:
            run = session.get(ModelRunRow, run_id)
            assert run.reference_claims_json and run.reference_preview_sha256
            assert "Warehouse closes at five" not in run.reference_claims_json
            assert "Warehouse closes at five" not in run.config_snapshot_json
        engine.dispose()
        sent = []

        def send(_base_url, _key, payload, *, timeout_seconds):
            sent.append(payload)
            assert timeout_seconds == 60
            assert payload["messages"][-1] == {"role": "user", "content": "Explain this briefly"}
            evidence = payload["messages"][-2]["content"]
            assert source_id in evidence and memory_id in evidence
            assert "warehouse" in evidence and "Warehouse closes at five" in evidence
            assert payload["messages"][-3]["role"] == "system"
            return result(model["model_id"], input_tokens=200, output_tokens=3)

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() and len(sent) == 1
            assert client.get(turns).json()["items"][0]["state"] == "completed"
            assert not worker.run_once() and len(sent) == 1
            with worker.factory() as session:
                assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        finally:
            worker.engine.dispose()


@pytest.mark.parametrize("memory_change, postgres", [
    ("forgotten", False), ("revised", False), ("expired", False), ("after_claim", False),
    pytest.param("after_claim", True, marks=pytest.mark.skipif(
        not (os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL") and os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")),
        reason="Disposable API and model PostgreSQL role URLs are required")),
])
def test_stale_memory_replies_and_their_descendants_are_not_resent(tmp_path, master_key,
                                                                   monkeypatch, memory_change, postgres):
    url = f"sqlite:///{tmp_path / 'memory-history.db'}"
    model_url = url
    if postgres:
        url = os.environ["AGENTIC_COMPANY_TEST_DB_API_URL"]
        model_url = os.environ["AGENTIC_COMPANY_TEST_DB_MODEL_URL"]
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        memory_route = f"/api/workspaces/{wid}/memory"
        expiry = datetime.now(timezone.utc) + timedelta(days=1)
        note = client.post(memory_route, json={"request_id": str(uuid4()), "kind": "fact",
            "content": "Warehouse closes at five", "expires_at": expiry.isoformat()}).json()
        record = memory_route + "/" + note["id"]
        claim = {"record_id": note["id"], "revision": note["revision"],
                 "content_sha256": note["content_sha256"]}
        conv, turns, first, _ = prepared_turn(client, wid, agent)
        readiness = f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness"

        def queue(turn, **selection):
            preview = client.get(readiness, params={"turn_id": turn["id"]}).json()
            assert preview["history_state"] == "available"
            body = {**start_body(preview), "expected_context_sha256": preview["context_sha256"], **selection}
            response = client.post(f"{turns}/{turn['id']}/start", json=body)
            assert response.status_code == 202, response.text
            return response.json()["run_id"]

        sent = []
        first_answer = "Warehouse closes at five"
        derived_answer = "Plan around the five o'clock closing"
        clean_answer = "Please confirm the current closing time"

        def send(_base, _key, payload, **_kwargs):
            sent.append(payload["messages"])
            reply = result(model["model_id"])
            reply["choices"][0]["message"]["content"] = {
                1: json.dumps({"state": "answered", "answer": first_answer, "citations": [1]}),
                2: derived_answer, 3: clean_answer, 4: "Ask the warehouse directly",
            }[len(sent)]
            return reply

        def forget():
            assert client.delete(record, params={"expected_version": 1}).status_code == 204

        if postgres:
            monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_model_worker")
        worker = ChatModelWorker(model_url, ConversationAuthoritySettings("local"), send=send)
        try:
            queue(first, selected_references={"memory": [claim]}, confirm_reference_send=True)
            assert worker.run_once()
            assert first_answer in sent[0][-2]["content"]
            _, second, _ = add_message_turn(client, wid, conv["id"], "What should we plan?")
            queue(second)
            assert worker.run_once()
            assert {item["content"] for item in sent[1] if item["role"] == "assistant"} == {first_answer}
            _, third, _ = add_message_turn(client, wid, conv["id"], "What is still known?")
            original_context = client.get(readiness, params={"turn_id": third["id"]}).json()
            assert original_context["omitted_prior_replies"] == 0

            if memory_change == "forgotten":
                forget()
            elif memory_change == "revised":
                response = client.post(record + "/revisions", json={"request_id": str(uuid4()),
                    "expected_version": 1, "content": "Warehouse closes at six"})
                assert response.status_code == 201, response.text
            elif memory_change == "expired":
                class AfterExpiry(datetime):
                    @classmethod
                    def now(cls, tz=None):
                        return expiry + timedelta(seconds=1)
                monkeypatch.setattr(context_preview, "datetime", AfterExpiry)
            else:
                run_id = queue(third)
                original = chat_dispatch.claim_linked_chat_dispatch

                def track_claim(session, *args):
                    claim_result = original(session, *args)
                    session.info["forget_history_after_claim"] = claim_result[0]
                    return claim_result

                def after_commit(session):
                    if session.info.pop("forget_history_after_claim", False):
                        forget()

                with worker.factory() as session:
                    spent = session.get(ModelBudgetRow, wid).spent_microusd
                with monkeypatch.context() as patch:
                    patch.setattr(chat_dispatch, "claim_linked_chat_dispatch", track_claim)
                    event.listen(worker.factory, "after_commit", after_commit)
                    try:
                        assert worker.run_once() and len(sent) == 2
                    finally:
                        event.remove(worker.factory, "after_commit", after_commit)
                with worker.factory() as session:
                    assert session.get(ModelRunRow, run_id).state == "cancelled"
                    budget = session.get(ModelBudgetRow, wid)
                    assert budget.reserved_microusd == 0 and budget.spent_microusd == spent
                _, third, _ = add_message_turn(client, wid, conv["id"], "New follow-up")
            if memory_change != "after_claim":
                with worker.factory() as session:
                    spent = session.get(ModelBudgetRow, wid).spent_microusd
                stale = client.post(f"{turns}/{third['id']}/start", json={**start_body(original_context),
                    "expected_context_sha256": original_context["context_sha256"]})
                assert stale.status_code == 409 and "context changed" in stale.json()["detail"]
                with worker.factory() as session:
                    budget = session.get(ModelBudgetRow, wid)
                    assert budget.reserved_microusd == 0 and budget.spent_microusd == spent
            refreshed = client.get(readiness, params={"turn_id": third["id"]}).json()
            assert refreshed["omitted_prior_replies"] == 2
            assert refreshed["context_sha256"] != original_context["context_sha256"]
            queue(third)
            assert worker.run_once()
            assert len(sent) == 3
            assert sent[2][0]["role"] == "system"
            assert all(item["role"] == "user" for item in sent[2][1:])
            _, fourth, _ = add_message_turn(client, wid, conv["id"], "What should I do next?")
            queue(fourth)
            assert worker.run_once()
            assert [item["content"] for item in sent[3] if item["role"] == "assistant"] == [clean_answer]
            replies = {turn["id"]: turn["response_text"] for turn in client.get(turns).json()["items"]}
            assert replies[first["id"]] == first_answer
            assert replies[second["id"]] == derived_answer
            assert len(sent) == 4 and not worker.run_once()
        finally:
            worker.engine.dispose()


def test_revoked_reference_blocks_queued_run_without_sending(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'revoked.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _ = configured(client)
        source_id, _, claims = selection(client, wid)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        body = {**start_body(readiness), "selected_references": claims,
                "confirm_reference_send": True}
        started = client.post(f"{turns}/{turn['id']}/start", json=body)
        assert started.status_code == 202, started.text
        assert client.delete(f"/api/workspaces/{wid}/knowledge/sources/{source_id}",
            params={"expected_version": 1}).status_code == 204
        sends = []
        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"),
            send=lambda *args, **kwargs: sends.append(1))
        try:
            assert worker.run_once() and sends == []
            assert client.get(turns).json()["items"][0]["state"] == "blocked"
            with worker.factory() as session:
                assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
                assert session.get(ModelBudgetRow, wid).spent_microusd == 0
            assert not worker.run_once()
        finally:
            worker.engine.dispose()


def test_revocation_after_claim_is_rechecked_before_any_send(tmp_path, master_key, monkeypatch):
    url = f"sqlite:///{tmp_path / 'pre-send.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _ = configured(client)
        source_id, _, claims = selection(client, wid)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        body = {**start_body(readiness), "selected_references": claims,
                "confirm_reference_send": True}
        started = client.post(f"{turns}/{turn['id']}/start", json=body)
        assert started.status_code == 202
        engine, factory = make_session_factory(url)
        original = chat_dispatch.claim_linked_chat_dispatch
        revoked = []

        def mark_claim(session, *args):
            outcome = original(session, *args)
            if outcome[0]:
                session.info["revoke_after_claim"] = True
            return outcome

        def after_commit(session):
            if session.info.pop("revoke_after_claim", False):
                revoked.append(client.delete(f"/api/workspaces/{wid}/knowledge/sources/{source_id}",
                    params={"expected_version": 1}).status_code)

        monkeypatch.setattr(chat_dispatch, "claim_linked_chat_dispatch", mark_claim)
        event.listen(Session, "after_commit", after_commit)
        sends = []
        try:
            outcome = chat_dispatch.dispatch_reserved_chat_run(factory,
                client.app.state.security.settings, wid, started.json()["run_id"],
                send=lambda *args, **kwargs: sends.append(1))
            assert revoked == [204] and sends == []
            assert outcome.state == "blocked" and outcome.reason == "REFERENCE_INVALID"
            assert client.get(turns).json()["items"][0]["blocked_reason"] == "REFERENCE_INVALID"
            with factory() as session:
                assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        finally:
            event.remove(Session, "after_commit", after_commit)
            engine.dispose()


def test_byte_ceiling_rejects_selection_before_reservation(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'ceiling.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        _, _, claims = selection(client, wid)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        # A newer operator limit below the framed request size must fail closed.
        connection = client.get(f"/api/workspaces/{wid}/model-connections").json()[0]
        route = f"/api/workspaces/{wid}/model-connections/{connection['id']}/models/{model['id']}/capacity"
        assert client.put(route, json={"expected_revision": 1,
            "expected_connection_version": 1, "expected_model_version": 1,
            "context_tokens": 600, "output_tokens": 128,
            "source_kind": "operator_contract"}).status_code == 200
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        response = client.post(f"{turns}/{turn['id']}/start", json={**start_body(readiness),
            "selected_references": claims, "confirm_reference_send": True})
        assert response.status_code == 413
        engine, factory = make_session_factory(url)
        with factory() as session:
            assert session.query(ModelRunRow).count() == 0
            assert session.get(ModelBudgetRow, wid).reserved_microusd == 0
        engine.dispose()


def test_other_workspace_reference_cannot_reserve_a_run(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'scope.db'}"
    with TestClient(create_app(url)) as client:
        first, _, _ = configured(client)
        _, _, claims = selection(client, first)
        second, agent, _ = configured(client)
        conv, turns, turn, _ = prepared_turn(client, second, agent)
        readiness = client.get(f"/api/workspaces/{second}/conversations/{conv['id']}/readiness").json()
        response = client.post(f"{turns}/{turn['id']}/start", json={**start_body(readiness),
            "selected_references": claims, "confirm_reference_send": True})
        assert response.status_code == 404
        engine, factory = make_session_factory(url)
        with factory() as session:
            assert session.query(ModelRunRow).filter_by(workspace_id=second).count() == 0
            assert session.get(ModelBudgetRow, second).reserved_microusd == 0
        engine.dispose()


def test_empty_reference_migration_round_trips(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'empty.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "knowledge_chunks_v1")
    command.upgrade(config, "head")
    engine = create_engine(url)
    verify_schema(engine)
    command.downgrade(config, "knowledge_chunks_v1")
    command.upgrade(config, "head")
    verify_schema(engine)
    engine.dispose()


def test_reference_migration_preserves_existing_runs_and_guards_downgrade(tmp_path, monkeypatch, master_key):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    import sqlite3
    database = tmp_path / "migration.db"
    url = f"sqlite:///{database}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "knowledge_chunks_v1")
    command.upgrade(config, "head")
    with TestClient(create_app(url)) as client:
        wid, agent, _ = configured(client)
        _, _, claims = selection(client, wid)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        body = {**start_body(readiness), "selected_references": claims,
                "confirm_reference_send": True}
        assert client.post(f"{turns}/{turn['id']}/start", json=body).status_code == 202
        copy = tmp_path / "migration-second-guard.db"
        with sqlite3.connect(database) as source, sqlite3.connect(copy) as target:
            source.backup(target)
        assert_legacy_and_current_downgrade_guards(
            config, 'model_run_state_events', 'knowledge_chunks_v1', 'Run events',
            current_reason='Refusing to discard recorded configuration provenance')
        copy_url = f"sqlite:///{copy}"
        monkeypatch.setenv("DATABASE_URL", copy_url)
        scoped_engine, factory = make_session_factory(copy_url)
        with factory.begin() as session:
            session.query(ModelRunStateEventRow).delete()
        scoped_engine.dispose()
        assert_legacy_and_current_downgrade_guards(
            config, 'run_pinned_references', 'knowledge_chunks_v1', 'pin selected references',
            current_reason='Refusing to discard recorded configuration provenance')
    create_engine(url).dispose()
