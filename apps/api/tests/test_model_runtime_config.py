import json

import pytest
from fastapi.testclient import TestClient

from agentic_company.db import AgentModelBindingRow, AgentProfileRow, ModelConnectionRow, ModelProfileRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.model_runtime_config import ModelResolutionError, resolve_agent_model
from test_model_connections import master_key, body  # noqa: F401
from test_model_profiles import profile


def test_model_resolution_is_scoped_secret_safe_and_fails_closed(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'resolve.db'}"
    with TestClient(create_app(url)) as client:
        def new_workspace(name):
            return client.post('/api/workspaces', json={'name': name, 'blueprint_id': 'blank'}).json()['id']
        wid, other = new_workspace('One workspace'), new_workspace('Other workspace')
        agent = client.post(f'/api/workspaces/{wid}/organization/agents', json={'name': 'Worker', 'role': 'Tester'}).json()
        base = f'/api/workspaces/{wid}/model-connections'
        provider = client.post(base, json=body()).json()
        model = client.post(base + '/' + provider['id'] + '/models', json=profile()).json()
        binding = base + '/agent-bindings/' + agent['id']
        assert client.put(binding, json={'expected_version': 0, 'model_id': model['id'],
            'expected_connection_version': 1, 'expected_model_version': 1}).status_code == 200
        engine, factory = make_session_factory(url)
        with factory() as session:
            resolved = resolve_agent_model(session, wid, agent['id'])
            assert resolved.api_key == 'test-secret-123'
            assert resolved.profile_id == model['id'] and resolved.binding_version == 1
            assert 'test-secret-123' not in repr(resolved)
            assert 'test-secret-123' not in json.dumps(resolved.public_snapshot())
            assert 'base_url' not in resolved.public_snapshot()
            with pytest.raises(ModelResolutionError, match='AGENT_NOT_FOUND'):
                resolve_agent_model(session, other, agent['id'])
        def check(row_type, row_id, field, bad, code):
            with factory() as session:
                row = session.get(row_type, row_id); original = getattr(row, field); setattr(row, field, bad); session.commit()
                with pytest.raises(ModelResolutionError, match=code):
                    resolve_agent_model(session, wid, agent['id'])
                setattr(row, field, original); session.commit()
        check(AgentProfileRow, agent['id'], 'enabled', False, 'AGENT_DISABLED')
        check(AgentModelBindingRow, agent['id'], 'model_id', None, 'MODEL_NOT_CONFIGURED')
        check(AgentModelBindingRow, agent['id'], 'workspace_id', other, 'MODEL_NOT_CONFIGURED')
        check(ModelProfileRow, model['id'], 'workspace_id', other, 'MODEL_NOT_CONFIGURED')
        check(ModelProfileRow, model['id'], 'enabled', False, 'MODEL_DISABLED')
        check(ModelProfileRow, model['id'], 'timeout_seconds', 999, 'MODEL_INVALID')
        check(ModelConnectionRow, provider['id'], 'workspace_id', other, 'CONNECTION_NOT_CONFIGURED')
        check(ModelConnectionRow, provider['id'], 'enabled', False, 'CONNECTION_DISABLED')
        check(ModelConnectionRow, provider['id'], 'transport', 'unsupported', 'TRANSPORT_UNSUPPORTED')
        check(ModelConnectionRow, provider['id'], 'base_url', 'http://localhost', 'CONNECTION_INVALID')
        check(ModelConnectionRow, provider['id'], 'credential_envelope', 'tampered', 'CREDENTIAL_UNAVAILABLE')
        engine.dispose()
