from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.main import create_app
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def test_private_conversation_messages_are_durable_and_idempotent(tmp_path):
    url = f"sqlite:///{tmp_path / 'chat.db'}"
    with TestClient(create_app(url)) as client:
        w = client.post('/api/workspaces', json={'name': 'Research lab', 'blueprint_id': 'blank'}).json()['id']
        other = client.post('/api/workspaces', json={'name': 'Other lab', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{w}/conversations'
        initial = {'request_id': str(uuid4()), 'title': 'Research discussion'}
        result = client.post(base, json=initial)
        assert result.status_code == 201 and result.json()['response_available'] is False
        cid = result.json()['id']
        assert client.get(f'{base}/{cid}').json()['title'] == 'Research discussion'
        assert client.post(base, json=initial).json()['id'] == cid
        assert client.post(base, json={**initial, 'title': 'Different discussion'}).status_code == 409
        assert client.post(base, json={'request_id': str(uuid4()), 'title': 'Unavailable agent', 'agent_id': str(uuid4())}).status_code == 409
        messages = base + '/' + cid + '/messages'
        data = {'request_id': str(uuid4()), 'content': 'A real message'}
        first = client.post(messages, json=data)
        assert first.status_code == 201 and first.json()['sequence'] == 1 and first.json()['role'] == 'user'
        assert client.post(messages, json=data).json()['id'] == first.json()['id']
        assert client.post(messages, json={**data, 'content': 'Different text'}).status_code == 409
        assert client.post(messages, json={'request_id': str(uuid4()), 'content': 'Second message'}).json()['sequence'] == 2
        page = client.get(messages, params={'limit': 1}).json()
        assert page['next_cursor'] == 1 and page['items'][0]['content'] == data['content']
        assert client.get(messages, params={'limit': 1, 'after': page['next_cursor']}).json()['items'][0]['sequence'] == 2
        assert client.get(f'/api/workspaces/{other}/conversations/{cid}/messages').status_code == 404
        assert client.get(f'/api/workspaces/{other}/conversations/{cid}').status_code == 404
    with TestClient(create_app(url)) as client:
        assert len(client.get(messages).json()['items']) == 2


def test_private_conversation_requires_owner_and_current_workspace_membership(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, 'alice', 'editor')
    grant(client, token, wid, 'bob', 'editor')
    headers = lambda subject: {'Authorization': 'Bearer ' + token(subject)}
    base = f'/api/workspaces/{wid}/conversations'
    created = client.post(base, headers=headers('alice'), json={'request_id': str(uuid4()), 'title': 'Private'})
    assert created.status_code == 201
    cid = created.json()['id']
    messages = base + '/' + cid + '/messages'
    assert client.post(messages, headers=headers('alice'), json={'request_id': str(uuid4()), 'content': 'Private note'}).status_code == 201
    assert client.get(base, headers=headers('bob')).json()['items'] == []
    assert client.get(f'{base}/{cid}', headers=headers('bob')).status_code == 404
    assert client.get(f'{base}/{cid}', headers=headers('admin')).status_code == 404
    assert client.get(messages, headers=headers('bob')).status_code == 404
    assert client.get(messages, headers=headers('admin')).status_code == 404
    assert client.post(messages, headers=headers('bob'), json={'request_id': str(uuid4()), 'content': 'Not allowed'}).status_code == 404
    principal_id = grant(client, token, wid, 'alice', 'viewer')
    assert client.get(messages, headers=headers('alice')).status_code == 200
    assert client.get(f'{base}/{cid}', headers=headers('alice')).status_code == 200
    assert client.post(messages, headers=headers('alice'), json={'request_id': str(uuid4()), 'content': 'No edit'}).status_code == 403
    removed = client.delete(f'/api/workspaces/{wid}/members/{principal_id}', headers=headers('admin'))
    assert removed.status_code in (200, 204)
    assert client.get(messages, headers=headers('alice')).status_code == 403
    assert client.get(f'{base}/{cid}', headers=headers('alice')).status_code == 403
