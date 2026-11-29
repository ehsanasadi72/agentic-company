from uuid import uuid4
from fastapi.testclient import TestClient
from agentic_company.main import create_app
from test_security import secured, signing_key, workspace, grant  # noqa: F401
from test_model_connections import master_key  # noqa: F401


def test_turn_is_private_scoped_idempotent_and_honestly_blocked(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'turns.db'}")) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/conversations'
        conv=client.post(base,json={'request_id':str(uuid4()),'title':'Test','agent_id':None}).json()
        second=client.post(base,json={'request_id':str(uuid4()),'title':'Other','agent_id':None}).json()
        messages=f"{base}/{conv['id']}/messages"
        message=client.post(messages,json={'request_id':str(uuid4()),'content':'Hello'}).json()
        another=client.post(messages,json={'request_id':str(uuid4()),'content':'Second'}).json()
        turns=f"{base}/{conv['id']}/turns"
        payload={'request_id':str(uuid4()),'message_id':message['id']}
        first=client.post(turns,json=payload)
        assert first.status_code==201 and first.json()['state']=='blocked'
        assert first.json()['blocked_reason']=='AGENT_NOT_SELECTED' and first.json()['run_id'] is None
        assert first.json()['response_available'] is False
        assert client.post(turns,json=payload).json()['id']==first.json()['id']
        assert client.post(turns,json={**payload,'message_id':another['id']}).status_code==409
        assert client.post(turns,json={**payload,'request_id':str(uuid4())}).status_code==409
        assert client.post(f"{base}/{second['id']}/turns",json=payload).status_code==404
        assert len(client.get(turns).json()['items'])==1
        agent=client.post(f'/api/workspaces/{wid}/organization/agents',json={'name':'Agent','role':'Assistant'}).json()
        assigned=client.post(base,json={'request_id':str(uuid4()),'title':'Assigned','agent_id':agent['id']}).json()
        assigned_message=client.post(f"{base}/{assigned['id']}/messages",json={'request_id':str(uuid4()),'content':'Hello'}).json()
        assigned_turn=client.post(f"{base}/{assigned['id']}/turns",json={'request_id':str(uuid4()),'message_id':assigned_message['id']})
        assert assigned_turn.json()['blocked_reason']=='MODEL_EXECUTION_UNAVAILABLE'
        readiness=client.get(f"{base}/{assigned['id']}/readiness").json()
        assert readiness['agent']=='enabled' and readiness['model']=='missing'
        assert readiness['budget']=='missing' and not readiness['ready'] and not readiness['execution_available']


def test_turn_cannot_access_another_members_private_conversation(secured):
    client,_,token,_=secured
    wid=workspace(client,token); admin={'Authorization':'Bearer '+token('admin')}
    base=f'/api/workspaces/{wid}/conversations'
    conv=client.post(base,headers=admin,json={'request_id':str(uuid4()),'title':'Private','agent_id':None}).json()
    message=client.post(f"{base}/{conv['id']}/messages",headers=admin,json={'request_id':str(uuid4()),'content':'Private text'}).json()
    grant(client,token,wid,'editor','editor'); editor={'Authorization':'Bearer '+token('editor')}
    turns=f"{base}/{conv['id']}/turns"
    assert client.get(turns,headers=editor).status_code==404
    assert client.get(f"{base}/{conv['id']}/readiness",headers=editor).status_code==404
    assert client.post(turns,headers=editor,json={'request_id':str(uuid4()),'message_id':message['id']}).status_code==404
    assert client.post(turns,headers=admin,json={'request_id':str(uuid4()),'message_id':message['id']}).status_code==201
    own=client.post(base,headers=editor,json={'request_id':str(uuid4()),'title':'Editor private','agent_id':None}).json()
    status=client.get(f"{base}/{own['id']}/readiness",headers=editor)
    assert status.json()=={'details_available':False,'execution_available':False,'ready':False}


def test_turn_migration_guard_preserves_requests(tmp_path, monkeypatch):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    from pathlib import Path
    import pytest
    from alembic import command
    from alembic.config import Config
    url=f"sqlite:///{tmp_path / 'turn-migration.db'}"
    monkeypatch.setenv('DATABASE_URL',url)
    config=Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config,'head')
    with TestClient(create_app(url)) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/conversations'
        conv=client.post(base,json={'request_id':str(uuid4()),'title':'Test','agent_id':None}).json()
        message=client.post(f"{base}/{conv['id']}/messages",json={'request_id':str(uuid4()),'content':'Hello'}).json()
        turns=f"{base}/{conv['id']}/turns"
        assert client.post(turns,json={'request_id':str(uuid4()),'message_id':message['id']}).status_code==201
        assert_legacy_and_current_downgrade_guards(
            config, 'conversation_turns', 'model_prices', 'conversation turns')
        assert len(client.get(turns).json()['items'])==1


def test_readiness_reports_configuration_without_revealing_secrets(tmp_path, master_key):
    from test_model_connections import body
    from test_model_profiles import profile
    with TestClient(create_app(f"sqlite:///{tmp_path / 'readiness.db'}")) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        agent=client.post(f'/api/workspaces/{wid}/organization/agents',json={'name':'Agent','role':'Assistant'}).json()
        connections=f'/api/workspaces/{wid}/model-connections'
        provider=client.post(connections,json=body()).json()
        model=client.post(f"{connections}/{provider['id']}/models",json=profile()).json()
        assert client.put(f"{connections}/agent-bindings/{agent['id']}",json={'expected_version':0,'model_id':model['id'],
            'expected_connection_version':1,'expected_model_version':1}).status_code==200
        assert client.put(f'{connections}/budget-policy/current',json={'expected_version':0,'limit_microusd':100}).status_code==200
        convbase=f'/api/workspaces/{wid}/conversations'
        conv=client.post(convbase,json={'request_id':str(uuid4()),'title':'Test','agent_id':agent['id']}).json()
        path=f"{convbase}/{conv['id']}/readiness"
        status=client.get(path)
        assert status.json()['agent']=='enabled' and status.json()['model']=='enabled'
        assert status.json()['connection']=='enabled' and not status.json()['connection_verified']
        assert status.json()['recipient_name'] == provider['name']
        assert status.json()['budget']=='has_remaining_balance' and not status.json()['declared_pricing']
        assert not status.json()['token_bound_verified'] and not status.json()['ready']
        assert 'test-secret-123' not in status.text and 'models.example' not in status.text
        price=f"{connections}/{provider['id']}/models/{model['id']}/pricing"
        assert client.put(price,json={'expected_revision':0,'expected_connection_version':1,'expected_model_version':1,
            'input_microusd_per_million':1,'output_microusd_per_million':2}).status_code==200
        assert client.get(path).json()['declared_pricing']
