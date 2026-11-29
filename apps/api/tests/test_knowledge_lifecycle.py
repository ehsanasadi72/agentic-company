"""Current-source exports and transactional rebuilds preserve scope and revocation."""
import hashlib
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError, OperationalError

from agentic_company.db import KnowledgeChunkRow, KnowledgeRevisionRow, KnowledgeSourceRow, make_session_factory
from agentic_company.main import create_app
from test_knowledge_sources import source
from test_security import grant, secured, signing_key, workspace  # noqa: F401


@pytest.fixture
def lifecycle(tmp_path):
    url = f"sqlite:///{tmp_path / 'lifecycle.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        wid = client.post('/api/workspaces', json={'name': 'Knowledge', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{wid}/knowledge/sources'
        created = client.post(base, json=source(content='Sample product SKU-42', visibility='workspace')).json()
        try:
            yield client, wid, base, created, factory
        finally:
            engine.dispose()


def pinned(version=1, revision=1):
    return {'expected_version': version, 'expected_revision': revision}


def test_export_contains_only_current_revision_and_safe_metadata(lifecycle):
    client, _, base, doc, _ = lifecycle
    path = f"{base}/{doc['id']}"
    content = 'Current review 😀 SKU-99'
    assert client.post(path + '/revisions', json={'request_id': str(uuid4()),
        'expected_version': 1, 'content': content}).status_code == 201
    assert client.get(path + '/export', params=pinned()).status_code == 409
    response = client.get(path + '/export', params=pinned(2, 2))
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'private, no-store'
    assert response.headers['x-content-type-options'] == 'nosniff'
    assert response.headers['content-disposition'] == f'attachment; filename="knowledge-{doc["id"]}-r2.json"'
    body = response.json()
    assert body['schema'] == 'agentic-company-knowledge-source-v1'
    assert set(body) == {'schema', 'source', 'revision'}
    assert set(body['source']) == {'id', 'workspace_id', 'title', 'format', 'visibility', 'version', 'current_revision'}
    assert set(body['revision']) == {'number', 'content_sha256', 'parser_version', 'content'}
    assert body['revision']['content'] == content
    assert body['revision']['content_sha256'] == hashlib.sha256(content.encode()).hexdigest()
    assert 'SKU-42' not in response.text


def test_rebuild_restores_current_index_without_touching_other_sources_or_citations(lifecycle):
    client, wid, base, doc, factory = lifecycle
    sid = doc['id']
    search = f'/api/workspaces/{wid}/knowledge/search'
    claim = client.get(search, params={'q': 'SKU-42'}).json()['items'][0]
    other = client.post(base, json=source(content='Unrelated SKU-88')).json()
    with factory.begin() as session:
        session.execute(delete(KnowledgeChunkRow).where(KnowledgeChunkRow.source_id == sid))
        session.get(KnowledgeSourceRow, sid).indexed_revision = None
        other_rows = [row.id for row in session.scalars(select(KnowledgeChunkRow).where(
            KnowledgeChunkRow.source_id == other['id']))]
    assert client.get(search, params={'q': 'SKU-42'}).status_code == 503
    first = client.post(f'{base}/{sid}/reindex', json=pinned())
    second = client.post(f'{base}/{sid}/reindex', json=pinned())
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json()
    assert first.json()['indexed_revision'] == first.json()['chunk_count'] == 1
    latest = client.get(search, params={'q': 'SKU-42'}).json()['items'][0]
    assert latest['quote'] == claim['quote'] and latest['content_sha256'] == claim['content_sha256']
    with factory() as session:
        assert session.query(KnowledgeRevisionRow).filter_by(source_id=sid).count() == 1
        assert session.query(KnowledgeChunkRow).filter_by(source_id=sid).count() == 1
        assert session.get(KnowledgeSourceRow, sid).version == 1
        assert [row.id for row in session.scalars(select(KnowledgeChunkRow).where(
            KnowledgeChunkRow.source_id == other['id']))] == other_rows
    citation = {key: claim[key] for key in ('source_id','revision','content_sha256','start','end','quote')}
    assert client.post(f'/api/workspaces/{wid}/knowledge/citations/verify', json=citation).json()['verified']


def test_revision_drift_and_revocation_cannot_resurrect_old_text(lifecycle):
    client, wid, base, doc, factory = lifecycle
    path = f"{base}/{doc['id']}"
    assert client.post(path + '/revisions', json={'request_id': str(uuid4()),
        'expected_version': 1, 'content': 'New SKU-88'}).status_code == 201
    for bad in (pinned(), pinned(2, 1), pinned(1, 2)):
        assert client.post(path + '/reindex', json=bad).status_code == 409
    assert client.post(path + '/reindex', json=pinned(2, 2)).status_code == 200
    assert client.get(f'/api/workspaces/{wid}/knowledge/search', params={'q': 'SKU-42'}).json()['items'] == []
    assert client.delete(path, params={'expected_version': 2}).status_code == 204
    assert client.post(path + '/reindex', json=pinned(3, 2)).status_code == 404
    assert client.get(path + '/export', params=pinned(3, 2)).status_code == 404
    with factory() as session:
        assert session.query(KnowledgeChunkRow).filter_by(source_id=doc['id']).count() == 0


def test_invalid_original_digest_cannot_be_exported_or_reindexed(lifecycle):
    client, _, base, doc, factory = lifecycle
    sid = doc['id']
    with factory.begin() as session:
        session.query(KnowledgeRevisionRow).filter_by(source_id=sid).one().content = 'Undetected change'
        original_ids = [row.id for row in session.query(KnowledgeChunkRow).filter_by(source_id=sid)]
    for method, suffix in (('GET', '/export'), ('POST', '/reindex')):
        response = client.get(f'{base}/{sid}'+suffix, params=pinned()) if method == 'GET' else client.post(
            f'{base}/{sid}'+suffix, json=pinned())
        assert response.status_code == 503 and 'Undetected change' not in response.text
    with factory() as session:
        assert [row.id for row in session.query(KnowledgeChunkRow).filter_by(source_id=sid)] == original_ids


@pytest.mark.parametrize('kind,status', [(IntegrityError, 409), (OperationalError, 503)])
def test_rebuild_error_rolls_back_deleted_chunks(lifecycle, monkeypatch, kind, status):
    import agentic_company.knowledge_lifecycle as module
    client, wid, base, doc, factory = lifecycle
    original = module.replace_current_chunks

    def failure(*args):
        original(*args)
        raise kind('private statement', {}, Exception('private storage details'))

    monkeypatch.setattr(module, 'replace_current_chunks', failure)
    response = client.post(f'{base}/{doc["id"]}/reindex', json=pinned())
    assert response.status_code == status and 'private' not in response.text
    assert client.get(f'/api/workspaces/{wid}/knowledge/search', params={'q': 'SKU-42'}).json()['items']
    with factory() as session:
        assert session.query(KnowledgeChunkRow).filter_by(source_id=doc['id']).count() == 1


def test_existing_workspace_and_owner_permissions_also_apply_to_exports_and_rebuilds(secured):
    client, _, token, _ = secured
    wid, other = workspace(client, token), workspace(client, token, 'Other')
    grant(client, token, wid, 'viewer', 'viewer')
    grant(client, token, wid, 'editor', 'editor')
    admin = {'Authorization': 'Bearer ' + token()}
    viewer = {'Authorization': 'Bearer ' + token('viewer')}
    editor = {'Authorization': 'Bearer ' + token('editor')}
    base = f'/api/workspaces/{wid}/knowledge/sources'
    private = client.post(base, headers=admin, json=source(content='Private fact')).json()['id']
    shared = client.post(base, headers=admin, json=source(content='Shared fact', visibility='workspace')).json()['id']
    assert client.get(f'{base}/{private}/export', params=pinned(), headers=viewer).status_code == 404
    assert client.get(f'{base}/{shared}/export', params=pinned(), headers=viewer).status_code == 200
    assert client.post(f'{base}/{shared}/reindex', json=pinned(), headers=viewer).status_code == 403
    assert client.post(f'{base}/{shared}/reindex', json=pinned(), headers=editor).status_code == 404
    assert client.post(f'{base}/{shared}/reindex', json=pinned(), headers=admin).status_code == 200
    wrong = f'/api/workspaces/{other}/knowledge/sources/{shared}'
    assert client.get(wrong + '/export', params=pinned(), headers=admin).status_code == 404
    assert client.post(wrong + '/reindex', json=pinned(), headers=admin).status_code == 404
    assert client.get(wrong + '/export', params=pinned(), headers=viewer).status_code == 403


@pytest.mark.parametrize('payload', [{}, {'expected_version': True, 'expected_revision': 1},
    {'expected_version': 1, 'expected_revision': 0}, {**pinned(), 'content': 'Unallowed write'}])
def test_rebuild_requires_only_strict_pinned_identity(lifecycle, payload):
    client, _, base, doc, _ = lifecycle
    assert client.post(f'{base}/{doc["id"]}/reindex', json=payload).status_code == 422
