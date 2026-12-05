from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from agentic_company.db import ModelBudgetReservationRow, ModelBudgetRow, ModelRunRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.model_budgets import ModelBudgetError
from agentic_company.model_runs import ModelRunError, cancel_unstarted_model_run, claim_model_dispatch, mark_model_outcome_unknown, prepare_model_run
from agentic_company.run_events import ModelRunStateEventRow
from test_model_connections import master_key, body  # noqa: F401
from test_model_profiles import profile


def setup(client, *, wid=None, agent=None, image_input_enabled=False, response_model_id=None):
    if wid is None:
        wid = client.post('/api/workspaces',json={'name':'Run fixture','blueprint_id':'blank'}).json()['id']
    if agent is None:
        agent = client.post(f'/api/workspaces/{wid}/organization/agents',json={'name':'Worker','role':'Tester'}).json()['id']
    connections=f'/api/workspaces/{wid}/model-connections'
    provider=client.post(connections,json=body()).json()
    model_payload = {**profile(), 'image_input_enabled': image_input_enabled,
                     'response_model_id': response_model_id}
    model=client.post(f"{connections}/{provider['id']}/models",json=model_payload).json()
    assert client.put(f'{connections}/agent-bindings/{agent}',json={'expected_version':0,'model_id':model['id'],
        'expected_model_version':1,'expected_connection_version':1}).status_code==200
    assert client.put(f'{connections}/budget-policy/current',json={'expected_version':0,'limit_microusd':100}).status_code==200
    return wid,agent,connections,provider,model


def test_consultation_readiness_keeps_existing_binding_and_budget(tmp_path, master_key):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'agent-readiness.db'}")) as client:
        wid, agent, connections, provider, model = setup(client)
        binding = f"{connections}/agent-bindings/{agent}"
        quote = binding + "?include_consultation_readiness=true"
        assert "consultation_readiness" not in client.get(binding).json()
        response = client.get(quote)
        assert response.json()["model_id"] == model["model_id"]
        assert response.json()["consultation_readiness"] == {"ready": False, "blocker": "CAPACITY_NOT_CONFIGURED"}
        assert "test-secret-123" not in response.text
        model_path = f"{connections}/{provider['id']}/models/{model['id']}"
        expected = {"expected_revision": 0, "expected_connection_version": 1, "expected_model_version": 1}
        assert client.put(model_path + "/capacity", json={**expected, "context_tokens": 4096,
            "output_tokens": 200, "source_kind": "operator_contract"}).is_success
        assert client.get(quote).json()["consultation_readiness"]["blocker"] == "PRICE_NOT_CONFIGURED"
        assert client.put(model_path + "/pricing", json={**expected, "input_microusd_per_million": 1_000_000,
            "output_microusd_per_million": 1_000_000}).is_success
        assert client.get(quote).json()["consultation_readiness"]["blocker"] == "BUDGET_EXCEEDED"
        budget = connections + "/budget-policy/current"
        assert client.put(budget, json={"limit_microusd": 5000, "expected_version": 1}).is_success
        before = client.get(budget).json()
        assert client.get(quote).json()["consultation_readiness"] == {"ready": True, "blocker": None,
            "reservation_currency": "USD", "max_reservation_microusd": 4296, "output_tokens": 200,
            "model_preset": "default", "model_preset_version": 0}
        assert client.get(budget).json() == before


def test_run_reserves_once_claims_once_and_keeps_unknown_budget(tmp_path, master_key):
    url=f"sqlite:///{tmp_path / 'run.db'}"
    with TestClient(create_app(url)) as client:
        wid,agent,_,_,_=setup(client)
        engine,factory=make_session_factory(url)
        request=str(uuid4())
        with factory.begin() as session:
            run=prepare_model_run(session,wid,request,agent,60); run_id=run.id
            assert prepare_model_run(session,wid,request,agent,60).id==run_id
            assert 'test-secret-123' not in run.config_snapshot_json
            with pytest.raises(ModelRunError,match='REQUEST_CONFLICT'):
                prepare_model_run(session,wid,request,agent,61)
        with factory.begin() as session:
            assert session.get(ModelBudgetRow,wid).reserved_microusd==60
            with pytest.raises(ModelBudgetError,match='BUDGET_EXCEEDED'):
                prepare_model_run(session,wid,str(uuid4()),agent,41)
            assert claim_model_dispatch(session,wid,run_id)
        with factory.begin() as session:
            assert not claim_model_dispatch(session,wid,run_id)
            assert mark_model_outcome_unknown(session,wid,run_id)
        with factory.begin() as session:
            assert not claim_model_dispatch(session,wid,run_id)
            assert not mark_model_outcome_unknown(session,wid,run_id)
            assert session.get(ModelRunRow,run_id).state=='unknown'
            assert session.get(ModelBudgetRow,wid).reserved_microusd==60
            assert session.scalar(select(ModelBudgetReservationRow)).state=='reserved'
            with pytest.raises(ModelRunError,match='RUN_NOT_FOUND'):
                claim_model_dispatch(session,str(uuid4()),run_id)
        engine.dispose()


@pytest.mark.parametrize("changes", [{"name": "Changed"}, {"image_input_enabled": True},
                                     {"response_model_id": "example-reported"}])
def test_changed_model_cannot_be_claimed(tmp_path, master_key, changes):
    url=f"sqlite:///{tmp_path / 'changed-run.db'}"
    with TestClient(create_app(url)) as client:
        wid,agent,base,provider,model=setup(client)
        engine,factory=make_session_factory(url)
        with factory.begin() as session: run_id=prepare_model_run(session,wid,str(uuid4()),agent,50).id
        target=f"{base}/{provider['id']}/models/{model['id']}"
        assert client.put(target,json={'expected_version':1,'expected_connection_version':1,'name':model['name'],
                           'reasoning_effort':'medium','timeout_seconds':60, **changes}).status_code==200
        with factory.begin() as session:
            with pytest.raises(ModelRunError,match='RUN_CONFIG_CHANGED'):
                claim_model_dispatch(session,wid,run_id)
            assert session.get(ModelRunRow,run_id).state=='queued'
            assert session.get(ModelBudgetRow,wid).reserved_microusd==50
        engine.dispose()


def test_claim_rejects_dirty_session_without_discarding_changes(tmp_path, master_key):
    url=f"sqlite:///{tmp_path / 'dirty-run.db'}"
    with TestClient(create_app(url)) as client:
        wid,agent,_,_,_=setup(client)
        engine,factory=make_session_factory(url)
        with factory.begin() as session: run_id=prepare_model_run(session,wid,str(uuid4()),agent,10).id
        with factory.begin() as session:
            budget=session.get(ModelBudgetRow,wid)
            budget.limit_microusd=200
            with pytest.raises(ModelRunError,match='CLAIM_REQUIRES_CLEAN_SESSION'):
                claim_model_dispatch(session,wid,run_id)
            assert budget.limit_microusd==200
        engine.dispose()


def test_only_unstarted_run_can_cancel_and_release_its_reservation(tmp_path, master_key):
    url=f"sqlite:///{tmp_path / 'cancel-run.db'}"
    with TestClient(create_app(url)) as client:
        wid,agent,_,_,_=setup(client)
        engine,factory=make_session_factory(url)
        with factory.begin() as session: queued=prepare_model_run(session,wid,str(uuid4()),agent,30).id
        with factory.begin() as session: assert cancel_unstarted_model_run(session,wid,queued)
        with factory.begin() as session:
            assert cancel_unstarted_model_run(session,wid,queued)
            assert session.get(ModelRunRow,queued).state=='cancelled'
            assert [(row.run_version, row.state) for row in session.scalars(
                select(ModelRunStateEventRow).where(ModelRunStateEventRow.run_id==queued)
                .order_by(ModelRunStateEventRow.id))]==[(1,'queued'),(2,'cancelled')]
            assert session.get(ModelBudgetRow,wid).reserved_microusd==0
            assert not claim_model_dispatch(session,wid,queued)
        with factory.begin() as session: dispatched=prepare_model_run(session,wid,str(uuid4()),agent,40).id
        with factory.begin() as session: assert claim_model_dispatch(session,wid,dispatched)
        with factory.begin() as session:
            assert not cancel_unstarted_model_run(session,wid,dispatched)
            assert session.get(ModelBudgetRow,wid).reserved_microusd==40
        with factory.begin() as session: assert mark_model_outcome_unknown(session,wid,dispatched)
        with factory.begin() as session:
            assert not cancel_unstarted_model_run(session,wid,dispatched)
            assert session.get(ModelBudgetRow,wid).reserved_microusd==40
        engine.dispose()


def test_run_downgrade_refuses_to_discard_intent(tmp_path, monkeypatch, master_key):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    from pathlib import Path
    import sqlite3
    from alembic import command
    from alembic.config import Config
    database = tmp_path / 'run-migration.db'
    url=f"sqlite:///{database}"
    monkeypatch.setenv('DATABASE_URL',url)
    config=Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config,'head')
    with TestClient(create_app(url)) as client:
        wid,agent,_,_,_=setup(client)
        engine,factory=make_session_factory(url)
        with factory.begin() as session: run_id=prepare_model_run(session,wid,str(uuid4()),agent,20).id
        copy = tmp_path / 'run-migration-second-guard.db'
        with sqlite3.connect(database) as source, sqlite3.connect(copy) as target:
            source.backup(target)
        assert_legacy_and_current_downgrade_guards(
            config, 'model_run_state_events', 'model_budgets', 'Run events',
            current_reason='Cannot discard recorded immutable Agent profile history')
        engine.dispose()
        copy_url = f"sqlite:///{copy}"
        monkeypatch.setenv('DATABASE_URL', copy_url)
        copy_engine, copy_factory = make_session_factory(copy_url)
        with copy_factory.begin() as session:
            session.query(ModelRunStateEventRow).delete()
        assert_legacy_and_current_downgrade_guards(
            config, 'model_runs', 'model_budgets', 'model runs',
            current_reason='Cannot discard recorded immutable Agent profile history')
        with copy_factory.begin() as session: assert session.get(ModelRunRow,run_id).state=='queued'
        copy_engine.dispose()
