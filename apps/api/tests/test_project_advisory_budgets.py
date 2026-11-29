"""Consultations use one Model Run and the matching Workspace and Project balances."""
from contextlib import ExitStack
from datetime import timedelta
import json
import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.exc import ProgrammingError

from agentic_company import collaboration_worker
from agentic_company.advisory_model_bridge import process_advisory_model, recover_advisory_model
from agentic_company.advisory_payload import advisory_messages_sha256
from agentic_company.db import ModelRunRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.project_scope_models import AdvisoryProjectScopeRow, ProjectRunRow
from agentic_company.provider_egress import ProviderEgressError
from test_chat_dispatch import result
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup
from test_project_execution import enroll
from test_skills import MANIFEST, activate, evaluate, propose


@pytest.fixture
def workers(tmp_path, monkeypatch):
    url = os.getenv("AGENTIC_COMPANY_TEST_DB_API_URL")
    with ExitStack() as resources:
        if url:
            monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
            monkeypatch.setenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE", "agentic_company_api")
        else:
            url = f"sqlite:///{tmp_path / 'consult.db'}"
        app = create_app(url)
        client = resources.enter_context(TestClient(app))
        api = app.state.security.factory
        factories = [api, api]
        for index, (suffix, role) in enumerate((("ADVISORY", "advisory_worker"), ("MODEL", "model_worker"))):
            role_url = os.getenv(f"AGENTIC_COMPANY_TEST_DB_{suffix}_URL")
            if role_url:
                engine, factories[index] = make_session_factory(role_url, expected_role=f"agentic_company_{role}")
                resources.callback(engine.dispose)
        yield client, api, factories[0], factories[1], url


@pytest.mark.parametrize("case", ["settled", "credits", "unknown", "unsent", "zero", "missing",
                                  "revoked", "unlinked", "late_link", "oidc_mode", "conflicting",
                                  "deactivated_skill", "interrupted_send", "incomplete_response"])
def test_project_mission_consultation_accounting(workers, master_key, monkeypatch, caplog, case):
    client, api, advisory, model_worker, url = workers
    wid = client.post("/api/workspaces", json={"name": "Advisory accounting", "blueprint_id": "blank"}).json()["id"]
    root = f"/api/workspaces/{wid}"
    org = root + "/organization"
    skills = root + "/skills"
    if case == "deactivated_skill":
        revision = propose(client, skills).json()
        assert evaluate(client, skills, revision).is_success
        assert activate(client, skills, revision).is_success
    recipient = client.post(org + "/agents", json={"name": "Worker", "role": "Tester",
        "skills": [MANIFEST["slug"]] if case == "deactivated_skill" else []}).json()["id"]
    _, _, connections, provider, model = setup(client, wid=wid, agent=recipient)
    project, execution = enroll(client, root, "Consultation Project", limit=0 if case == "zero" else 100_000)
    project_budget, workspace_budget = execution + "/budget", connections + "/budget-policy/current"
    currency = "microcredits" if case in {"credits", "missing"} else "microusd"
    budget_query = {"currency": "codex_credit"} if currency == "microcredits" else {}
    if currency == "microcredits" and case != "missing":
        assert client.put(project_budget, json={"expected_version": 1, "limit_microcredits": 100_000}).is_success
    assert client.put(workspace_budget, json={"expected_version": 1, f"limit_{currency}": 100_000}).is_success
    target = f"{connections}/{provider['id']}/models/{model['id']}"
    expected = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
    assert client.put(target + "/pricing", json={**expected, f"input_{currency}_per_million": 1_000_000,
        f"output_{currency}_per_million": 1_000_000}).is_success
    assert client.put(target + "/capacity", json={**expected, "context_tokens": 8192,
        "output_tokens": 128, "source_kind": "operator_contract"}).is_success
    mission = client.post(root + "/missions", json={"objective": "Review synthetic pricing evidence"}).json()["id"]
    mission_link = f"{root}/projects/{project}/missions/{mission}"
    if case != "late_link":
        assert client.put(mission_link).is_success
    requester = client.post(org + "/agents", json={"name": "Requester", "role": "Analyst"}).json()["id"]
    payload = {"request_key": str(uuid4()), "from_agent_id": requester, "to_agent_id": recipient,
               "mission_id": mission, "kind": "consult", "purpose": "Review the bounded fixture evidence.",
               "expected_result": "Record the evidence and uncertainty."}
    if case == "conflicting":
        second, _ = enroll(client, root, "Second Project")
        assert client.put(f"{root}/projects/{second}/missions/{mission}").is_success
        assert client.post(org + "/collaborations", json=payload).status_code == 409
        assert client.get(org + "/collaborations").json() == []
        return

    created = client.post(org + "/collaborations", json=payload)
    assert created.status_code == 201, created.text
    rid = created.json()["id"]
    assert client.post(org + "/collaborations", json=payload).json()["id"] == rid
    if case == "revoked":
        assert client.put(execution + "/executors/local-operator", json={"expected_version": 1, "enabled": False}).is_success
        assert client.post(org + "/collaborations", json={**payload, "request_key": str(uuid4())}).status_code == 403
    if case == "unlinked":
        assert client.delete(mission_link).status_code == 204
    if case == "late_link":
        assert client.put(mission_link).is_success

    errors = {"zero": "PROJECT_BUDGET_EXCEEDED", "missing": "PROJECT_BUDGET_NOT_CONFIGURED",
              "revoked": "ADVISORY_PROJECT_ACCESS_CHANGED", "oidc_mode": "ADVISORY_PROJECT_ACCESS_CHANGED",
              "unlinked": "ADVISORY_PROJECT_SCOPE_CHANGED", "late_link": "ADVISORY_PROJECT_SCOPE_CHANGED"}
    unknown = case in {"unknown", "interrupted_send", "incomplete_response"}
    private_content = "Synthetic private response text"
    sends = []
    wait = collaboration_worker._wait_for_model

    def amounts(route):
        body = client.get(route, params=budget_query).json()
        return body.get(f"reserved_{currency}", 0), body.get(f"spent_{currency}", 0)

    def send(_url, _key, payload, *, timeout_seconds):
        sends.append(payload)
        assert timeout_seconds <= 30 and "tools" not in payload
        assert amounts(workspace_budget) == amounts(project_budget) == (8320, 0)
        if case in {"unknown", "unsent"}:
            raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=case == "unknown")
        if case == "interrupted_send":
            raise SystemExit("simulated Model Worker exit after dispatch")
        if case == "deactivated_skill":
            assert MANIFEST["instructions"] in payload["messages"][1]["content"]
            response = client.post(f"{skills}/{MANIFEST['slug']}/deactivate",
                json={"expected_generation": 1, "confirm": True})
            assert response.is_success
        response = result(model["model_id"], input_tokens=179, output_tokens=36)
        choice = response["choices"][0]
        choice["message"]["content"] = json.dumps({"answer": private_content, "uncertainty": ""})
        if case == "incomplete_response":
            choice["finish_reason"] = "length"
        return response

    def dispatch(*args):
        assert process_advisory_model(model_worker, send=send, secured=case == "oidc_mode")
        return wait(*args)

    monkeypatch.setattr(collaboration_worker, "_wait_for_model", dispatch)
    if case == "interrupted_send":
        with pytest.raises(SystemExit, match="simulated Model Worker exit after dispatch"):
            collaboration_worker.process_one(advisory, url, through_model_worker=True)
        assert recover_advisory_model(model_worker) == 1
        assert recover_advisory_model(model_worker) == 0
        expired_at = collaboration_worker.now() + timedelta(minutes=3)
        assert collaboration_worker.recover_expired(advisory, current=expired_at) == 1
    else:
        assert collaboration_worker.process_one(advisory, url, through_model_worker=True)
    assert not process_advisory_model(model_worker, send=send)
    state = client.get(f"{org}/collaborations/{rid}/run").json()
    settled = {"settled": (0, 215), "credits": (0, 215), "deactivated_skill": (0, 215)}
    expected = (8320, 0) if unknown else settled.get(case, (0, 0))
    assert amounts(workspace_budget) == amounts(project_budget) == expected
    assert len(sends) == (0 if case in errors else 1)
    with api() as session:
        runs = session.scalars(select(ModelRunRow).where(ModelRunRow.workspace_id == wid)).all()
        assert len(runs) == len(sends)
        if runs:
            scope = session.get(ProjectRunRow, runs[0].id)
            assert scope.advisory_project_id == project and scope.conversation_id is None
            assert runs[0].context_sha256 == advisory_messages_sha256(sends[0]["messages"])
    expected_states = {"settled": "completed", "credits": "completed", "deactivated_skill": "invalid"}
    expected_state = "unknown" if unknown else expected_states.get(case, "blocked")
    assert state["state"] == expected_state, state
    if case in errors:
        assert state["error_code"] == errors[case]
    if unknown:
        assert state["error_code"] == "ADVISORY_OUTCOME_UNKNOWN" and state["attempts"] == 1
        assert client.post(f"{org}/collaborations/{rid}/retry").status_code == 409
        assert not collaboration_worker.process_one(advisory, url, through_model_worker=True)
    if case == "incomplete_response":
        assert "RESPONSE_INCOMPLETE" in caplog.text
        assert private_content not in caplog.text
    if case in {"unknown", "unsent"}:
        assert "PROVIDER_TIMEOUT" in caplog.text
    if case == "deactivated_skill":
        assert state["error_code"] == "ADVISORY_CONTEXT_CHANGED"
        assert client.get(org + "/collaborations").json()[0]["response"] is None


@pytest.mark.skipif(not os.getenv("AGENTIC_COMPANY_TEST_DB_MODEL_URL"), reason="Disposable PostgreSQL Model Worker role required")
def test_model_worker_cannot_read_project_consultation_authorizations(workers):
    _, _, _, worker, _ = workers
    with worker() as session, pytest.raises(ProgrammingError) as failure:
        session.execute(select(AdvisoryProjectScopeRow))
    assert failure.value.orig.sqlstate == "42501"
