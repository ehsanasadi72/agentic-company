"""Selected-reference replies retain paid usage and label their citation evidence."""
import json
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.grounded_response import parse_grounded_response
from agentic_company.main import create_app
from agentic_company.db import ModelBudgetRow
from agentic_company.migration_check import verify_schema
from test_chat_dispatch import result
from test_chat_execution_path import start_body
from test_conversation_task_origin import task_body
from test_knowledge_sources import source
from test_memory_records import memory
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_run_references import configured, selection


def test_parser_maps_only_selected_numbers_and_rejects_invalid_claims():
    preview = {"items": [{"kind": "knowledge_quote", "source_id": str(uuid4()),
        "title": "Manual", "revision": 2, "content_sha256": "a" * 64,
        "start": 3, "end": 8, "text": "fact"},
        {"kind": "memory_note", "record_id": str(uuid4()), "revision": 1,
         "content_sha256": "b" * 64, "confidence_basis": "self_reported", "text": "note"}]}
    cited = parse_grounded_response(json.dumps({"state": "answered", "answer": "A fact.",
        "citations": [1, 2]}), preview)
    assert cited.state == "cited" and cited.text == "A fact."
    assert [item["kind"] for item in json.loads(cited.evidence_json)] == ["knowledge_quote", "memory_note"]
    no_answer = parse_grounded_response('{"state":"no_answer","answer":"","citations":[]}', preview)
    assert no_answer.state == "no_answer" and json.loads(no_answer.evidence_json) == []
    for raw in ('{"state":"answered","answer":"guess","citations":[3]}',
                '{"state":"answered","answer":"guess","citations":[true]}',
                '{"state":"answered","answer":"guess","citations":[]}',
                '{"state":"no_answer","answer":"guess","citations":[]}',
                '{"state":"answered","answer":"guess","citations":[1,1]}',
                'A claim without citations'):
        assert parse_grounded_response(raw, preview).state == "unverified"


def _run(tmp_path, master_key, response_text, expected_state, *, include_conflicting_source=False):
    url = f"sqlite:///{tmp_path / (str(uuid4()) + '.db')}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        source_id, _, claims = selection(client, wid)
        if include_conflicting_source:
            conflict = client.post(f"/api/workspaces/{wid}/knowledge/sources",
                json=source(content="The warehouse is closed", visibility="workspace")).json()
            hit = client.get(f"/api/workspaces/{wid}/knowledge/search", params={"q": "closed"}).json()["items"][0]
            assert hit["source_id"] == conflict["id"]
            claims["knowledge"].append({key: hit[key] for key in claims["knowledge"][0]})
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        started = client.post(f"{turns}/{turn['id']}/start", json={**start_body(readiness),
            "selected_references": claims, "confirm_reference_send": True})
        assert started.status_code == 202, started.text
        def send(*args, **kwargs):
            payload = result(model["model_id"], input_tokens=200, output_tokens=20)
            payload["choices"][0]["message"]["content"] = response_text
            return payload

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once()
            latest = client.get(turns).json()["items"][0]
            assert latest["state"] == "completed" and latest["grounding_state"] == expected_state
            assert not worker.run_once()
            with worker.factory() as session:
                budget = session.get(ModelBudgetRow, wid)
                assert budget.reserved_microusd == 0 and budget.spent_microusd > 0
            if expected_state == "cited":
                assert latest["response_text"] == "The warehouse is open."
                assert latest["response_evidence"][0]["source_id"] == source_id
                assert latest["response_evidence"][0]["start"] == claims["knowledge"][0]["start"]
                assert "quote" not in latest["response_evidence"][0]
            elif expected_state == "conflicting_sources":
                assert {item["source_id"] for item in latest["response_evidence"]} == {source_id, conflict["id"]}
            else:
                assert latest["response_evidence"] == []
            expected_origin_status = 201 if expected_state == "cited" else 409
            assert client.post(f"{turns}/{turn['id']}/task", json=task_body()).status_code == expected_origin_status
            assert client.post(f"/api/workspaces/{wid}/memory",
                json=memory("Reviewed fact", source_turn_id=turn["id"])).status_code == expected_origin_status
            return latest
        finally:
            worker.engine.dispose()


def test_cited_answer_is_structured_and_settled(tmp_path, master_key):
    _run(tmp_path, master_key, json.dumps({"state": "answered",
        "answer": "The warehouse is open.", "citations": [1]}), "cited")


def test_no_answer_is_explicit_and_settled(tmp_path, master_key):
    latest = _run(tmp_path, master_key, '{"state":"no_answer","answer":"","citations":[]}', "no_answer")
    assert latest["response_text"] == "The selected references do not answer this question."


def test_conflicting_sources_are_settled_and_left_for_review(tmp_path, master_key):
    latest = _run(tmp_path, master_key, json.dumps({"state": "conflicting_sources",
        "answer": "One source says open and the other says closed.", "citations": [1, 2]}),
        "conflicting_sources", include_conflicting_source=True)
    assert latest["response_text"] == "One source says open and the other says closed."


def test_conflict_cannot_be_supported_by_one_source_and_a_memory(tmp_path, master_key):
    _run(tmp_path, master_key, json.dumps({"state": "conflicting_sources",
        "answer": "The sources disagree.", "citations": [1, 2]}), "unverified")


def test_unverified_format_is_visible_but_cannot_be_used_as_verified_origin(tmp_path, master_key):
    latest = _run(tmp_path, master_key, '{"state":"answered","answer":"Unsupported","citations":[9]}', "unverified")
    assert "Unsupported" in latest["response_text"]


def test_revocation_during_paid_call_downgrades_citation_and_settles_once(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'revoked-after-send.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        source_id, _, claims = selection(client, wid)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        readiness = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        started = client.post(f"{turns}/{turn['id']}/start", json={**start_body(readiness),
            "selected_references": claims, "confirm_reference_send": True})
        assert started.status_code == 202
        sends = []

        def send(*args, **kwargs):
            sends.append(1)
            assert client.delete(f"/api/workspaces/{wid}/knowledge/sources/{source_id}",
                params={"expected_version": 1}).status_code == 204
            payload = result(model["model_id"], input_tokens=200, output_tokens=20)
            payload["choices"][0]["message"]["content"] = json.dumps({
                "state": "answered", "answer": "The warehouse is open.", "citations": [1]})
            return payload

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() and sends == [1]
            latest = client.get(turns).json()["items"][0]
            assert latest["state"] == "completed" and latest["grounding_state"] == "unverified"
            assert latest["blocked_reason"] == "REFERENCE_INVALID"
            assert latest["response_available"] is False and latest["response_text"] is None
            assert latest["response_evidence"] == []
            assert client.post(f"{turns}/{turn['id']}/task", json=task_body()).status_code == 409
            with worker.factory() as session:
                budget = session.get(ModelBudgetRow, wid)
                assert budget.reserved_microusd == 0 and budget.spent_microusd > 0
            assert not worker.run_once() and sends == [1]
        finally:
            worker.engine.dispose()


def test_grounding_migration_round_trips_without_response_data(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'grounding-migration.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    command.upgrade(config, "run_pinned_references")
    command.upgrade(config, "head")
    engine = create_engine(url)
    verify_schema(engine)
    command.downgrade(config, "run_pinned_references")
    command.upgrade(config, "head")
    verify_schema(engine)
    engine.dispose()
