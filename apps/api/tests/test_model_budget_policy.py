from uuid import uuid4
from fastapi.testclient import TestClient
from agentic_company.db import make_session_factory
from agentic_company.main import create_app
from agentic_company.model_budgets import reserve_model_budget, settle_model_budget
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def test_budget_policy_version_scope_and_outstanding_reservations(tmp_path):
    url = f"sqlite:///{tmp_path / 'policy.db'}"
    with TestClient(create_app(url)) as client:
        def wid(name):
            return client.post('/api/workspaces', json={'name':name,'blueprint_id':'blank'}).json()['id']
        one, two = wid('One workspace'), wid('Two workspace')
        base = f'/api/workspaces/{one}/model-connections/budget-policy/current'
        assert client.get(base).json()['configured'] is False
        assert client.put(base, json={'expected_version':0,'limit_microusd':100}).json()['version'] == 1
        assert client.put(base, json={'expected_version':0,'limit_microusd':100}).status_code == 409
        assert client.get(f'/api/workspaces/{two}/model-connections/budget-policy/current').json()['configured'] is False
        assert client.put(base, json={'expected_version':1,'limit_microusd':True}).status_code == 422
        assert client.put(base, json={'expected_version':1,'limit_microusd':1000000000001}).status_code == 422
        engine, factory = make_session_factory(url)
        run = str(uuid4())
        with factory.begin() as session: reserve_model_budget(session, one, run, 60)
        view = client.get(base).json()
        assert view['version'] == 2 and view['reserved_microusd'] == 60
        assert view['enforcement_available'] is False and view['period'] == 'fixed'
        assert client.put(base, json={'expected_version':2,'limit_microusd':59}).status_code == 409
        assert client.put(base, json={'expected_version':1,'limit_microusd':200}).status_code == 409
        assert client.put(base, json={'expected_version':2,'limit_microusd':200}).json()['version'] == 3
        with factory.begin() as session: settle_model_budget(session, one, run, 70)
        view = client.get(base).json()
        assert view['version'] == 4 and view['reserved_microusd'] == 0 and view['spent_microusd'] == 70
        engine.dispose()


def test_budget_policy_requires_workspace_admin(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, 'editor', 'editor')
    editor = {'Authorization':'Bearer ' + token('editor')}
    admin = {'Authorization':'Bearer ' + token('admin')}
    path = f'/api/workspaces/{wid}/model-connections/budget-policy/current'
    assert client.get(path, headers=editor).status_code == 403
    assert client.put(path, headers=editor, json={'expected_version':0,'limit_microusd':100}).status_code == 403
    assert client.put(path, headers=admin, json={'expected_version':0,'limit_microusd':100}).status_code == 200
