"""Projects are optional Workspace records, never inferred from Sites or Repos."""
from pathlib import Path
import sqlite3
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from agentic_company.main import create_app
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def test_project_lifecycle_is_idempotent_scoped_and_versioned(tmp_path):
    url = f"sqlite:///{tmp_path / 'projects.db'}"
    with TestClient(create_app(url)) as client:
        first = client.post('/api/workspaces', json={'name': 'Research company', 'blueprint_id': 'blank'}).json()['id']
        second = client.post('/api/workspaces', json={'name': 'Other company', 'blueprint_id': 'blank'}).json()['id']
        base = f'/api/workspaces/{first}/projects'
        payload = {'request_id': str(uuid4()), 'name': 'Market research', 'description': 'Compare suppliers'}
        created = client.post(base, json=payload)
        assert created.status_code == 201
        project = created.json()
        assert project['status'] == 'active' and project['version'] == 1
        assert 'repo' not in project and 'site' not in project and 'request_digest' not in project
        assert client.post(base, json=payload).json()['id'] == project['id']
        assert client.post(base, json={**payload, 'description': 'Different'}).status_code == 409
        assert client.get(base).json()['items'][0]['id'] == project['id']
        assert client.get(f'/api/workspaces/{second}/projects').json()['items'] == []
        assert client.get(f'/api/workspaces/{second}/projects/{project["id"]}').status_code == 404
        assert client.put(f'/api/workspaces/{second}/projects/{project["id"]}', json={
            'expected_version': 1, 'name': 'Wrong scope', 'status': 'archived'}).status_code == 404
        edited = client.put(base + '/' + project['id'], json={
            'expected_version': 1, 'name': 'Market research', 'description': 'Reviewed', 'status': 'archived'})
        assert edited.status_code == 200 and edited.json()['version'] == 2
        assert client.get(base).json()['items'] == []
        assert client.get(base, params={'include_archived': 'true'}).json()['items'][0]['status'] == 'archived'
        assert client.put(base + '/' + project['id'], json={
            'expected_version': 1, 'name': 'Stale', 'status': 'active'}).status_code == 409
        assert client.get(base + '/' + project['id']).json()['description'] == 'Reviewed'
        assert client.post(base, json={**payload, 'request_id': str(uuid4()), 'name': '  '}).status_code == 422


def test_project_roles_and_cursor_are_scoped(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, name='Other workspace')
    grant(client, token, wid, 'reader', 'viewer')
    grant(client, token, wid, 'writer', 'editor')
    reader = {'Authorization': 'Bearer ' + token('reader')}
    writer = {'Authorization': 'Bearer ' + token('writer')}
    base = f'/api/workspaces/{wid}/projects'
    payload = {'request_id': str(uuid4()), 'name': 'Internal research'}
    assert client.post(base, headers=reader, json=payload).status_code == 403
    first = client.post(base, headers=writer, json=payload)
    assert first.status_code == 201
    assert len(client.get(base, headers=reader).json()['items']) == 1
    second = client.post(base, headers=writer, json={**payload, 'request_id': str(uuid4()),
                                                     'name': 'Software delivery'})
    assert second.status_code == 201
    page = client.get(base, headers=reader, params={'limit': 1}).json()
    assert len(page['items']) == 1 and page['next_cursor']
    next_page = client.get(base, headers=reader, params={'limit': 1, 'after': page['next_cursor']}).json()
    assert len(next_page['items']) == 1 and next_page['items'][0]['id'] != page['items'][0]['id']
    assert client.put(base + '/' + first.json()['id'], headers=reader, json={
        'expected_version': 1, 'name': 'No edit', 'status': 'active'}).status_code == 403
    assert client.get(f'/api/workspaces/{other}/projects/{first.json()["id"]}', headers=reader).status_code == 403


def test_project_migration_refuses_data_bearing_downgrade(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'project-migration.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'workspace_projects')
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO workspaces "
                "(id, name, description, blueprint_id, created_at) VALUES "
                "('workspace-one', 'Company', '', 'blank', CURRENT_TIMESTAMP)"))
            connection.execute(text("INSERT INTO projects "
                "(id, workspace_id, request_key, request_digest, name, description, status, version, created_at, updated_at) "
                "VALUES ('project-one', 'workspace-one', 'request-one', :digest, 'Research', '', 'active', 1, "
                "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"), {'digest': 'a' * 64})
        with pytest.raises(RuntimeError, match='projects exist'):
            command.downgrade(config, 'task_interaction_scope_fk')
        with engine.connect() as connection:
            assert connection.execute(text('SELECT COUNT(*) FROM projects')).scalar_one() == 1
            assert connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one() == 'workspace_projects'
    finally:
        engine.dispose()


def test_project_links_group_work_without_changing_ownership_or_scope(tmp_path):
    path = tmp_path / 'project-links.db'
    url = f'sqlite:///{path}'
    with TestClient(create_app(url)) as client:
        def create_workspace(name):
            return client.post('/api/workspaces', json={'name': name, 'blueprint_id': 'blank'}).json()['id']
        first, other = create_workspace('First company'), create_workspace('Second company')
        project = client.post(f'/api/workspaces/{first}/projects', json={
            'request_id': str(uuid4()), 'name': 'Research project'}).json()
        base = f'/api/workspaces/{first}/projects/{project["id"]}'
        mission = client.post(f'/api/workspaces/{first}/missions', json={
            'objective': 'Compare supplier documents and record the decision'}).json()
        other_mission = client.post(f'/api/workspaces/{other}/missions', json={
            'objective': 'Record a separate decision in another Workspace'}).json()
        task = client.post(f'/api/workspaces/{first}/manual-tasks', json={
            'request_id': str(uuid4()), 'title': 'Review suppliers',
            'expected_result': 'A checked supplier summary', 'assign_to_self': True}).json()
        extra_task = client.post(f'/api/workspaces/{first}/manual-tasks', json={
            'request_id': str(uuid4()), 'title': 'Compare offers',
            'expected_result': 'A table of supplier offers'}).json()
        other_task = client.post(f'/api/workspaces/{other}/manual-tasks', json={
            'request_id': str(uuid4()), 'title': 'Other task',
            'expected_result': 'A result for the other Workspace'}).json()
        before = client.get(f'/api/workspaces/{first}/manual-tasks/{task["id"]}').json()
        assert client.put(base + '/missions/' + mission['id']).status_code == 200
        assert client.put(base + '/missions/' + mission['id']).status_code == 200
        assert client.put(base + '/missions/' + other_mission['id']).status_code == 404
        assert client.put(base + '/tasks/' + task['id']).status_code == 200
        assert client.put(base + '/tasks/' + extra_task['id']).status_code == 200
        assert client.put(base + '/tasks/' + other_task['id']).status_code == 404
        work = client.get(base + '/work').json()
        assert [item['id'] for item in work['missions']] == [mission['id']]
        assert {item['id'] for item in work['tasks']} == {task['id'], extra_task['id']}
        page = client.get(base + '/work', params={'limit': 1}).json()
        assert len(page['tasks']) == 1 and page['next_task_cursor']
        next_page = client.get(base + '/work', params={
            'limit': 1, 'task_after': page['next_task_cursor']}).json()
        assert len(next_page['tasks']) == 1 and next_page['tasks'][0]['id'] != page['tasks'][0]['id']
        after = client.get(f'/api/workspaces/{first}/manual-tasks/{task["id"]}').json()
        assert (after['owner_type'], after['version'], after['state']) == (
            before['owner_type'], before['version'], before['state'])
        assert client.get(f'/api/workspaces/{other}/projects/{project["id"]}/work').status_code == 404
        assert client.put(base, json={'expected_version': 1, 'name': project['name'],
                                      'status': 'archived'}).status_code == 200
        assert client.put(base + '/tasks/' + task['id']).status_code == 200
        assert client.put(base + '/tasks/' + other_task['id']).status_code == 404
        new_task = client.post(f'/api/workspaces/{first}/manual-tasks', json={
            'request_id': str(uuid4()), 'title': 'New task',
            'expected_result': 'A new project task result'}).json()
        assert client.put(base + '/tasks/' + new_task['id']).status_code == 409
        assert client.delete(base + '/tasks/' + task['id']).status_code == 204
        assert client.delete(base + '/tasks/' + task['id']).status_code == 204
        assert client.delete(base + '/tasks/' + extra_task['id']).status_code == 204
        assert client.get(base + '/work').json()['tasks'] == []

    with sqlite3.connect(path) as connection:
        connection.execute('PRAGMA foreign_keys=ON')
        assert connection.execute('PRAGMA foreign_keys').fetchone()[0] == 1
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute('INSERT INTO project_task_links '
                '(workspace_id, project_id, task_id, created_at) VALUES (?, ?, ?, CURRENT_TIMESTAMP)',
                (first, project['id'], other_task['id']))
        connection.rollback()
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute('INSERT INTO project_mission_links '
                '(workspace_id, project_id, mission_id, created_at) VALUES (?, ?, ?, CURRENT_TIMESTAMP)',
                (first, project['id'], other_mission['id']))
        connection.rollback()


def test_project_link_roles(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, 'reader', 'viewer')
    grant(client, token, wid, 'writer', 'editor')
    admin = {'Authorization': 'Bearer ' + token('admin')}
    reader = {'Authorization': 'Bearer ' + token('reader')}
    writer = {'Authorization': 'Bearer ' + token('writer')}
    project = client.post(f'/api/workspaces/{wid}/projects', headers=admin, json={
        'request_id': str(uuid4()), 'name': 'Software project'}).json()
    task = client.post(f'/api/workspaces/{wid}/manual-tasks', headers=writer, json={
        'request_id': str(uuid4()), 'title': 'Review patch',
        'expected_result': 'A documented review result'}).json()
    base = f'/api/workspaces/{wid}/projects/{project["id"]}'
    assert client.put(base + '/tasks/' + task['id'], headers=reader).status_code == 403
    assert client.put(base + '/tasks/' + task['id'], headers=writer).status_code == 200
    assert len(client.get(base + '/work', headers=reader).json()['tasks']) == 1
    assert client.delete(base + '/tasks/' + task['id'], headers=reader).status_code == 403


def test_project_link_migration_refuses_data_bearing_downgrade(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'project-link-migration.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'project_work_links')
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO workspaces "
                "(id, name, description, blueprint_id, created_at) VALUES "
                "('workspace-one', 'Company', '', 'blank', CURRENT_TIMESTAMP)"))
            connection.execute(text("INSERT INTO projects "
                "(id, workspace_id, request_key, request_digest, name, description, status, version, created_at, updated_at) "
                "VALUES ('project-one', 'workspace-one', 'request-one', :digest, 'Research', '', 'active', 1, "
                "CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"), {'digest': 'a' * 64})
            connection.execute(text("INSERT INTO project_task_links "
                "(workspace_id, project_id, task_id, created_at) VALUES "
                "('workspace-one', 'project-one', 'task-one', CURRENT_TIMESTAMP)"))
        with pytest.raises(RuntimeError, match='Project work links exist'):
            command.downgrade(config, 'workspace_projects')
        with engine.connect() as connection:
            assert connection.execute(text('SELECT version_num FROM alembic_version')).scalar_one() == 'project_work_links'
    finally:
        engine.dispose()
