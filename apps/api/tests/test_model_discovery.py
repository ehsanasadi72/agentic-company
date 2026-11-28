from fastapi.testclient import TestClient
from sqlalchemy import select
from agentic_company.db import ModelConnectionRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.model_discovery import MAX_MODELS
from agentic_company.provider_egress import ProviderEgressError
from agentic_company.security_models import SecurityAuditRow
from test_model_connections import master_key, body  # noqa: F401
from test_model_profiles import profile
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def test_discovery_is_explicit_scoped_sanitized_and_not_an_inference(tmp_path,monkeypatch,master_key):
    url=f"sqlite:///{tmp_path / 'discovery.db'}"
    with TestClient(create_app(url)) as client:
        def wid(name):return client.post('/api/workspaces',json={'name':name,'blueprint_id':'blank'}).json()['id']
        one,two=wid('One workspace'),wid('Other workspace');base=f'/api/workspaces/{one}/model-connections'
        provider=client.post(base,json=body()).json();models=f"{base}/{provider['id']}/models"
        existing=client.post(models,json=profile()).json()
        calls=[]
        def listing(url,key,*,timeout_seconds):
            calls.append((url,key,timeout_seconds))
            return {'data':[{'id':existing['model_id'],'context_length':128000,'max_completion_tokens':4096,
                             'capabilities':{'vision':True,'tools':False,'reasoning':True}},
                            {'id':'cx/other','context_length':True,'max_completion_tokens':-1,
                             'capabilities':{'vision':'yes','tools':1,'reasoning':None},'private':'test-secret-123'}, {'id':'cx/other'},
                            {'id':'test-secret-123'}, {'id':'bad id'}, {'other':'ignored'}]}
        monkeypatch.setattr('agentic_company.model_discovery.get_provider_models_json',listing)
        path=f"{base}/{provider['id']}/discover-models"
        response=client.post(path,json={'expected_connection_version':1})
        assert response.status_code==200 and len(calls)==1 and calls[0][2]==10
        assert response.json()['items']==[
            {'model_id':existing['model_id'],'registered':True,'reported_context_tokens':128000,
             'reported_max_output_tokens':4096,'reported_vision':True,'reported_tools':False,'reported_reasoning':True},
            {'model_id':'cx/other','registered':False,'reported_context_tokens':None,
             'reported_max_output_tokens':None,'reported_vision':None,'reported_tools':None,'reported_reasoning':None}]
        assert response.json()['availability']=='not_verified' and not response.json()['execution_available']
        assert 'test-secret-123' not in response.text and 'models.example' not in response.text
        assert client.post(f"/api/workspaces/{two}/model-connections/{provider['id']}/discover-models",
                           json={'expected_connection_version':1}).status_code==404
        assert client.post(path,json={'expected_connection_version':2}).status_code==409
        assert len(calls)==1
        engine,factory=make_session_factory(url)
        with factory() as session:
            audits=session.scalars(select(SecurityAuditRow).where(SecurityAuditRow.action=='model_discovery_requested')).all()
            assert len(audits)==1 and 'test-secret-123' not in audits[0].bindings_json
        engine.dispose()


def test_discovery_failure_and_version_change_are_not_silent(tmp_path,monkeypatch,master_key):
    url=f"sqlite:///{tmp_path / 'discovery-change.db'}"
    with TestClient(create_app(url)) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/model-connections';provider=client.post(base,json=body()).json()
        path=f"{base}/{provider['id']}/discover-models";payload={'expected_connection_version':1}
        def fail(*args,**kwargs):raise ProviderEgressError('PROVIDER_UNAVAILABLE')
        monkeypatch.setattr('agentic_company.model_discovery.get_provider_models_json',fail)
        assert client.post(path,json=payload).status_code==502
        monkeypatch.setattr('agentic_company.model_discovery.get_provider_models_json',lambda *args,**kwargs:{'data':[{}]*(MAX_MODELS+1)})
        assert client.post(path,json=payload).status_code==502
        engine,factory=make_session_factory(url)
        def changed(*args,**kwargs):
            with factory.begin() as session:
                row=session.get(ModelConnectionRow,provider['id']);row.enabled=False;row.version+=1
            return {'data':[{'id':'cx/example'}]}
        monkeypatch.setattr('agentic_company.model_discovery.get_provider_models_json',changed)
        assert client.post(path,json=payload).status_code==409
        engine.dispose()


def test_discovery_requires_admin(secured,monkeypatch,master_key):
    client,_,token,_=secured;wid=workspace(client,token)
    admin={'Authorization':'Bearer '+token('admin')};base=f'/api/workspaces/{wid}/model-connections'
    provider=client.post(base,headers=admin,json=body()).json();path=f"{base}/{provider['id']}/discover-models"
    grant(client,token,wid,'editor','editor');editor={'Authorization':'Bearer '+token('editor')}
    calls=[];monkeypatch.setattr('agentic_company.model_discovery.get_provider_models_json',lambda *a,**k:calls.append(1) or {'data':[]})
    assert client.post(path,headers=editor,json={'expected_connection_version':1}).status_code==403
    assert not calls
    assert client.post(path,headers=admin,json={'expected_connection_version':1}).status_code==200


def test_discovery_has_bounded_request_rate(tmp_path,monkeypatch,master_key):
    monkeypatch.setattr('agentic_company.security.time.time',lambda: 1_800_000_000)
    with TestClient(create_app(f"sqlite:///{tmp_path / 'discovery-rate.db'}")) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/model-connections';provider=client.post(base,json=body()).json()
        path=f"{base}/{provider['id']}/discover-models";calls=[]
        monkeypatch.setattr('agentic_company.model_discovery.get_provider_models_json',lambda *a,**k:calls.append(1) or {'data':[]})
        assert all(client.post(path,json={'expected_connection_version':1}).status_code==200 for _ in range(5))
        assert client.post(path,json={'expected_connection_version':1}).status_code==429
        assert len(calls)==5


def test_discovery_rejects_when_process_network_slots_are_full(tmp_path,monkeypatch,master_key):
    from threading import BoundedSemaphore
    slots=BoundedSemaphore(1);assert slots.acquire(blocking=False)
    monkeypatch.setattr('agentic_company.model_discovery._DISCOVERY_SLOTS',slots)
    calls=[];monkeypatch.setattr('agentic_company.model_discovery.get_provider_models_json',lambda *a,**k:calls.append(1) or {'data':[]})
    try:
        with TestClient(create_app(f"sqlite:///{tmp_path / 'discovery-busy.db'}")) as client:
            wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
            base=f'/api/workspaces/{wid}/model-connections';provider=client.post(base,json=body()).json()
            assert client.post(f"{base}/{provider['id']}/discover-models",json={'expected_connection_version':1}).status_code==503
            assert not calls
    finally:
        slots.release()
