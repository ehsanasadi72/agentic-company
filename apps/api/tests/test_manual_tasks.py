from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select

from agentic_company.db import MissionTaskEventRow, make_session_factory
from agentic_company.main import create_app
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def test_manual_tasks_are_durable_scoped_and_idempotent(tmp_path):
    url = f"sqlite:///{tmp_path / 'manual.db'}"
    engine, factory = make_session_factory(url)
    with TestClient(create_app(url)) as client:
        def workspace(name):
            return client.post('/api/workspaces', json={'name': name, 'blueprint_id': 'blank'}).json()['id']
        first, second = workspace('First team'), workspace('Second team')
        base = f'/api/workspaces/{first}/manual-tasks'
        body = {'request_id': str(uuid4()), 'title': 'Review catalog',
                'expected_result': 'A reviewed catalog summary'}
        created = client.post(base, json=body)
        assert created.status_code == 201
        task = created.json()
        assert task['state'] == 'pending' and task['execution_available'] is False
        assert client.post(base, json=body).json()['id'] == task['id']
        assert client.post(base, json={**body, 'title': 'Different title'}).status_code == 409
        assert client.get(base + '/' + task['id']).json()['id'] == task['id']
        assert client.get(f'/api/workspaces/{second}/manual-tasks/{task["id"]}').status_code == 404
        assert client.get(f'/api/workspaces/{second}/manual-tasks').json()['items'] == []
        assert client.post(base, json={**body, 'request_id': str(uuid4()),
            'owner_agent_id': str(uuid4())}).status_code == 409
        second_task = client.post(base, json={**body, 'request_id': str(uuid4())})
        assert second_task.status_code == 201
        page = client.get(base, params={'limit': 1}).json()
        assert len(page['items']) == 1 and page['next_cursor']
        page2 = client.get(base, params={'limit': 1, 'after': page['next_cursor']}).json()
        assert len(page2['items']) == 1 and page2['items'][0]['id'] != page['items'][0]['id']
        edited = client.put(base + '/' + task['id'], json={'expected_version': 1,
            'title': 'Updated catalog', 'expected_result': 'A newly reviewed catalog summary', 'owner_agent_id': None})
        assert edited.status_code == 200 and edited.json()['version'] == 2
        assert client.put(base + '/' + task['id'], json={'expected_version': 1,
            'title': 'Stale title', 'expected_result': 'A stale catalog summary', 'owner_agent_id': None}).status_code == 409
        replay = client.post(base, json=body)
        assert replay.status_code == 201 and replay.json()['id'] == task['id']
        assert replay.json()['title'] == 'Updated catalog'
        assert client.put(f'/api/workspaces/{second}/manual-tasks/{task["id"]}', json={
            'expected_version': 2, 'title': 'Unauthorized edit', 'expected_result': 'Another expected result'}).status_code == 404
        with factory() as session:
            events = list(session.scalars(select(MissionTaskEventRow).where(MissionTaskEventRow.task_id == task['id'])))
            assert {item.event_kind for item in events} == {'manual_created', 'manual_updated'}
    engine.dispose()


def test_manual_task_roles_and_workspace_isolation(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, name='Other workspace')
    grant(client, token, wid, 'reader', 'viewer')
    grant(client, token, wid, 'writer', 'editor')
    base = f'/api/workspaces/{wid}/manual-tasks'
    body = {'request_id': str(uuid4()), 'title': 'Review documents',
            'expected_result': 'A documented summary'}
    headers = lambda subject: {'Authorization': 'Bearer ' + token(subject)}
    assert client.post(base, headers=headers('reader'), json=body).status_code == 403
    created = client.post(base, headers=headers('writer'), json=body)
    assert created.status_code == 201
    assert len(client.get(base, headers=headers('reader')).json()['items']) == 1
    assert client.put(base + '/' + created.json()['id'], headers=headers('reader'), json={
        'expected_version': 1, 'title': 'No permission', 'expected_result': 'No permission to update'}).status_code == 403
    assert client.get(f'/api/workspaces/{other}/manual-tasks/{created.json()["id"]}',
                      headers=headers('reader')).status_code == 403


def test_human_and_agent_owners_are_mutually_exclusive_and_scoped(secured):
    client, _, token, _ = secured
    wid = workspace(client, token)
    grant(client, token, wid, 'writer', 'editor')
    grant(client, token, wid, 'reader', 'viewer')
    writer = {'Authorization': 'Bearer ' + token('writer')}
    reader = {'Authorization': 'Bearer ' + token('reader')}
    admin = {'Authorization': 'Bearer ' + token('admin')}
    base = f'/api/workspaces/{wid}/manual-tasks'
    payload = {'request_id': str(uuid4()), 'title': 'Review work',
               'expected_result': 'A verified work summary', 'assign_to_self': True}
    task = client.post(base, headers=writer, json=payload)
    assert task.status_code == 201 and task.json()['owner_type'] == 'human'
    assert task.json()['owner_is_current_user'] and task.json()['owner_agent_id'] is None
    assert 'owner_principal_id' not in task.json()
    assert client.get(base + '/' + task.json()['id'], headers=reader).json()['owner_is_current_user'] is False
    assert client.post(base, headers=writer, json=payload).json()['id'] == task.json()['id']
    assert client.post(base, headers=admin, json=payload).status_code == 409
    agent = client.post(f'/api/workspaces/{wid}/organization/agents', headers=admin,
                        json={'name':'Worker','role':'Assistant'}).json()
    path = base + '/' + task.json()['id']
    change = {'expected_version':1,'title':'Review work','expected_result':'A verified work summary',
              'owner_agent_id':agent['id'], 'assign_to_self':False}
    assigned = client.put(path, headers=writer, json=change)
    assert assigned.status_code == 200 and assigned.json()['owner_type'] == 'agent'
    assert not assigned.json()['owner_is_current_user']
    assert client.put(path, headers=writer, json=change).status_code == 409
    assert client.put(path, headers=writer, json={**change,'expected_version':2,'assign_to_self':True}).status_code == 422
    mine = client.put(path, headers=writer, json={**change,'expected_version':2,'owner_agent_id':None,'assign_to_self':True})
    assert mine.json()['owner_type'] == 'human' and mine.json()['owner_is_current_user']
    # Older clients omitting the new field preserve an existing human owner.
    legacy = client.put(path, headers=writer, json={'expected_version':3,'title':'Updated work',
                        'expected_result':'A verified updated summary','owner_agent_id':None})
    assert legacy.json()['owner_type'] == 'human' and legacy.json()['owner_is_current_user']
    assert client.put(path, headers=writer, json={'expected_version':4,'title':'Updated work',
        'expected_result':'A verified updated summary','owner_principal_id':'someone-else'}).status_code == 422


def test_human_owner_migration_refuses_data_loss(tmp_path, monkeypatch):
    from pathlib import Path
    import pytest
    from alembic import command
    from alembic.config import Config
    url=f"sqlite:///{tmp_path / 'owner-migration.db'}"
    monkeypatch.setenv('DATABASE_URL',url)
    config=Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config,'manual_task_human_owner')
    from sqlalchemy import text
    engine,_=make_session_factory(url)
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO mission_tasks (id, workspace_id, task_key, title, expected_result, owner_principal_id, state, attempts, version, created_at, updated_at) VALUES (:id, :wid, 'fixture', 'Manual work', 'A verified useful result', 'local-operator', 'pending', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"), {'id':str(uuid4()),'wid':str(uuid4())})
    with pytest.raises(RuntimeError,match='human task owners'):command.downgrade(config,'conversation_turns')
    with engine.connect() as connection:
        assert connection.execute(text('SELECT owner_principal_id FROM mission_tasks')).scalar_one()=='local-operator'
    engine.dispose()


def test_priority_and_due_date_are_versioned_and_legacy_safe(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'planning.db'}")) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/manual-tasks'
        payload={'request_id':str(uuid4()),'title':'Plan release','expected_result':'A reviewed release plan',
                 'priority':'high','due_on':'2027-03-21'}
        task=client.post(base,json=payload)
        assert task.status_code==201 and task.json()['priority']=='high' and task.json()['due_on']=='2027-03-21'
        assert client.post(base,json=payload).json()['id']==task.json()['id']
        assert client.post(base,json={**payload,'priority':'low'}).status_code==409
        assert client.post(base,json={**payload,'request_id':str(uuid4()),'due_on':'2027-02-29'}).status_code==422
        assert client.post(base,json={**payload,'request_id':str(uuid4()),'due_on':1800000000}).status_code==422
        assert client.post(base,json={**payload,'request_id':str(uuid4()),'priority':'critical'}).status_code==422
        target=base+'/'+task.json()['id']
        legacy=client.put(target,json={'expected_version':1,'title':'Updated release',
            'expected_result':'A verified release plan','owner_agent_id':None})
        assert legacy.status_code==200 and legacy.json()['priority']=='high' and legacy.json()['due_on']=='2027-03-21'
        changed=client.put(target,json={'expected_version':2,'title':'Updated release',
            'expected_result':'A verified release plan','priority':'normal','due_on':None})
        assert changed.json()['priority']=='normal' and changed.json()['due_on'] is None
        assert client.put(target,json={'expected_version':2,'title':'Stale release',
            'expected_result':'A stale release plan','priority':'urgent'}).status_code==409


def test_task_planning_migration_refuses_data_loss(tmp_path,monkeypatch):
    from pathlib import Path
    import pytest
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text
    url=f"sqlite:///{tmp_path / 'planning-migration.db'}";monkeypatch.setenv('DATABASE_URL',url)
    config=Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'));command.upgrade(config,'head')
    with TestClient(create_app(url)) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/manual-tasks'
        assert client.post(base,json={'request_id':str(uuid4()),'title':'Task fixture',
            'expected_result':'A verified useful result','priority':'urgent'}).status_code==201
        with pytest.raises(RuntimeError,match='application data exists'):command.downgrade(config,'manual_task_human_owner')
        engine=create_engine(url)
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT priority FROM mission_tasks WHERE title='Task fixture'"))=='urgent'
        engine.dispose()


def test_original_planning_revision_also_preserves_non_default_fields(tmp_path, monkeypatch):
    from pathlib import Path
    import pytest
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text
    from agentic_company.manual_tasks import request_digest
    url = f"sqlite:///{tmp_path / 'original-planning.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'manual_task_planning')
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO workspaces (id,name,description,blueprint_id,created_at) "
                "VALUES ('w','Synthetic workspace','','blank',CURRENT_TIMESTAMP)"))
            connection.execute(text("INSERT INTO mission_tasks "
                "(id,workspace_id,task_key,title,expected_result,request_key,request_sha256,"
                "owner_principal_id,priority,state,attempts,version,created_at,updated_at) VALUES "
                "('task','w','manual-task','Task','Result','request',:digest,'fixture-human','urgent',"
                "'pending',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"),
                {'digest': request_digest('Task', 'Result', None, 'fixture-human', priority='urgent')})
        with pytest.raises(RuntimeError, match='task planning fields'):
            command.downgrade(config, 'manual_task_human_owner')
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT priority FROM mission_tasks WHERE id='task'")) == 'urgent'
            assert connection.scalar(text('SELECT version_num FROM alembic_version')) == 'manual_task_planning'
    finally:
        engine.dispose()


def test_task_filters_are_scoped_paginated_and_literal(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'filters.db'}")) as client:
        def wid(name):return client.post('/api/workspaces',json={'name':name,'blueprint_id':'blank'}).json()['id']
        one,two=wid('One workspace'),wid('Other workspace')
        base=f'/api/workspaces/{one}/manual-tasks'
        def create(title,**fields):
            data={'request_id':str(uuid4()),'title':title,'expected_result':'A useful verified result',**fields}
            response=client.post(base,json=data);assert response.status_code==201;return response.json()
        first=create('Catalog review 100% review',priority='high',due_on='2027-03-21',assign_to_self=True)
        second=create('Catalog review second',priority='high',due_on='2027-03-20',assign_to_self=True)
        create('Normal task')
        assert client.post(f'/api/workspaces/{two}/manual-tasks',json={'request_id':str(uuid4()),
            'title':'Catalog review outsider','expected_result':'A verified other result','priority':'high'}).status_code==201
        page=client.get(base,params={'priority':'high','owner':'mine','due_before':'2027-03-21','q':'review','limit':1}).json()
        assert len(page['items'])==1 and page['next_cursor']
        page2=client.get(base,params={'priority':'high','owner':'mine','due_before':'2027-03-21','q':'review',
                                      'limit':1,'after':page['next_cursor']}).json()
        assert {page['items'][0]['id'],page2['items'][0]['id']}=={first['id'],second['id']}
        assert len(client.get(base,params={'q':'100%'}).json()['items'])==1
        assert client.get(base,params={'q':'%'}).json()['items'][0]['id']==first['id']
        assert len(client.get(base,params={'priority':'normal','owner':'unassigned'}).json()['items'])==1
        assert client.get(base,params={'due_before':'2027-02-29'}).status_code==422
        assert client.get(base,params={'priority':'critical'}).status_code==422
        assert client.get(base,params={'owner':'outsider'}).status_code==422
        assert client.get(base,params={'q':'   '}).status_code==422


def test_mine_filter_uses_current_principal(secured):
    client,_,token,_=secured
    wid=workspace(client,token)
    grant(client,token,wid,'alice','editor');grant(client,token,wid,'bob','editor')
    headers=lambda user:{'Authorization':'Bearer '+token(user)}
    base=f'/api/workspaces/{wid}/manual-tasks'
    for user in ('alice','bob'):
        assert client.post(base,headers=headers(user),json={'request_id':str(uuid4()),'title':user+' task',
            'expected_result':'A useful verified result','assign_to_self':True}).status_code==201
    mine=client.get(base,headers=headers('alice'),params={'owner':'mine'}).json()['items']
    assert len(mine)==1 and mine[0]['title']=='alice task' and mine[0]['owner_is_current_user']
    assert len(client.get(base,headers=headers('alice'),params={'owner':'human'}).json()['items'])==2
