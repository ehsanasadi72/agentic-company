"""Run the staging catalog tool through admission, dispatch and inspection."""
import hashlib
import json
import os
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
import pytest

from agentic_company import woo_catalog
from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ModelRunRow
from agentic_company.main import create_app
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow
from test_chat_dispatch import result
from test_chat_transcript import add_message_turn
from test_model_connections import master_key  # noqa: F401
from test_project_execution import enroll, start, thread
from test_provider_results import tool_response
from test_run_references import configured
from test_store_sites import create_environment, create_site, credentials
from test_tool_grants import grant_body


@pytest.mark.parametrize("scenario", ["simple", "variable", "missing", "revoke_before_dispatch",
    "revoke_during_read", "unlink_during_read", "TIMEOUT", "HTTP_REDIRECT"])
def test_staging_catalog_agent_run(tmp_path, master_key, monkeypatch, scenario):
    api_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    model_url = os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")
    url = api_url or f"sqlite:///{tmp_path / 'agent-catalog.db'}"
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    monkeypatch.delenv("AGENTIC_COMPANY_WOO_AGENT_SECRETS_DIR", raising=False)
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        project, _ = enroll(client, root, "Approved catalog")
        other_project, _ = enroll(client, root, "Other catalog")
        site = create_site(client, root)
        env = create_environment(client, site)
        production = create_environment(client, site, kind="production", origin="https://production.example.com", slug="live")
        site_id, env_id = site.rsplit("/", 1)[1], env.rsplit("/", 1)[1]
        link = f"{root}/projects/{project}/sites/{site_id}"
        assert client.put(link).status_code == 200
        assert client.put(f"{root}/projects/{other_project}/sites/{site_id}").status_code == 200
        auth_file = credentials(root, env, monkeypatch, tmp_path)
        target = {"project_id": project, "project_version": 1, "site_id": site_id, "site_version": 1,
                  "environment_id": env_id, "environment_version": 1}
        grants = f"{root}/organization/agents/{agent}/tool-grants"
        body = {**grant_body(calls=1), "tool_key": "woocommerce.catalog_read"}
        assert client.post(grants, json=body).status_code == 422
        for invalid in (target | {"environment_id": production.rsplit("/", 1)[1]},
                        target | {"environment_version": 2}):
            assert client.post(grants, json={**body, "catalog_target": invalid}).status_code == 409
        grant = client.post(grants, json={**body, "catalog_target": target})
        assert grant.status_code == 201, grant.text
        gid = grant.json()["id"]
        path, tid, cid = thread(client, root, agent, project)
        assert client.get(path + "/readiness", params={"tool_grant_id": gid}).json()["project_blocker"] == (
            "PROJECT_CATALOG_CREDENTIAL_UNAVAILABLE")
        monkeypatch.setenv("AGENTIC_COMPANY_WOO_AGENT_SECRETS_DIR", str(tmp_path))
        for out_of_scope in (other_project, None):
            outside, _, _ = thread(client, root, agent, out_of_scope)
            assert client.get(outside + "/readiness", params={"tool_grant_id": gid}).json()["project_blocker"] == (
                "PROJECT_TOOL_SCOPE_DENIED")
        queued, _ = start(client, path, tid, gid)
        assert queued.status_code == 202, queued.text
        run_id = queued.json()["run_id"]
        if scenario == "revoke_before_dispatch":
            auth_file.unlink()

        product = {"id": 21, "name": "Sample", "sku": "SKU-7", "type": "simple", "status": "publish"}
        if scenario == "variable":
            product.update(type="variable", variations=list(range(30, 45)))
        requests = []
        sends = []

        def transport(host, path, method, request_body, headers, *_args):
            assert host == "staging.example.com" and method == "GET" and request_body is None
            assert headers["Authorization"].startswith("Basic ")
            uri = urlsplit(path)
            requests.append(uri.path)
            if scenario == "TIMEOUT":
                raise ProviderEgressError("CATALOG_TIMEOUT")
            if scenario == "HTTP_REDIRECT":
                raise ProviderEgressError("REDIRECT_DENIED", http_status=302)
            if scenario == "revoke_during_read":
                auth_file.unlink()
            if scenario == "unlink_during_read":
                assert client.delete(link).status_code == 204
            if uri.path.endswith("/variations"):
                values = [{"id": item, "sku": f"variant-{item}", "status": "publish"} for item in product["variations"]]
            else:
                assert parse_qs(uri.query)["sku"] == ["SKU-7"]
                values = [] if scenario == "missing" else [product]
            return json.dumps(values).encode(), "application/json"

        def send(_url, _key, payload, **_kwargs):
            sends.append(payload["tool_choice"])
            if payload["tool_choice"] == "auto":
                name = "woocommerce_catalog_read"
                assert payload["tools"][0]["function"]["parameters"]["required"] == ["sku"]
                proposal = tool_response()
                proposal["model"] = model["model_id"]
                proposal["choices"][0]["message"]["tool_calls"][0]["function"].update(
                    name=name, arguments='{"sku":"SKU-7"}')
                return proposal
            read = json.loads(payload["messages"][-1]["content"])["catalog"]
            assert read["target"] == target and read["sku"] == "SKU-7"
            assert "authorization" not in json.dumps(read).lower()
            assert (read["status"], read["variation_count"], len(read["variations"]), read["variations_truncated"]) == {
                "simple": ("found", 0, 0, False),
                "variable": ("found", 15, 10, True),
                "missing": ("not_found", 0, 0, False),
            }[scenario]
            return result(model["model_id"])

        monkeypatch.setattr(woo_catalog, "_request_https", transport)
        if model_url:
            monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_model_worker")
        worker = ChatModelWorker(model_url or url, ConversationAuthoritySettings("local"), send=send)
        successful = scenario in {"simple", "variable", "missing"}
        try:
            assert worker.run_once() and not worker.run_once()
            assert sends == (["auto", "none"] if successful else [] if scenario == "revoke_before_dispatch" else ["auto"])
            assert len(requests) == (2 if scenario == "variable" else 0 if scenario == "revoke_before_dispatch" else 1)
            with worker.factory() as session:
                run = session.get(ModelRunRow, run_id)
                assert run.state == ("cancelled" if scenario == "revoke_before_dispatch" else "completed")
                assert session.get(ToolGrantRow, gid).used_calls == int(successful)
                receipts = session.query(ToolInvocationRow).filter_by(run_id=run_id).all()
                assert len(receipts) == int(successful)
                if successful:
                    assert hashlib.sha256(receipts[0].result_json.encode()).hexdigest() == receipts[0].result_sha256
            if successful:
                inspection = client.get(path + f"/turns/{tid}/run").json()
                view = inspection["tool_calls"][0]["source_ref"]
                assert (view["kind"], view["sku"], view["environment_id"]) == ("catalog", "SKU-7", env_id)
                auth_file.unlink()
                _, followup, _ = add_message_turn(client, wid, cid, "Do you remember the SKU?")
                readiness = client.get(path + "/readiness", params={"turn_id": followup["id"]}).json()
                assert readiness["omitted_prior_replies"] == 1
        finally:
            worker.engine.dispose()
