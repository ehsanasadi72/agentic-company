"""Verify the exported Research Brief against the real conversation and Knowledge APIs."""
import hashlib
import json

from fastapi.testclient import TestClient

from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.main import create_app
from test_chat_dispatch import result
from test_chat_execution_path import start_body
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import prepared_turn
from test_run_references import configured, selection


def test_research_export_quotes_only_the_recorded_source_and_rechecks_revocation(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'research-brief.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        source_id, _, claims = selection(client, wid)
        conv, turns, turn, _ = prepared_turn(client, wid, agent)
        prefix = f"{turns}/{turn['id']}"
        quote = client.get(f"/api/workspaces/{wid}/conversations/{conv['id']}/readiness").json()
        started = client.post(prefix + "/start", json={**start_body(quote),
            "selected_references": {"knowledge": claims["knowledge"]}, "confirm_reference_send": True})
        assert started.is_success, started.text
        endpoint = prefix + "/research-brief"
        assert client.get(endpoint).status_code == 409

        def send(*args, **kwargs):
            reply = result(model["model_id"])
            reply["choices"][0]["message"]["content"] = json.dumps({
                "state": "answered", "answer": "The selected passage reports that the warehouse is open.",
                "citations": [1]})
            return reply

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once()
            exported = client.get(endpoint)
            assert exported.status_code == 200, exported.text
            assert exported.headers["Cache-Control"] == "no-store"
            report = exported.json()
            assert report["filename"].endswith(".md")
            assert report["sha256"] == hashlib.sha256(report["markdown"].encode()).hexdigest()
            assert "## Question\n\nExplain this briefly" in report["markdown"]
            assert f"> {claims['knowledge'][0]['quote']}" in report["markdown"]
            assert source_id in report["markdown"]
            assert "Warehouse closes at five" not in report["markdown"]
            assert client.get(endpoint.replace(wid, conv["id"])).status_code == 404
            assert client.delete(f"/api/workspaces/{wid}/knowledge/sources/{source_id}",
                params={"expected_version": 1}).status_code == 204
            revoked = client.get(endpoint)
            assert revoked.status_code == 409 and "The warehouse is open" not in revoked.text
        finally:
            worker.engine.dispose()
