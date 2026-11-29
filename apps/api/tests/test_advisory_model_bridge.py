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
