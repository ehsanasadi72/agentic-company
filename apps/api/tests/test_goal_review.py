"""Review requires independent Workspace authority and current shared evidence."""

from uuid import uuid4

from test_goals import goal_payload
from test_knowledge_sources import source
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_progress_tracks_only_latest_report_and_current_review(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, 'Another workspace')
    grant(client, token, wid, 'reporter', 'editor')
    grant(client, token, wid, 'independent', 'reviewer')
    grant(client, token, wid, 'reader', 'viewer')

    def headers(subject):
        return {'Authorization': 'Bearer ' + token(subject)}

    admin = headers('admin')
    reporter = headers('reporter')
    reviewer = headers('independent')
    reader = headers('reader')
    base = f'/api/workspaces/{wid}'
    gid = client.post(base + '/goals', headers=reporter, json=goal_payload()).json()['id']
    goal = f'{base}/goals/{gid}'

    def report(value, actor=reporter):
        response = client.post(goal + '/observations', headers=actor, json={
            'request_id': str(uuid4()), 'measured_value': value, 'evidence_note': 'Measured from the recorded sample.'})
        assert response.status_code == 201, response.text
        return response.json()['id']

    def claim(term):
        hit = client.get(base + '/knowledge/search', headers=admin, params={'q': term}).json()['items'][0]
        return {key: hit[key] for key in ('source_id', 'revision', 'content_sha256', 'start', 'end', 'quote')}

    def status():
        return client.get(goal + '/progress', headers=reader).json()

    knowledge = base + '/knowledge/sources'
    sid = client.post(knowledge, headers=admin, json=source('Shared report', 'Measured value: 10.875.', 'workspace')).json()['id']
    client.post(knowledge, headers=admin, json=source('Private report', 'Private marker at 10.875.', 'private'))
    oid = report('10.875')
    route = f'{goal}/observations/{oid}/reviews'
    assert status()['review_state'] == 'awaiting_review' and status()['progress_percent'] is None
    body = {'request_id': str(uuid4()), 'expected_review_version': 0, 'verdict': 'accepted',
            'reason': 'I verified the recorded sample and the reported value.', 'citation': claim('Measured value')}
    assert client.post(route, headers=reader, json=body).status_code == 403
    assert client.post(route, headers=reporter, json=body).status_code == 403
    assert client.post(route, headers=reviewer, json={**body, 'citation': claim('Private marker')}).status_code == 404
    accepted = client.post(route, headers=reviewer, json=body)
    assert accepted.status_code == 201, accepted.text
    assert accepted.json()['review_version'] == 1 and status()['progress_percent'] == '50.00'
    assert client.post(route, headers=reviewer, json=body).json()['review_version'] == 1
    assert client.post(route, headers=reviewer, json={**body, 'request_id': str(uuid4())}).status_code == 409
    assert client.post(route, headers=reviewer, json={**body, 'reason': 'Different reason for the original request.'}).status_code == 409
    assert client.get(route.replace(wid, other), headers=admin).status_code == 404

    changed = client.post(f'{knowledge}/{sid}/revisions', headers=admin, json={
        'request_id': str(uuid4()), 'expected_version': 1, 'content': 'The reporting sample was amended.'})
    assert changed.status_code == 201, changed.text
    assert status()['review_state'] == 'evidence_stale' and status()['progress_percent'] is None
    assert client.get(route, headers=reader).json()['items'][0]['citation'] is None
    rejected = client.post(route, headers=reviewer, json={**body, 'request_id': str(uuid4()),
        'expected_review_version': 1, 'verdict': 'rejected', 'citation': None})
    assert rejected.status_code == 201, rejected.text
    assert status()['review_state'] == 'rejected'
    assert [row['review_version'] for row in client.get(route, headers=reader).json()['items']] == [2, 1]

    newest = report('9.25', admin)
    assert status()['observation_id'] == newest and status()['progress_percent'] is None
    self_review = f'{goal}/observations/{newest}/reviews'
    assert client.post(self_review, headers=admin, json={**body, 'verdict': 'rejected', 'citation': None}).status_code == 403
