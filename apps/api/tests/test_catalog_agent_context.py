"""Verify that a reviewed Staging catalog snapshot can reach only its own Project Agent."""
import json
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company import woo_catalog
from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.main import create_app
from test_chat_dispatch import result
from test_knowledge_sources import source
from test_model_connections import master_key  # noqa: F401
from test_project_execution import enroll, start, thread
from test_provider_results import tool_response
from test_run_references import configured
from test_store_sites import create_environment, create_site, credentials
from test_tool_grants import grant_body


def test_catalog_snapshots_in_project_agent_context(tmp_path, master_key, monkeypatch):
    url = f"sqlite:///{tmp_path / 'catalog-agent.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        project, _ = enroll(client, root, "Staging catalog")
        other_project, _ = enroll(client, root, "Other catalog")
        site = create_site(client, root)
        environment = create_environment(client, site)
        credentials(root, environment, monkeypatch, tmp_path)
        site_id, environment_id = site.rsplit("/", 1)[-1], environment.rsplit("/", 1)[-1]
        link = f"{root}/projects/{project}/sites/{site_id}"
        assert client.put(link).status_code == 200
        catalog = f"{link}/environments/{environment_id}/catalog"
        variants = [{"id": 11, "sku": "VARIABLE-A", "status": "publish"}]
        products = {
            "SIMPLE": {"id": 1, "name": "Simple", "type": "simple", "sku": "SIMPLE", "status": "publish"},
            "VARIABLE": {"id": 2, "name": "Variable", "type": "variable", "sku": "VARIABLE",
                         "status": "publish", "variations": [11]},
        }
        catalog_reads = []

        def fetch(host, path, method, body, _headers, *_bounds):
            assert host == "staging.example.com" and method == "GET" and body is None
            details = urlsplit(path)
            catalog_reads.append(details.path)
            if details.path == "/wp-json/wc/v3/products/2/variations":
                return json.dumps(variants).encode(), "application/json"
            assert details.path == "/wp-json/wc/v3/products"
            product = products.get(parse_qs(details.query)["sku"][0])
            return json.dumps([product] if product else []).encode(), "application/json"

        monkeypatch.setattr(woo_catalog, "_request_https", fetch)
        snapshot_ids = []
        digests = []
        cases = (("SIMPLE", "found", 0), ("VARIABLE", "found", 1), ("MISSING", "not_found", 0))
        for sku, status, count in cases:
            observed = client.post(catalog, json={"sku": sku, "expected_project_version": 1,
                "expected_environment_version": 1})
            assert observed.status_code == 200, observed.text
            report = observed.json()
            assert (report["project_id"], report["site_id"], report["environment_id"]) == (project, site_id, environment_id)
            assert (report["sku"], report["status"], report["variation_count"]) == (sku, status, count)
            digests.append(report["sha256"])
            text = f"Catalog evidence for {sku}.\nReceipt {report['sha256']}\n{json.dumps(report, sort_keys=True)}"
            saved = client.post(root + "/knowledge/sources", json=source(f"Reviewed {sku}", text, "workspace"))
            assert saved.status_code == 201, saved.text
            snapshot_ids.append(saved.json()["id"])

        issued = client.post(f"{root}/organization/agents/{agent}/tool-grants", json={**grant_body(calls=len(cases)),
            "knowledge_scope": {"source_ids": snapshot_ids, "project_id": project}})
        assert issued.status_code == 201, issued.text
        gid = issued.json()["id"]
        other, _, _ = thread(client, root, agent, other_project)
        assert not client.get(other + "/readiness", params={"tool_grant_id": gid}).json()["ready"]
        received = []

        def send(_url, _key, payload, **_kwargs):
            index = len(received)
            if payload["messages"][-1]["role"] != "tool":
                proposal = tool_response()
                proposal["model"] = model["model_id"]
                proposal["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = json.dumps({
                    "query": f"Catalog evidence for {cases[index][0]}", "limit": 3})
                return proposal
            data = json.loads(payload["messages"][-1]["content"])
            assert [hit["source_id"] for hit in data["hits"]] == [snapshot_ids[index]]
            assert digests[index] in data["context"]["quote"]
            received.append(data["context"]["source_id"])
            return result(model["model_id"])

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            for _case in cases:
                path, turn, _ = thread(client, root, agent, project)
                response, _ = start(client, path, turn, gid)
                assert response.status_code == 202, response.text
                assert worker.run_once()
            assert received == snapshot_ids
            assert len(catalog_reads) == 4
        finally:
            worker.engine.dispose()
