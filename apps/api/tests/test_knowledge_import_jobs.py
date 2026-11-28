"""Durable imports publish only a result from the current authorized claim."""

from uuid import uuid4

from fastapi.testclient import TestClient

from agentic_company.artifact_parsers import extract_artifact
from agentic_company.knowledge_import_jobs import _claim, _finish, process_one_import
from agentic_company.main import create_app
from test_managed_artifacts import upload


def test_import_queue_publishes_once_and_drops_a_cancelled_claim(tmp_path, monkeypatch):
    async def manual_processing(_factory, _settings, stop):
        await stop.wait()

    monkeypatch.setattr("agentic_company.main.run_knowledge_imports", manual_processing)
    app = create_app(f"sqlite:///{tmp_path / 'imports.db'}")
    security = app.state.security
    with TestClient(app) as client:
        wid = client.post('/api/workspaces', json={'name': 'Catalog', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{wid}/knowledge'
        jobs = base + '/import-jobs'
        doc = upload(client, wid, data=b'SKU-27 is ready.').json()
        body = {'request_id': str(uuid4()), 'artifact_id': doc['id'], 'title': 'Catalog import'}
        queued = client.post(jobs, json=body)
        assert queued.status_code == 202, queued.text
        request = queued.json()
        assert request['state'] == 'queued' and request['source_id'] is None
        assert client.post(jobs, json=body).json()['id'] == request['id']
        assert client.post(jobs, json={**body, 'title': 'Changed title'}).status_code == 409
        assert process_one_import(security.factory, security.settings)
        result = client.get(jobs).json()['items'][0]
        assert result['state'] == 'completed' and result['attempts'] == 1
        hits = client.get(base + '/search', params={'q': 'SKU-27'}).json()['items']
        assert [hit['source_id'] for hit in hits] == [result['source_id']]
        assert not process_one_import(security.factory, security.settings)

        cancelled_artifact = upload(client, wid, data=b'SKU-77 should never be published.').json()
        other = client.post(jobs, json={**body, 'request_id': str(uuid4()),
                                      'artifact_id': cancelled_artifact['id']}).json()
        job_id, token, content, media_type = _claim(security.factory, security.settings)
        assert job_id == other['id']
        assert client.post(jobs + '/' + job_id + '/cancel').json()['state'] == 'cancelled'
        _finish(security.factory, security.settings, job_id, token, extract_artifact(content, media_type), None)
        assert client.get(base + '/search', params={'q': 'SKU-77'}).json()['items'] == []
        saved = next(row for row in client.get(jobs).json()['items'] if row['id'] == job_id)
        assert saved['state'] == 'cancelled' and saved['source_id'] is None
