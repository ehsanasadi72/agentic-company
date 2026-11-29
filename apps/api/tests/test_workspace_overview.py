"""Overview counts follow each resource's existing Workspace and private scope."""
from uuid import uuid4

from agentic_company.db import MissionTaskRow
from test_knowledge_sources import source
from test_security import grant, secured, signing_key, workspace  # noqa: F401

EMPTY_OPERATIONAL_PREVIEW = {
    'work_projects': [], 'project_preview_truncated': False,
    'task_activity': {'in_progress': 0, 'blocked': 0},
    'sites': {'total': 0, 'items': [], 'truncated': False},
}


def test_overview_counts_only_visible_resources_and_rechecks_revoke(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, 'Other workspace')
    grant(client, token, wid, 'editor', 'editor')
    grant(client, token, wid, 'viewer', 'viewer')
    admin = {'Authorization': 'Bearer ' + token()}
    editor = {'Authorization': 'Bearer ' + token('editor')}
    viewer = {'Authorization': 'Bearer ' + token('viewer')}
    overview = f'/api/workspaces/{wid}/overview/resources'
    assert client.get(overview, headers=admin).json() == {
        'my_conversations': 0, 'standalone_tasks': 0, 'visible_knowledge_sources': 0,
        **EMPTY_OPERATIONAL_PREVIEW}
    conversations = f'/api/workspaces/{wid}/conversations'
    for headers in (admin, editor):
        response = client.post(conversations, headers=headers,
            json={'request_id': str(uuid4()), 'title': 'Private discussion', 'agent_id': None})
        assert response.status_code == 201, response.text
    task = client.post(f'/api/workspaces/{wid}/manual-tasks', headers=admin,
        json={'request_id': str(uuid4()), 'title': 'Review a draft',
              'expected_result': 'A reviewable written result'})
    assert task.status_code == 201, task.text
    knowledge = f'/api/workspaces/{wid}/knowledge/sources'
    own = client.post(knowledge, headers=admin,
        json=source('Admin private', 'private-admin-marker', 'private'))
    assert own.status_code == 201, own.text
    shared = client.post(knowledge, headers=admin,
        json=source('Shared', 'workspace-visible-marker', 'workspace'))
    assert shared.status_code == 201, shared.text
    editor_private = client.post(knowledge, headers=editor,
        json=source('Editor private', 'private-editor-marker', 'private'))
    assert editor_private.status_code == 201, editor_private.text
    assert client.get(overview, headers=admin).json() == {
        'my_conversations': 1, 'standalone_tasks': 1, 'visible_knowledge_sources': 2,
        **EMPTY_OPERATIONAL_PREVIEW}
    assert client.get(overview, headers=editor).json() == {
        'my_conversations': 1, 'standalone_tasks': 1, 'visible_knowledge_sources': 2,
        **EMPTY_OPERATIONAL_PREVIEW}
    viewer_result = client.get(overview, headers=viewer)
    assert viewer_result.json() == {
        'my_conversations': 0, 'standalone_tasks': 1, 'visible_knowledge_sources': 1,
        **EMPTY_OPERATIONAL_PREVIEW}
    assert 'private-admin-marker' not in viewer_result.text
    assert 'private-editor-marker' not in viewer_result.text
    assert client.delete(f"{knowledge}/{shared.json()['id']}?expected_version=1",
                         headers=admin).status_code == 204
    assert client.get(overview, headers=viewer).json()['visible_knowledge_sources'] == 0
    assert client.get(f'/api/workspaces/{other}/overview/resources', headers=admin).json() == {
        'my_conversations': 0, 'standalone_tasks': 0, 'visible_knowledge_sources': 0,
        **EMPTY_OPERATIONAL_PREVIEW}
    assert client.get(f'/api/workspaces/{other}/overview/resources', headers=editor).status_code == 403
    assert client.get(overview).status_code == 401


def test_overview_project_preview_keeps_many_to_many_links_in_workspace(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, 'Unrelated workspace')
    grant(client, token, wid, 'reader', 'viewer')
    admin = {'Authorization': 'Bearer ' + token()}
    reader = {'Authorization': 'Bearer ' + token('reader')}
    projects = []
    for name in ('Catalog', 'Storefront'):
        response = client.post(f'/api/workspaces/{wid}/projects', headers=admin,
            json={'request_id': str(uuid4()), 'name': name})
        assert response.status_code == 201
        projects.append(response.json()['id'])
    mission = client.post(f'/api/workspaces/{wid}/missions', headers=admin,
        json={'objective': 'Prepare a reviewable catalog draft'}).json()['id']
    task = client.post(f'/api/workspaces/{wid}/manual-tasks', headers=admin,
        json={'request_id': str(uuid4()), 'title': 'Check catalog draft',
              'expected_result': 'A reviewed draft with source evidence'}).json()['id']
    for project_id in projects:
        assert client.put(f'/api/workspaces/{wid}/projects/{project_id}/tasks/{task}', headers=admin).status_code == 200
    assert client.put(f'/api/workspaces/{wid}/projects/{projects[0]}/missions/{mission}', headers=admin).status_code == 200
    result = client.get(f'/api/workspaces/{wid}/overview/resources', headers=reader)
    assert result.status_code == 200
    preview = result.json()['work_projects']
    assert len(preview) == 2 and all(task in item['task_ids'] for item in preview)
    assert [item for item in preview if mission in item['mission_ids']][0]['id'] == projects[0]
    assert result.json()['project_preview_truncated'] is False
    assert client.get(f'/api/workspaces/{other}/overview/resources', headers=admin).json()['work_projects'] == []
    assert client.get(f'/api/workspaces/{other}/overview/resources', headers=reader).status_code == 403


def test_site_map_reports_active_registry_links_and_recorded_owners(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, 'Unrelated store company')
    grant(client, token, wid, 'reader', 'viewer')
    admin = {'Authorization': 'Bearer ' + token()}
    reader = {'Authorization': 'Bearer ' + token('reader')}
    root = f'/api/workspaces/{wid}'

    def create(path, **payload):
        response = client.post(path, json=payload, headers=admin)
        assert response.status_code == 201, response.text
        return response.json()

    site = create(root + '/sites', slug='store', name='Recorded store')
    foreign = create(f'/api/workspaces/{other}/sites', slug='store', name='Foreign store')
    environment = root + f"/sites/{site['id']}/environments"
    create(environment, slug='staging', kind='staging', origin='https://stage.shop.example.com')
    production = create(environment, slug='production', kind='production', origin='https://shop.example.com')
    assert client.patch(environment + '/' + production['id'], headers=admin,
                        json={'expected_version': 1, 'status': 'archived'}).status_code == 200

    active = create(root + '/projects', request_id=str(uuid4()), name='Storefront')
    archived = create(root + '/projects', request_id=str(uuid4()), name='Old experiment')
    for project in (active, archived):
        assert client.put(root + f"/projects/{project['id']}/sites/{site['id']}", headers=admin).status_code == 200
    assert client.put(root + f"/projects/{archived['id']}", headers=admin,
                      json={'expected_version': 1, 'status': 'archived', 'name': archived['name']}).status_code == 200
    agent = create(root + '/organization/agents', name='Catalog reviewer', role='Reviewer')
    task = create(root + '/manual-tasks', title='Verify store inventory', expected_result='Verified catalog snapshot',
                  request_id=str(uuid4()), owner_agent_id=agent['id'])
    assert client.put(root + f"/projects/{active['id']}/tasks/{task['id']}", headers=admin).status_code == 200
    mission = create(root + '/missions', objective='Create a reviewable catalog draft')
    assert client.put(root + f"/projects/{active['id']}/missions/{mission['id']}", headers=admin).status_code == 200
    with app.state.security.factory() as session:
        session.get(MissionTaskRow, task['id']).state = 'human_in_progress'
        session.add(MissionTaskRow(workspace_id=wid, mission_id=mission['id'], task_key='fixture',
                                   title='Review a blocked variation', expected_result='Validation recorded',
                                   owner_agent_id=agent['id'], state='blocked'))
        session.commit()

    response = client.get(root + '/overview/resources', headers=reader)
    assert response.status_code == 200
    data = response.json()
    assert data['task_activity'] == {'in_progress': 1, 'blocked': 1}
    assert data['sites'] == {'total': 1, 'truncated': False, 'items': [{
        'id': site['id'], 'name': site['name'], 'staging_count': 1, 'production_count': 0,
        'projects': [{'id': active['id'], 'name': active['name'], 'agents': [{'id': agent['id'], 'name': agent['name']}]}],
    }]}
    assert [project['id'] for project in data['work_projects']] == [active['id']]
    assert foreign['id'] not in response.text
    assert 'https://' not in response.text
    assert client.get(f'/api/workspaces/{other}/overview/resources', headers=reader).status_code == 403
