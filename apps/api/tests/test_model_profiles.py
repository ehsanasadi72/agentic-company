from uuid import uuid4

from fastapi.testclient import TestClient
import pytest

from agentic_company.main import create_app
from test_model_connections import master_key, body  # noqa: F401
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def profile():
    return {'request_id': str(uuid4()), 'expected_connection_version': 1,
            'name': 'Planner model', 'model_id': 'cx/example-model',
            'reasoning_effort': 'medium', 'timeout_seconds': 60}


def test_models_share_connection_without_repeating_credentials(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'models.db'}"
    with TestClient(create_app(url)) as client:
        def new_workspace(name):
            return client.post('/api/workspaces', json={'name': name, 'blueprint_id': 'blank'}).json()['id']
        wid, other = new_workspace('Workspace one'), new_workspace('Workspace two')
        providers = f'/api/workspaces/{wid}/model-connections'
        provider = client.post(providers, json=body()).json()
        base = providers + '/' + provider['id'] + '/models'
        payload = profile()
        first = client.post(base, json=payload)
        assert first.status_code == 201 and first.json()['availability'] == 'not_checked'
        assert first.json()['image_input_enabled'] is False and first.json()['response_model_id'] is None
        assert not first.json()['execution_available'] and 'test-secret-123' not in first.text
        assert client.post(base, json=payload).json()['id'] == first.json()['id']
        assert client.post(base, json={**payload, 'name': 'Conflicting'}).status_code == 409
        assert client.post(base, json={**profile(), 'model_id': 'cx/another-model'}).status_code == 201
        assert client.post(base, json={**profile(), 'model_id': payload['model_id']}).status_code == 409
        assert client.post(base, json={**profile(), 'model_id': 'test-secret-123'}).status_code == 422
        assert client.post(base, json={**profile(), 'model_id': 'bad model'}).status_code == 422
        assert len(client.get(base).json()['items']) == 2
        assert client.get(f'/api/workspaces/{other}/model-connections/{provider["id"]}/models').status_code == 404
        item = first.json(); target = base + '/' + item['id']
        changes = {'expected_version': 1, 'expected_connection_version': 1, 'name': 'Updated model',
                   'reasoning_effort': 'high', 'timeout_seconds': 120}
        changed = client.put(target, json=changes)
        assert changed.status_code == 200 and changed.json()['version'] == 2
        assert client.put(target, json=changes).status_code == 409
        assert client.post(base, json=payload).json()['name'] == 'Updated model'
        assert client.post(target + '/disable', json={'expected_version': 2, 'expected_connection_version': 1}).json()['enabled'] is False
        assert client.post(target + '/enable', json={'expected_version': 2, 'expected_connection_version': 1}).status_code == 409
        assert client.post(target + '/enable', json={'expected_version': 3, 'expected_connection_version': 1}).json()['enabled'] is True
        assert client.post(providers + '/' + provider['id'] + '/disable', json={'expected_version': 1}).status_code == 200
        assert client.post(base, json={**profile(), 'model_id': 'cx/new', 'expected_connection_version': 2}).status_code == 409
        assert client.get(base).json()['items'][0]['connection_enabled'] is False


def test_model_profiles_are_workspace_admin_only(secured, master_key):
    client, _, token, _ = secured
    wid = workspace(client, token)
    admin = {'Authorization': 'Bearer ' + token('admin')}
    base = f'/api/workspaces/{wid}/model-connections'
    provider = client.post(base, headers=admin, json=body()).json()
    models = base + '/' + provider['id'] + '/models'
    grant(client, token, wid, 'editor', 'editor')
    editor = {'Authorization': 'Bearer ' + token('editor')}
    assert client.get(models, headers=editor).status_code == 403
    assert client.post(models, headers=editor, json=profile()).status_code == 403
    created = client.post(models, headers=admin, json=profile())
    assert created.status_code == 201
    target = models + '/' + created.json()['id']
    assert client.put(target, headers=editor, json={
        'expected_version': 1, 'expected_connection_version': 1, 'name': 'Planner model',
        'reasoning_effort': 'medium', 'timeout_seconds': 60, 'image_input_enabled': True,
    }).status_code == 403
    assert client.post(models + '/' + created.json()['id'] + '/reconfirm', headers=editor,
                       json={'expected_version': 1, 'expected_connection_version': 1, 'confirm': True}).status_code == 403


def test_reconfirmation_keeps_profile_and_requires_current_price_and_capacity(tmp_path, master_key):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'reconfirmation.db'}")) as client:
        wid = client.post('/api/workspaces', json={'name': 'Test workspace', 'blueprint_id': 'blank'}).json()['id']
        payload = body()
        connections = f'/api/workspaces/{wid}/model-connections'
        provider = client.post(connections, json=payload).json()
        connection = f'{connections}/{provider["id"]}'
        registration = {**profile(), 'image_input_enabled': True, 'response_model_id': 'example-reported'}
        registered = client.post(connection + '/models', json=registration).json()
        assert registered['image_input_enabled'] is True
        assert registered['response_model_id'] == 'example-reported'
        assert client.post(connection + '/models', json={**registration, 'image_input_enabled': False}).status_code == 409
        target = f'{connection}/models/{registered["id"]}'
        expected = {'expected_revision': 0, 'expected_connection_version': 1, 'expected_model_version': 1}
        price = {'input_microusd_per_million': 100, 'output_microusd_per_million': 300}
        capacity = {'context_tokens': 4096, 'output_tokens': 200, 'source_kind': 'operator_contract'}

        assert client.put(target + '/pricing', json={**expected, **price}).json()['revision'] == 1
        assert client.put(target + '/capacity', json={**expected, **capacity}).json()['revision'] == 1
        payload.pop('request_id')
        payload.update(expected_version=1, api_key='replacement-secret')
        assert client.put(connection, json=payload).json()['version'] == 2

        confirmation = {'expected_version': 1, 'expected_connection_version': 2, 'confirm': True}
        path = target + '/reconfirm'
        assert client.post(path, json={**confirmation, 'confirm': False}).status_code == 422
        assert client.post(path, json={**confirmation, 'expected_connection_version': 1}).status_code == 409
        assert client.post(path, json={**confirmation, 'expected_version': 2}).status_code == 409
        response = client.post(path, json=confirmation)
        assert response.status_code == 200
        current = response.json()
        assert current['connection_version_at_registration'] == current['version'] == 2
        assert current['image_input_enabled'] is False and current['response_model_id'] is None
        assert current['id'] == registered['id'] and current['model_id'] == registered['model_id']
        assert 'replacement-secret' not in response.text
        assert client.post(path, json=confirmation).json() == current

        for name, contract in [('pricing', price), ('capacity', capacity)]:
            endpoint = target + '/' + name
            invalidated = client.get(endpoint).json()
            assert invalidated['revision'] == 1 and not invalidated['configured']
            revised = client.put(endpoint, json={**contract, 'expected_revision': 1,
                'expected_connection_version': 2, 'expected_model_version': 2}).json()
            assert revised['revision'] == 2 and revised['configured']
            assert client.post(path, json=confirmation).json() == current
            assert client.get(endpoint).json() == revised


def test_update_compatibility_preserves_omitted_fields_and_rejects_credentials(tmp_path, master_key):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'compatibility.db'}")) as client:
        wid = client.post('/api/workspaces', json={'name': 'Fixture', 'blueprint_id': 'blank'}).json()['id']
        connections = f'/api/workspaces/{wid}/model-connections'
        provider = client.post(connections, json=body()).json()
        models = f"{connections}/{provider['id']}/models"
        created = client.post(models, json={**profile(), 'image_input_enabled': True,
                                            'response_model_id': 'example-reported'}).json()
        target = models + '/' + created['id']
        update = {'expected_version': 1, 'expected_connection_version': 1, 'name': 'Updated',
                  'reasoning_effort': 'medium', 'timeout_seconds': 60}
        rejected = client.put(target, json={**update, 'response_model_id': 'test-secret-123'})
        assert rejected.status_code == 422 and 'test-secret-123' not in rejected.text
        preserved = client.put(target, json=update).json()
        assert preserved['image_input_enabled'] and preserved['response_model_id'] == 'example-reported'
        cleared = client.put(target, json={**update, 'expected_version': 2,
                                          'image_input_enabled': False, 'response_model_id': None}).json()
        assert not cleared['image_input_enabled'] and cleared['response_model_id'] is None


def test_model_profile_migration_guards_existing_rows(tmp_path, monkeypatch, master_key):
    from migration_test_helpers import assert_legacy_and_current_downgrade_guards
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    url = f"sqlite:///{tmp_path / 'model-migration.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'head')
    with TestClient(create_app(url)) as client:
        wid = client.post('/api/workspaces', json={'name': 'Fixture', 'blueprint_id': 'blank'}).json()['id']
        providers = f'/api/workspaces/{wid}/model-connections'
        provider = client.post(providers, json=body()).json()
        models = providers + '/' + provider['id'] + '/models'
        assert client.post(models, json=profile()).status_code == 201
        assert_legacy_and_current_downgrade_guards(config, 'model_profiles', 'model_connections', 'model profiles')
        assert len(client.get(models).json()['items']) == 1
