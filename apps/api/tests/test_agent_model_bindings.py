from fastapi.testclient import TestClient

from agentic_company.main import create_app
from test_model_connections import master_key, body  # noqa: F401
from test_model_profiles import profile
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def test_agent_binding_is_scoped_versioned_and_not_execution(tmp_path, master_key):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'binding.db'}")) as client:
        def make_workspace(name):
            return client.post('/api/workspaces', json={'name': name, 'blueprint_id': 'blank'}).json()['id']
        wid, other = make_workspace('One'), make_workspace('Two')
        def make_agent(workspace_id):
            return client.post(f'/api/workspaces/{workspace_id}/organization/agents',
                               json={'name': 'Worker', 'role': 'Worker'}).json()['id']
        agent, foreign_agent = make_agent(wid), make_agent(other)
        connections = f'/api/workspaces/{wid}/model-connections'
        provider = client.post(connections, json=body()).json()
        models = f"{connections}/{provider['id']}/models"
        model = client.post(models, json=profile()).json()
        path = f'{connections}/agent-bindings/{agent}'
        assert client.get(path).json()['version'] == 0
        data = {'expected_version': 0, 'model_id': model['id'], 'expected_model_version': 1,
                'expected_connection_version': 1}
        result = client.put(path, json=data)
        assert result.status_code == 200 and result.json()['model_profile_id'] == model['id']
        assert result.json()['execution_available'] is False
        assert client.put(path, json=data).status_code == 409
        assert client.get(f'{connections}/agent-bindings/{foreign_agent}').status_code == 404
        assert client.put(f'/api/workspaces/{other}/model-connections/agent-bindings/{foreign_agent}',
                          json=data).status_code == 404
        assert client.post(connections + '/' + provider['id'] + '/disable', json={'expected_version': 1}).status_code == 200
        assert client.put(path, json={**data, 'expected_version': 1}).status_code == 409
        unbind = client.put(path, json={'expected_version': 1, 'model_id': None})
        assert unbind.status_code == 200 and unbind.json()['version'] == 2
        assert client.put(path, json=data).status_code == 409


def test_agent_model_binding_requires_admin(secured, master_key):
    client, _, token, _ = secured
    wid = workspace(client, token)
    admin = {'Authorization': 'Bearer ' + token('admin')}
    agent = client.post(f'/api/workspaces/{wid}/organization/agents', headers=admin,
                        json={'name': 'Worker', 'role': 'Worker'}).json()['id']
    grant(client, token, wid, 'editor', 'editor')
    editor = {'Authorization': 'Bearer ' + token('editor')}
    path = f'/api/workspaces/{wid}/model-connections/agent-bindings/{agent}'
    assert client.get(path, headers=editor).status_code == 403
    assert client.put(path, headers=editor, json={'expected_version': 0, 'model_id': None}).status_code == 403
    assert client.get(path, headers=admin).status_code == 200


def test_binding_downgrade_refuses_to_discard_selection(tmp_path, monkeypatch, master_key):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    import pytest
    url = f"sqlite:///{tmp_path / 'binding-migration.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'head')
    with TestClient(create_app(url)) as client:
        wid = client.post('/api/workspaces', json={'name': 'Fixture', 'blueprint_id': 'blank'}).json()['id']
        agent = client.post(f'/api/workspaces/{wid}/organization/agents',
                            json={'name': 'Worker', 'role': 'Worker'}).json()['id']
        path = f'/api/workspaces/{wid}/model-connections/agent-bindings/{agent}'
        assert client.put(path, json={'expected_version': 0, 'model_id': None}).status_code == 200
        assert_legacy_and_current_downgrade_guards(
            config, 'agent_model_bindings', 'model_profiles', 'agent model bindings',
            current_reason='Cannot discard recorded immutable Agent profile history')
        assert client.get(path).json()['version'] == 1
