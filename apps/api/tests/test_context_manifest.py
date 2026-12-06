"""Verify recorded context against the payload delivered to the transport fixture."""
from hashlib import sha256
import json
import os

from fastapi.testclient import TestClient
from sqlalchemy import select

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ModelRunCallRow
from agentic_company.main import create_app
from test_chat_dispatch import result
from test_chat_execution_path import start_body
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_run_references import configured, selection


def canonical_bytes(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def test_context_matches_transport_and_rechecks_source_authority(tmp_path, master_key, monkeypatch):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    model_url = os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")
    url = f"sqlite:///{tmp_path / 'context-manifest.db'}"
    if api_url:
        assert model_url
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    app = create_app(api_url or url)
    with TestClient(app) as client:
        wid, agent, model = configured(client)
        source_id, memory_id, claims = selection(client, wid)
        conversation, turns, turn, _ = prepared_turn(client, wid, agent)
        route = f"{turns}/{turn['id']}"
        quote = client.get(f"/api/workspaces/{wid}/conversations/{conversation['id']}/readiness",
                           params={"turn_id": turn["id"]}).json()
        queued = client.post(route + "/start", json={**start_body(quote), "selected_references": claims,
                                                   "confirm_reference_send": True})
        assert queued.status_code == 202, queued.text
        run_path = route + "/run"
        before = client.get(run_path).json()["context_manifest"]
        assert before["state"] == "current" and before["calls"] == []
        assert [(item["kind"], item["object_id"]) for item in before["items"]] == [
            ("history", conversation["id"]), ("knowledge_quote", source_id), ("memory_note", memory_id),
        ]
        sent = []

        def send(_base, _key, payload, **_kwargs):
            sent.append(payload)
            return result(model["model_id"], input_tokens=200, output_tokens=3)

        if api_url:
            monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_model_worker")
        worker = ChatModelWorker(model_url or url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() and len(sent) == 1
            assert source_id in sent[0]["messages"][-2]["content"]
            assert memory_id in sent[0]["messages"][-2]["content"]
            response = client.get(run_path)
            assert response.status_code == 200 and response.headers["cache-control"] == "no-store"
            manifest = response.json()["context_manifest"]
            [call] = manifest["calls"]
            assert call["availability"] == "current" and call["message_count"] == len(sent[0]["messages"])
            assert call["payload_sha256"] == sha256(canonical_bytes(sent[0])).hexdigest()
            assert call["messages_sha256"] == sha256(canonical_bytes(sent[0]["messages"])).hexdigest()
            assert before["initial_text_messages_sha256"] == call["messages_sha256"]
            assert manifest["initial_text_messages_sha256"] == call["messages_sha256"]
            assert "Warehouse closes at five" not in json.dumps(manifest)
            assert "Explain this briefly" not in json.dumps(manifest)

            with monkeypatch.context() as updated:
                updated.setattr("agentic_company.chat_dispatch.NATIVE_DECISION_SYSTEM_PROMPT",
                                "New system instructions after a deployment.")
                historical = client.get(run_path).json()["context_manifest"]
                assert historical["initial_text_messages_sha256"] == call["messages_sha256"]
                assert historical["calls"] == manifest["calls"]

            if not api_url:
                # Exercise the legacy and inconsistent record formats only in the fixture.
                with app.state.security.factory.begin() as session:
                    row = session.scalar(select(ModelRunCallRow).filter_by(run_id=queued.json()["run_id"]))
                    original_json, original_sha = row.context_manifest_json, row.context_manifest_sha256
                    row.context_manifest_sha256 = "0" * 64
                corrupt = client.get(run_path).json()["context_manifest"]["calls"]
                assert corrupt == [{"sequence": 1, "send_state": "recorded", "availability": "unavailable",
                                    "reason": "CALL_CONTEXT_CHANGED"}]
                with app.state.security.factory.begin() as session:
                    row = session.scalar(select(ModelRunCallRow).filter_by(run_id=queued.json()["run_id"]))
                    row.context_manifest_json, row.context_manifest_sha256 = None, None
                legacy = client.get(run_path).json()["context_manifest"]["calls"]
                assert legacy == [{"sequence": 1, "send_state": "recorded", "availability": "not_recorded"}]
                with app.state.security.factory.begin() as session:
                    row = session.scalar(select(ModelRunCallRow).filter_by(run_id=queued.json()["run_id"]))
                    row.context_manifest_json, row.context_manifest_sha256 = original_json, original_sha
            assert client.delete(f"/api/workspaces/{wid}/knowledge/sources/{source_id}",
                                 params={"expected_version": 1}).status_code == 204
            current = client.get(run_path).json()["context_manifest"]
            assert current["state"] == "partial"
            assert current["exclusions"] == [{"kind": "references", "availability": "unavailable",
                                              "reason": "REFERENCES_CHANGED_OR_UNAVAILABLE"}]
            assert current["calls"][0]["reason"] == "CONTEXT_SCOPE_CHANGED"
            assert "payload_sha256" not in current["calls"][0]
            assert source_id not in json.dumps(current)
            assert len(sent) == 1
        finally:
            worker.engine.dispose()
