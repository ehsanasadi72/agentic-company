import json
import os
from uuid import uuid4

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from agentic_company.db import ModelConnectionRow, make_session_factory
from agentic_company.main import create_app
from test_security import secured, signing_key, workspace, grant  # noqa: F401


@pytest.fixture
def master_key(tmp_path, monkeypatch):
    path = tmp_path / 'provider.key'
    path.write_bytes(Fernet.generate_key())
    os.chmod(path, 0o600)
    monkeypatch.delenv('AGENTIC_COMPANY_PROVIDER_MASTER_KEY', raising=False)
    monkeypatch.setenv('AGENTIC_COMPANY_PROVIDER_MASTER_KEY_FILE', str(path))
    return path


def body():
    return {'request_id': str(uuid4()), 'name': 'Router one', 'provider_kind': 'nine_router',
            'transport': 'openai_chat', 'base_url': 'https://models.example/v1', 'api_key': 'test-secret-123'}


def test_provider_key_is_write_only_and_lifecycle_is_scoped(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'providers.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        def create_workspace(name):
            return client.post('/api/workspaces', json={'name': name, 'blueprint_id': 'blank'}).json()['id']
        wid, other = create_workspace('One workspace'), create_workspace('Other workspace')
        base = f'/api/workspaces/{wid}/model-connections'
        payload = body()
        first = client.post(base, json=payload)
        assert first.status_code == 201
        item = first.json()
        assert item['credential_saved'] and item['connectivity'] == 'not_checked' and not item['execution_available']
        assert 'test-secret-123' not in json.dumps(item)
        assert client.post(base, json=payload).json()['id'] == item['id']
        assert client.post(base, json={**payload, 'api_key': 'different'}).status_code == 409
        assert client.post(base, json={**body(), 'name': 'Router two'}).status_code == 201
        assert len(client.get(base).json()) == 2
        assert 'test-secret-123' not in client.get(base).text
        with factory() as session:
            stored = session.get(ModelConnectionRow, item['id'])
            assert 'test-secret-123' not in stored.credential_envelope
        endpoint = base + '/' + item['id']
        assert client.post(f'/api/workspaces/{other}/model-connections/{item["id"]}/disable', json={'expected_version': 1}).status_code == 404
        replacement = {k: v for k, v in payload.items() if k != 'request_id'}
        replacement.update(expected_version=1, api_key='replacement-secret')
        changed = client.put(endpoint, json=replacement)
        assert changed.status_code == 200 and changed.json()['version'] == 2
        assert 'replacement-secret' not in changed.text
        assert client.put(endpoint, json=replacement).status_code == 409
        assert client.post(endpoint + '/disable', json={'expected_version': 2}).json()['enabled'] is False
        assert client.post(endpoint + '/enable', json={'expected_version': 3}).json()['enabled'] is True
    engine.dispose()


def test_provider_rejects_missing_or_unsafe_key_file(tmp_path, monkeypatch):
    monkeypatch.delenv('AGENTIC_COMPANY_PROVIDER_MASTER_KEY', raising=False)
    monkeypatch.delenv('AGENTIC_COMPANY_PROVIDER_MASTER_KEY_FILE', raising=False)
    with TestClient(create_app(f"sqlite:///{tmp_path / 'missing.db'}")) as client:
        wid = client.post('/api/workspaces', json={'name': 'Fixture', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{wid}/model-connections'
        assert client.post(base, json=body()).status_code == 503
        path = tmp_path / 'insecure.key'; path.write_bytes(Fernet.generate_key()); os.chmod(path, 0o644)
        monkeypatch.setenv('AGENTIC_COMPANY_PROVIDER_MASTER_KEY_FILE', str(path))
        assert client.post(base, json=body()).status_code == 503
        assert client.get(base).json() == []


def test_provider_rejects_swapped_envelope_without_exposing_key(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'swapped.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        wid = client.post('/api/workspaces', json={'name': 'Fixture', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{wid}/model-connections'
        first, second = body(), body()
        row1 = client.post(base, json=first).json()
        row2 = client.post(base, json=second).json()
        with factory.begin() as session:
            session.get(ModelConnectionRow, row1['id']).credential_envelope = session.get(ModelConnectionRow, row2['id']).credential_envelope
        replaced = {k: v for k, v in first.items() if k != 'request_id'}
        replaced['expected_version'] = 1
        response = client.put(base + '/' + row1['id'], json=replaced)
        assert response.status_code == 503 and 'test-secret-123' not in response.text
    engine.dispose()


@pytest.mark.parametrize('endpoint', ['http://example.com/v1', 'https://127.0.0.1/v1',
    'https://localhost/v1', 'https://user:secret@example.com/v1', 'https://example.com/v1?key=secret',
    'https://example.com:8443/v1', 'https://10.0.0.1/v1'])
def test_provider_rejects_unsafe_endpoint_before_saving(tmp_path, master_key, endpoint):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'endpoint.db'}")) as client:
        wid = client.post('/api/workspaces', json={'name': 'Fixture', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{wid}/model-connections'
        result = client.post(base, json={**body(), 'base_url': endpoint})
        assert result.status_code == 422 and 'test-secret-123' not in result.text
        assert client.get(base).json() == []


def test_provider_rejects_credential_embedded_in_metadata(tmp_path, master_key):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'metadata.db'}")) as client:
        wid = client.post('/api/workspaces', json={'name': 'Fixture', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{wid}/model-connections'
        for payload in ({**body(), 'base_url': 'https://models.example/test-secret-123'},
                        {**body(), 'name': 'test-secret-123'}):
            response = client.post(base, json=payload)
            assert response.status_code == 422 and 'test-secret-123' not in response.text
        assert client.get(base).json() == []


def test_provider_registry_requires_workspace_admin(secured, master_key):
    client, _, token, _ = secured
    wid = workspace(client, token)
    for role in ('viewer', 'editor', 'reviewer'):
        grant(client, token, wid, role, role)
        headers = {'Authorization': 'Bearer ' + token(role)}
        assert client.get(f'/api/workspaces/{wid}/model-connections', headers=headers).status_code == 403
        assert client.post(f'/api/workspaces/{wid}/model-connections', headers=headers, json=body()).status_code == 403
    admin = {'Authorization': 'Bearer ' + token('admin')}
    result = client.post(f'/api/workspaces/{wid}/model-connections', headers=admin, json=body())
    assert result.status_code == 201 and 'test-secret-123' not in result.text


def test_provider_migration_downgrade_does_not_discard_credentials(tmp_path, monkeypatch):
    from alembic import command
    from alembic.config import Config
    from pathlib import Path
    from sqlalchemy import create_engine, text
    url = f"sqlite:///{tmp_path / 'provider-migration.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'model_connections')
    # Exercise the historical schema directly. Current ORM models intentionally
    # include later columns that do not exist at this migration boundary.
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO model_connections "
            "(id, workspace_id, request_key, name, provider_kind, transport, base_url, "
            "credential_envelope, enabled, version, created_at) VALUES "
            "(:id, :wid, :request, 'Fixture', 'nine_router', 'openai_chat', "
            "'https://models.example/v1', 'opaque-test-envelope', 1, 1, :created)"),
            {"id": str(uuid4()), "wid": str(uuid4()), "request": str(uuid4()),
             "created": "2026-11-16T00:00:00Z"})
    with pytest.raises(RuntimeError, match='model connections'):
        command.downgrade(config, 'private_conversations')
    with engine.connect() as connection:
        assert connection.execute(text("SELECT count(*) FROM model_connections")).scalar() == 1
    engine.dispose()
