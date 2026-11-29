"""Project admission, reviewed targets and budget accounting through the real queue."""
import os
from uuid import uuid4
import json

from fastapi.testclient import TestClient
import pytest

import agentic_company.chat_dispatch as chat_dispatch
from agentic_company.chat_model_worker import ChatModelWorker
from agentic_company.conversation_context import ConversationAuthoritySettings
from agentic_company.db import ConversationTurnRow, ModelBudgetRow, ModelRunRow, RepositoryCheckoutRow, RepositorySourceRow
from agentic_company.main import create_app
from agentic_company.project_scope_models import ProjectBudgetRow, ProjectRunRow
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.tool_invocation import completed_read_context_is_current
from test_chat_dispatch import result
from test_chat_transcript import add_message_turn
from test_knowledge_sources import source
from test_managed_artifacts import upload
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup
from test_provider_results import tool_response
from test_run_references import configured
from test_tool_grants import grant_body


def enroll(client, root, name, limit=200):
    response = client.post(root + "/projects", json={"request_id":str(uuid4()), "name":name})
    assert response.status_code == 201
    project = response.json()["id"]
    base = f"{root}/projects/{project}/execution"
    assert client.put(base + "/executors/local-operator", json={"enabled":True,"expected_version":0}).status_code == 200
    assert client.put(base + "/budget", json={"limit_microusd":limit,"expected_version":0}).status_code == 200
    return project, base


def checkout_for(factory, workspace_id, marker):
    with factory.begin() as session:
        source = RepositorySourceRow(workspace_id=workspace_id, name="Fixture repository", url=f"https://github.com/demo/{marker}")
        session.add(source)
        session.flush()
        checkout = RepositoryCheckoutRow(workspace_id=workspace_id, source_id=source.id, state="ready",
            revision_sha=marker * 40, stack_json=json.dumps({"method":"static_file_inspection",
              "evidence":{"python":[f"{marker}/pyproject.toml"]},"technologies":["python"],
              "scanned_entries":1,"truncated":False}))
        session.add(checkout)
        session.flush()
        return checkout.id, checkout.revision_sha


def link(client, project_base, checkout, sha, *, version=0, enabled=True):
    return client.put(f"{project_base}/checkouts/{checkout}", json={
        "expected_version":version,"enabled":enabled,"expected_sha":sha})


def thread(client, root, agent, project=None, checkout=None):
    response = client.post(root + "/conversations", json={"request_id":str(uuid4()),"title":"Scoped work",
        "agent_id":agent,"project_id":project,"checkout_id":checkout})
    assert response.status_code == 201, response.text
    conv = response.json()
    path = f"{root}/conversations/{conv['id']}"
    _, turn, _ = add_message_turn(client, root.rsplit("/", 1)[-1], conv["id"], "Describe the reviewed checkout")
    return path, turn["id"], conv["id"]


def start(client, path, tid, grant_id=None, *, body=None):
    tool = {"tool_grant_id":grant_id,"confirm_workspace_read":True} if grant_id else {}
    if body is None:
        ready = client.get(path + "/readiness", params={"tool_grant_id":grant_id} if grant_id else {}).json()
        assert ready["ready"], ready
        body = {"expected_price_revision":ready["price_revision"],"expected_capacity_revision":ready["capacity_revision"],
                "confirm_max_reservation_microusd":ready["max_reservation_microusd"], **tool}
    return client.post(f"{path}/turns/{tid}/start", json=body), body


def test_credit_run_reserves_both_project_and_workspace_credits(tmp_path, master_key, monkeypatch):
    api_url, model_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL"), os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")
    url = api_url or f"sqlite:///{tmp_path / 'project-credits.db'}"
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with TestClient(create_app(url)) as client:
        wid, agent, connections, provider, model = setup(client)
        root = f"/api/workspaces/{wid}"
        project, project_api = enroll(client, root, "Project with credit budget")
        model_route = f"{connections}/{provider['id']}/models/{model['id']}"
        expected = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
        assert client.put(model_route + "/pricing", json={**expected,
            "input_microcredits_per_million": 5_000_000, "output_microcredits_per_million": 30_000_000}).status_code == 200
        assert client.put(model_route + "/capacity", json={**expected,
            "context_tokens": 4000, "output_tokens": 10, "source_kind": "operator_contract"}).status_code == 200
        workspace_budget = connections + "/budget-policy/current"
        project_budget = project_api + "/budget"
        assert client.put(workspace_budget, json={"expected_version": 1, "limit_microcredits": 20_300}).status_code == 200
        path, tid, _ = thread(client, root, agent, project)
        assert client.get(path + "/readiness").json()["project_blocker"] == "PROJECT_BUDGET_NOT_CONFIGURED"
        assert client.put(project_budget, json={"expected_version": 1, "limit_microcredits": 20_300}).status_code == 200
        ready = client.get(path + "/readiness").json()
        assert ready["max_reservation_microcredits"] == 20_300
        started, _ = start(client, path, tid, body={"expected_price_revision": 1, "expected_capacity_revision": 1,
            "confirm_max_reservation_microcredits": 20_300})
        assert started.status_code == 202, started.text
        for route in (workspace_budget, project_budget):
            assert client.get(route, params={"currency": "codex_credit"}).json()["reserved_microcredits"] == 20_300

        if model_url:
            monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_model_worker")
        worker = ChatModelWorker(model_url or url, ConversationAuthoritySettings("local"),
            send=lambda *args, **kwargs: result(model["model_id"]))
        try:
            assert worker.run_once()
            for route in (workspace_budget, project_budget):
                credits = client.get(route, params={"currency": "codex_credit"}).json()
                dollars = client.get(route).json()
                assert credits["spent_microcredits"] == 110 and credits["reserved_microcredits"] == 0
                assert dollars["spent_microusd"] == dollars["reserved_microusd"] == 0
        finally:
            worker.engine.dispose()


def test_two_projects_share_agent_with_distinct_checkout_and_budget(tmp_path, master_key, monkeypatch):
    api_url, model_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL"), os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")
    url = api_url or f"sqlite:///{tmp_path / 'project.db'}"
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    app = create_app(url)
    factory = app.state.security.factory
    with TestClient(app) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        a, a_api = enroll(client, root, "Game")
        b, b_api = enroll(client, root, "Marketplace")
        checkout_a, sha_a = checkout_for(factory, wid, "a")
        checkout_b, sha_b = checkout_for(factory, wid, "b")
        assert link(client, a_api, checkout_a, sha_a).status_code == 200
        assert link(client, b_api, checkout_b, sha_b).status_code == 200
        grants = f"{root}/organization/agents/{agent}/tool-grants"
        def issue(checkout, sha):
            response = client.post(grants, json={"request_id":str(uuid4()),"tool_key":"repository.inspect",
                "max_calls":2,"expires_in_minutes":30,"confirm_workspace_data_to_agent":True,
                "approved_checkout_id":checkout,"expected_checkout_sha":sha})
            assert response.status_code == 201, response.text
            return response.json()["id"]
        ga, gb = issue(checkout_a, sha_a), issue(checkout_b, sha_b)
        denied = client.post(root + "/conversations", json={"request_id":str(uuid4()),"title":"Wrong target",
            "agent_id":agent,"project_id":a,"checkout_id":checkout_b})
        assert denied.status_code == 404
        ap, at, ac = thread(client, root, agent, a, checkout_a)
        bp, bt, bc = thread(client, root, agent, b, checkout_b)
        wp, _, _ = thread(client, root, agent)
        assert client.get(ap + "/readiness",params={"tool_grant_id":gb}).json()["project_blocker"] == "PROJECT_TOOL_SCOPE_DENIED"
        assert client.get(wp + "/readiness",params={"tool_grant_id":gb}).json()["project_blocker"] == "PROJECT_TOOL_SCOPE_DENIED"
        ra, body = start(client, ap, at, ga)
        assert ra.status_code == 202, ra.text
        denied, _ = start(client, bp, bt, body={**body,"tool_grant_id":ga})
        assert denied.status_code == 409
        rb, _ = start(client, bp, bt, gb)
        assert rb.status_code == 202, rb.text
        assert start(client, ap, at, body=body)[0].json()["run_id"] == ra.json()["run_id"]
        with factory() as session:
            amount = body["confirm_max_reservation_microusd"]
            assert session.get(ProjectRunRow, ra.json()["run_id"]).conversation_id == ac
            assert session.get(ProjectRunRow, rb.json()["run_id"]).conversation_id == bc
            assert session.get(ProjectBudgetRow,(wid,a)).reserved_microusd == amount
            assert session.get(ProjectBudgetRow,(wid,b)).reserved_microusd == amount
            assert session.get(ModelBudgetRow,wid).reserved_microusd == 2 * amount
        calls = []

        def send(_url, _secret, payload, **_kwargs):
            calls.append(payload)
            if payload["tool_choice"] == "auto":
                proposal = tool_response()
                proposal["model"] = model["model_id"]
                proposal["choices"][0]["message"]["tool_calls"][0]["function"].update(
                    name="repository_inspect", arguments="{}")
                return proposal
            checkout = json.loads(payload["messages"][-1]["content"])["checkout"]
            expected, unexpected = (checkout_a, checkout_b) if len(calls) == 2 else (checkout_b, checkout_a)
            assert checkout["checkout_id"] == expected
            assert unexpected not in payload["messages"][-1]["content"]
            return result(model["model_id"])

        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_model_worker") if model_url else None
        worker = ChatModelWorker(model_url or url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() and worker.run_once() and not worker.run_once()
            assert len(calls) == 4
        finally:
            worker.engine.dispose()
        a_cost = client.get(a_api + "/budget").json()
        b_cost = client.get(b_api + "/budget").json()
        assert a_cost["spent_microusd"] == b_cost["spent_microusd"] > 0
        assert a_cost["reserved_microusd"] == b_cost["reserved_microusd"] == 0
        with factory() as session:
            assert session.get(ModelBudgetRow,wid).spent_microusd == a_cost["spent_microusd"] + b_cost["spent_microusd"]


@pytest.mark.parametrize("scenario", ["allow", "revoke_grant_in_queue", "revoke_source_in_queue", "revoke_source_after_read"])
def test_project_agent_knowledge_grant_filters_worker_context(tmp_path, master_key, monkeypatch, scenario):
    api_url, model_url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL"), os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL")
    url = api_url or f"sqlite:///{tmp_path / 'project-knowledge.db'}"
    if api_url:
        monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
        monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        project, _ = enroll(client, root, "Approved Project")
        other_project, _ = enroll(client, root, "Other Project")
        knowledge = root + "/knowledge/sources"
        sources = {}
        for name in ("Approved", "Outside grant", "Private"):
            created = client.post(knowledge, json=source(name, f"{name} private catalog entry.",
                "private" if name == "Private" else "workspace"))
            assert created.status_code == 201, created.text
            sources[name] = created.json()["id"]
        grants = f"{root}/organization/agents/{agent}/tool-grants"
        scope = {"source_ids": [sources["Approved"]], "project_id": project}
        body = {**grant_body(calls=1), "knowledge_scope": scope}
        issued = client.post(grants, json=body)
        assert issued.status_code == 201, issued.text
        gid = issued.json()["id"]
        assert issued.json()["scope"]["project_id"] == project
        assert client.post(grants, json=body).json()["id"] == gid
        assert client.post(grants, json={**body, "knowledge_scope": {
            **scope, "source_ids": [sources["Outside grant"]]}}).status_code == 409
        other_wid = client.post("/api/workspaces", json={"name": "Other store", "blueprint_id": "blank"}).json()["id"]
        outside_workspace = client.post(f"/api/workspaces/{other_wid}/knowledge/sources",
            json=source("Foreign", "Foreign private catalog entry.", "workspace"))
        assert outside_workspace.status_code == 201, outside_workspace.text
        for unavailable in [sources["Private"], outside_workspace.json()["id"], str(uuid4())]:
            denied = client.post(grants, json={**grant_body(), "knowledge_scope": {
                **scope, "source_ids": [unavailable]}})
            assert denied.status_code == 404, denied.text
        legacy = client.post(grants, json=grant_body()).json()["id"]
        path, turn, _ = thread(client, root, agent, project)
        for other in (other_project, None):
            under_other, _, _ = thread(client, root, agent, other)
            denied = client.get(under_other + "/readiness", params={"tool_grant_id": gid}).json()
            assert not denied["ready"]
        assert not client.get(path + "/readiness", params={"tool_grant_id": legacy}).json()["ready"]
        queued, _ = start(client, path, turn, gid)
        assert queued.status_code == 202, queued.text
        if scenario == "revoke_grant_in_queue":
            revoked = client.post(f"{grants}/{gid}/revoke", json={"expected_version": 1})
            assert revoked.status_code == 200, revoked.text
        if scenario == "revoke_source_in_queue":
            revoked = client.delete(f"{knowledge}/{sources['Approved']}", params={"expected_version": 1})
            assert revoked.status_code == 204, revoked.text
        calls = []

        if scenario == "revoke_source_after_read":
            execute = chat_dispatch.execute_read_tool_step
            reads = []

            def revoke_before_continuation(*args):
                reads.append(1)
                if len(reads) == 2:
                    revoked = client.delete(f"{knowledge}/{sources['Approved']}", params={"expected_version": 1})
                    assert revoked.status_code == 204, revoked.text
                return execute(*args)

            monkeypatch.setattr(chat_dispatch, "execute_read_tool_step", revoke_before_continuation)

        def send(_url, _secret, payload, **_kwargs):
            calls.append(payload["tool_choice"])
            if payload["tool_choice"] == "auto":
                proposal = tool_response()
                proposal["model"] = model["model_id"]
                return proposal
            data = json.loads(payload["messages"][-1]["content"])
            assert [hit["source_id"] for hit in data["hits"]] == [sources["Approved"]]
            assert data["context"]["source_id"] == sources["Approved"]
            return result(model["model_id"])

        if model_url:
            monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_model_worker")
        worker = ChatModelWorker(model_url or url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() and not worker.run_once()
            assert calls == {"allow": ["auto", "none"], "revoke_grant_in_queue": [], "revoke_source_in_queue": [],
                             "revoke_source_after_read": ["auto"]}[scenario]
            with worker.factory() as session:
                run = session.get(ModelRunRow, queued.json()["run_id"])
                assert run.state == ("cancelled" if scenario.endswith("_in_queue") else "completed")
                if scenario == "revoke_source_after_read":
                    assert session.get(ConversationTurnRow, turn).blocked_reason == "TOOL_CONTINUATION_STOPPED"
                if scenario == "allow":
                    assert completed_read_context_is_current(session, wid, run.id, gid, run.usage_steps_json)
            if scenario == "allow":
                assert client.post(f"{grants}/{gid}/revoke", json={"expected_version": 1}).status_code == 200
                with worker.factory() as session:
                    run = session.get(ModelRunRow, queued.json()["run_id"])
                    assert not completed_read_context_is_current(session, wid, run.id, gid, run.usage_steps_json)
        finally:
            worker.engine.dispose()


@pytest.mark.parametrize("allowed", [True, False])
def test_project_excerpt_tool_cannot_read_another_shared_file(tmp_path, master_key, allowed):
    url = f"sqlite:///{tmp_path / 'project-excerpts.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        project, _ = enroll(client, root, "Catalog project")
        source_ids = []
        for name in ("Approved fixture", "Excluded fixture"):
            artifact = upload(client, wid, name.encode(), visibility="workspace")
            assert artifact.status_code == 201, artifact.text
            added = client.post(root + "/knowledge/sources/from-artifact", json={"request_id": str(uuid4()),
                "title": name, "artifact_id": artifact.json()["id"]})
            assert added.status_code == 201, added.text
            source_ids.append(added.json()["id"])
        grants = f"{root}/organization/agents/{agent}/tool-grants"
        grant = client.post(grants, json={**grant_body(calls=1), "tool_key": "knowledge.artifact_excerpt",
            "knowledge_scope": {"source_ids": source_ids[:1], "project_id": project}})
        assert grant.status_code == 201, grant.text
        path, turn, _ = thread(client, root, agent, project)
        queued, _ = start(client, path, turn, grant.json()["id"])
        assert queued.status_code == 202, queued.text
        calls = []

        def send(_url, _secret, payload, **_kwargs):
            calls.append(payload["tool_choice"])
            if payload["tool_choice"] == "auto":
                proposal = tool_response()
                proposal["model"] = model["model_id"]
                proposal["choices"][0]["message"]["tool_calls"][0]["function"].update(
                    name="knowledge_artifact_excerpt", arguments=json.dumps({"source_id": source_ids[0 if allowed else 1]}))
                return proposal
            data = json.loads(payload["messages"][-1]["content"])
            assert [(hit["source_id"], hit["quote"]) for hit in data["hits"]] == [(source_ids[0], "Approved fixture")]
            return result(model["model_id"])

        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() and not worker.run_once()
            assert calls == (["auto", "none"] if allowed else ["auto"])
            with worker.factory() as session:
                saved = session.get(ConversationTurnRow, turn)
                assert saved.blocked_reason == ("" if allowed else "TOOL_CONTINUATION_STOPPED")
        finally:
            worker.engine.dispose()


@pytest.mark.parametrize("case",["revoked-before","revoked-during","unknown","insufficient"])
def test_project_budget_and_revocation(tmp_path, master_key, case):
    url = f"sqlite:///{tmp_path / 'project.db'}"
    app = create_app(url)
    with TestClient(app) as client:
        wid, agent, model = configured(client)
        root = f"/api/workspaces/{wid}"
        a, base = enroll(client, root, "Investigation", limit=0 if case == "insufficient" else 100)
        path, tid, _ = thread(client, root, agent, a)
        readiness = client.get(path + "/readiness").json()
        if case == "insufficient":
            assert readiness["project_blocker"] == "PROJECT_BUDGET_EXCEEDED"
            denied, _ = start(client, path, tid, body={"expected_price_revision":1,
                "expected_capacity_revision":1, "confirm_max_reservation_microusd":9})
            assert denied.status_code == 409
            assert client.get(base + "/budget").json()["reserved_microusd"] == 0
            return
        queued, request = start(client, path, tid)
        assert queued.status_code == 202, queued.text
        run_id = queued.json()["run_id"]
        def revoke():
            assert client.put(base + "/executors/local-operator",
                json={"expected_version":1,"enabled":False}).status_code == 200
        if case == "revoked-before":
            revoke()
            assert client.get(path).status_code == 404
        calls = []
        def send(*_args, **_kwargs):
            calls.append(True)
            if case == "revoked-during":
                revoke()
            if case == "unknown":
                raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)
            return result(model["model_id"])
        worker = ChatModelWorker(url, ConversationAuthoritySettings("local"), send=send)
        try:
            assert worker.run_once() and not worker.run_once()
        finally:
            worker.engine.dispose()
        budget = client.get(base + "/budget").json()
        with app.state.security.factory() as session:
            run = session.get(ModelRunRow, run_id)
            assert len(calls) == (0 if case == "revoked-before" else 1)
            if case == "unknown":
                assert run.state == "unknown" and budget["reserved_microusd"] == request["confirm_max_reservation_microusd"]
            elif case == "revoked-before":
                assert run.state == "cancelled" and budget["reserved_microusd"] == budget["spent_microusd"] == 0
            else:
                assert run.state == "completed" and budget["reserved_microusd"] == 0 and budget["spent_microusd"] > 0
                from agentic_company.db import ConversationTurnRow
                assert session.get(ConversationTurnRow, tid).response_text is None
                assert session.get(ConversationTurnRow, tid).blocked_reason == "PROJECT_SCOPE_INVALID"
