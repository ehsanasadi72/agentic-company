"""An advisory request is priced, sent and settled by the Model Worker."""

import json
from datetime import timedelta

from alembic import command
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from agentic_company import collaboration_worker
from agentic_company.advisory_model_bridge import process_advisory_model
from agentic_company.db import AdvisoryModelHandoffRow, CollaborationRequestRow, ModelBudgetRow, ModelRunCallRow, ModelRunRow
from agentic_company.main import create_app
from agentic_company.provider_egress import ProviderEgressError
from test_chat_dispatch import result
from test_model_connections import master_key  # noqa: F401
from test_run_references import configured
from test_task_parent_scope_fk import database  # noqa: F401


@pytest.mark.parametrize("outcome", ["complete", "unknown", "stopped", "restart"])
def test_priced_advisory_has_one_scoped_dispatch_and_receipt(database, master_key, monkeypatch, outcome):
    command.upgrade(database.config, "head")
    monkeypatch.setenv("AGENTIC_COMPANY_DB_BOOTSTRAP", "false")
    url = database.engine.url.render_as_string(hide_password=False)
    app = create_app(url)
    factory = app.state.security.factory
    with TestClient(app) as client:
        wid, recipient, model = configured(client)
        base = f'/api/workspaces/{wid}/organization'
        sender = client.post(base + '/agents', json={'name': 'Coordinator', 'role': 'Delivery coordinator'}).json()['id']
        created = client.post(base + '/collaborations', json={
            'request_key': 'case0001', 'from_agent_id': sender, 'to_agent_id': recipient,
            'kind': 'consult', 'purpose': 'Review whether the reported quantity is internally consistent.',
            'expected_result': 'Return a scoped recommendation.'})
        assert created.status_code == 201, created.text
        rid = created.json()['id']
        sent = []

        def send(_url, _key, payload, *, timeout_seconds):
            sent.append(payload)
            assert timeout_seconds <= 30 and 'tools' not in payload
            if outcome == 'unknown':
                raise ProviderEgressError('PROVIDER_TIMEOUT', outcome_unknown=True)
            answer = result(model['model_id'], input_tokens=180, output_tokens=35)
            answer['choices'][0]['message']['content'] = json.dumps({
                'answer': 'Confirm the recorded quantity against the source before acting.', 'uncertainty': ''})
            return answer

        wait = collaboration_worker._wait_for_model

        def process_before_readback(*args):
            if outcome == 'stopped':
                stop = client.post(f'{base}/collaborations/{rid}/stop')
                assert stop.status_code == 200, stop.text
                assert not process_advisory_model(factory, send=send)
            else:
                assert process_advisory_model(factory, send=send)
                if outcome == "restart":
                    raise SystemExit("advisory process stopped after committed receipt")
            return wait(*args)

        monkeypatch.setattr(collaboration_worker, '_wait_for_model', process_before_readback)
        if outcome == "restart":
            with pytest.raises(SystemExit):
                collaboration_worker.process_one(factory, url, through_model_worker=True)
            now = collaboration_worker.now() + timedelta(minutes=3)
            assert collaboration_worker.recover_expired(factory, current=now) == 1
            assert collaboration_worker.recover_expired(factory, current=now) == 0
        else:
            assert collaboration_worker.process_one(factory, url, through_model_worker=True)
        assert not process_advisory_model(factory, send=send)
        assert len(sent) == (0 if outcome == 'stopped' else 1)

        with Session(database.engine) as session:
            bridge = session.scalar(select(AdvisoryModelHandoffRow).where(AdvisoryModelHandoffRow.collaboration_id == rid))
            budget = session.get(ModelBudgetRow, wid)
            request = session.get(CollaborationRequestRow, rid)
            assert bridge.messages_json is None
            if outcome == 'stopped':
                assert bridge.state == request.state == 'cancelled' and bridge.model_run_id is None
                assert budget.reserved_microusd == budget.spent_microusd == 0
            elif outcome in {'complete', 'restart'}:
                assert bridge.state == 'completed' and request.state == 'answered'
                assert session.get(ModelRunRow, bridge.model_run_id).input_tokens_used == 180
                assert session.get(ModelRunCallRow, (bridge.model_run_id, 1)).state == "recorded"
                assert budget.reserved_microusd == 0 and budget.spent_microusd > 0
            else:
                assert bridge.state == request.state == 'unknown'
                assert session.get(ModelRunRow, bridge.model_run_id).state == 'unknown'
                assert budget.reserved_microusd > 0 and budget.spent_microusd == 0


def test_task_consultation_context_binds_the_exact_transport_payload(tmp_path, master_key, monkeypatch):
    from hashlib import sha256
    from uuid import uuid4

    from test_context_manifest import canonical_bytes
    from test_mission_tasks import agent, approve, close, new, setup, start
    from test_model_runs import setup as configure_model

    client, engine, factory, wid, _, tasks, org = setup(tmp_path)
    try:
        approve(client, tasks)
        owner = agent(client, org, "Inventory coordinator")
        specialist = agent(client, org, "Catalog specialist")
        _, _, connections, provider, model = configure_model(client, wid=wid, agent=specialist)
        config = f"{connections}/{provider['id']}/models/{model['id']}"
        version = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
        assert client.put(config + "/pricing", json={**version,
            "input_microusd_per_million": 1000, "output_microusd_per_million": 1000}).status_code == 200
        assert client.put(config + "/capacity", json={**version, "context_tokens": 8192,
            "output_tokens": 128, "source_kind": "operator_contract"}).status_code == 200
        task = new(client, tasks, "catalog-count", owner=owner)
        active = start(client, tasks, task)
        assert active.status_code == 200, active.text
        task_url = tasks + "/" + task["id"]
        purpose = "Compare the fictional warehouse records for consistency."
        pending = client.post(task_url + "/consult", json={
            "expected_version": active.json()["version"], "request_key": "catalog-count-001",
            "to_agent_id": specialist, "purpose": purpose,
            "expected_result": "Return one grounded check for the owner.",
        })
        assert pending.status_code == 202, pending.text
        collab = pending.json()["collaboration_id"]
        observed = []

        def send(_url, _key, payload, **_):
            observed.append(payload)
            response = result(model["model_id"], input_tokens=180, output_tokens=35)
            response["choices"][0]["message"]["content"] = json.dumps({
                "answer": "Compare the count against the recorded inventory.", "uncertainty": "",
            })
            return response

        wait = collaboration_worker._wait_for_model

        def process_before_readback(*args):
            assert process_advisory_model(factory, send=send)
            return wait(*args)

        monkeypatch.setattr(collaboration_worker, "_wait_for_model", process_before_readback)
        assert collaboration_worker.process_one(factory, "sqlite:///unused", through_model_worker=True)
        with factory() as session:
            handoff = session.scalar(select(AdvisoryModelHandoffRow).filter_by(collaboration_id=collab))
            run_id = handoff.model_run_id
        path = task_url + f"/consultations/{collab}/runs/{run_id}/context"
        inspected = client.get(path)
        assert inspected.status_code == 200 and inspected.headers["cache-control"] == "no-store"
        manifest = inspected.json()
        [payload] = observed
        assert manifest["availability"] == "current", manifest
        assert manifest["call"]["kind"] == "consultation" and manifest["send_state"] == "recorded"
        assert manifest["call"]["payload_sha256"] == sha256(canonical_bytes(payload)).hexdigest()
        assert manifest["call"]["messages_sha256"] == sha256(canonical_bytes(payload["messages"])).hexdigest()
        assert "messages" not in manifest["call"] and purpose not in inspected.text
        assert client.get(path.replace(run_id, str(uuid4()))).status_code == 404
        assert client.get(path.replace(task["id"], str(uuid4()))).status_code == 404
        assert len(observed) == 1
    finally:
        close(client, engine)
