from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from agentic_company.main import create_app
from test_goals import goal_payload
from test_security import secured, signing_key, workspace, grant  # noqa: F401


def test_owner_reports_progress_with_idempotency_and_unverified_completion(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'progress.db'}")) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/manual-tasks'
        task=client.post(base,json={'request_id':str(uuid4()),'title':'Review work',
            'expected_result':'A checked useful result','assign_to_self':True}).json()
        path=f"{base}/{task['id']}/progress"
        start={'request_id':str(uuid4()),'expected_version':1,'action':'start','note':''}
        started=client.post(path,json=start)
        assert started.status_code==200 and started.json()['state']=='human_in_progress'
        assert started.json()['execution_available'] is False
        assert client.post(path,json=start).json()['version']==2
        assert client.post(path,json={**start,'action':'pause'}).status_code==409
        short={'request_id':str(uuid4()),'expected_version':2,'action':'report_done','note':'done'}
        assert client.post(path,json=short).status_code==422
        done={**short,'note':'Reviewed the result by hand.'}
        result=client.post(path,json=done)
        assert result.status_code==200 and result.json()['state']=='human_reported_done'
        assert result.json()['execution_available'] is False
        assert client.get(base,params={'state':'pending'}).json()['items']==[]
        assert client.get(base,params={'state':'human_reported_done','owner':'mine'}).json()['items'][0]['id']==task['id']
        assert client.get(base,params={'state':'reviewed'}).status_code==422
        history=client.get(path,params={'limit':1}).json()
        assert history['items'][0]['action']=='start' and history['next_cursor']==2
        history2=client.get(path,params={'after':history['next_cursor']}).json()
        assert history2['items'][0]['note']=='Reviewed the result by hand.'
        assert history2['items'][0]['actor_is_current_user']
        assert client.post(path,json={'request_id':str(uuid4()),'expected_version':3,
            'action':'reopen','note':'More work is required.'}).json()['state']=='human_in_progress'
        assert client.post(path,json={'request_id':str(uuid4()),'expected_version':4,
            'action':'pause','note':''}).json()['state']=='pending'


def test_only_current_human_owner_can_report_progress(secured):
    client,_,token,_=secured;wid=workspace(client,token)
    grant(client,token,wid,'alice','editor');grant(client,token,wid,'bob','editor');grant(client,token,wid,'reader','viewer')
    headers=lambda user:{'Authorization':'Bearer '+token(user)}
    base=f'/api/workspaces/{wid}/manual-tasks'
    task=client.post(base,headers=headers('alice'),json={'request_id':str(uuid4()),'title':'Review work',
        'expected_result':'A checked useful result','assign_to_self':True}).json()
    path=f"{base}/{task['id']}/progress"; body={'request_id':str(uuid4()),'expected_version':1,'action':'start'}
    assert client.post(path,headers=headers('bob'),json=body).status_code==403
    assert client.post(path,headers=headers('reader'),json=body).status_code==403
    assert client.post(path,headers=headers('alice'),json=body).status_code==200
    assert client.post(path,headers=headers('bob'),json=body).status_code==409
    history=client.get(path,headers=headers('bob')).json()['items']
    assert len(history)==1 and not history[0]['actor_is_current_user']
    task_path=base+'/'+task['id']
    handoff={'expected_version':2,'title':'Review work','expected_result':'A checked useful result','assign_to_self':True}
    assert client.put(task_path,headers=headers('bob'),json={**handoff,'title':'Changed after start'}).status_code==409
    transferred=client.put(task_path,headers=headers('bob'),json=handoff)
    assert transferred.status_code==200 and transferred.json()['owner_is_current_user']
    assert client.post(path,headers=headers('alice'),json={'request_id':str(uuid4()),'expected_version':3,'action':'pause'}).status_code==403
    assert client.post(path,headers=headers('bob'),json={'request_id':str(uuid4()),'expected_version':3,'action':'pause'}).json()['state']=='pending'
    assert client.post(path,headers=headers('bob'),json={'request_id':str(uuid4()),'expected_version':4,'action':'start'}).status_code==200
    assert client.post(path,headers=headers('bob'),json={'request_id':str(uuid4()),'expected_version':5,'action':'report_done',
        'note':'Completed the requested work.'}).status_code==200
    after_report={**handoff,'expected_version':6}
    assert client.put(task_path,headers=headers('alice'),json={**after_report,'expected_result':'A changed result after completion'}).status_code==409
    assert client.put(task_path,headers=headers('alice'),json=after_report).status_code==200
    assert client.post(path,headers=headers('alice'),json={'request_id':str(uuid4()),'expected_version':7,'action':'reopen',
        'note':'Additional work is needed.'}).json()['state']=='human_in_progress'


def test_goal_and_prerequisite_links_scope_and_gate_manual_progress(tmp_path):
    with TestClient(create_app(f"sqlite:///{tmp_path / 'relationships.db'}")) as client:
        def make_workspace(name):
            return client.post('/api/workspaces', json={'name': name, 'blueprint_id': 'blank'}).json()['id']

        workspaces = f'/api/workspaces/{make_workspace("Fixture")}'
        other = f'/api/workspaces/{make_workspace("Other fixture")}'
        base = workspaces + '/manual-tasks'

        def task_path(workspace_url, title):
            tasks = workspace_url + '/manual-tasks'
            result = client.post(tasks, json={'request_id': str(uuid4()), 'title': title,
                'expected_result': 'A checked result', 'assign_to_self': True})
            assert result.status_code == 201, result.text
            return tasks + '/' + result.json()['id']

        def progress(path, version, action, note=''):
            return client.post(path + '/progress', json={
                'request_id': str(uuid4()), 'expected_version': version, 'action': action, 'note': note})

        prerequisite = task_path(workspaces, 'Prepare source data')
        downstream = task_path(workspaces, 'Review source data')
        foreign = task_path(other, 'Other workspace task')
        ident = lambda path: path.rsplit('/', 1)[-1]
        goal = client.post(workspaces + '/goals', json=goal_payload()).json()['id']
        foreign_goal = client.post(other + '/goals', json=goal_payload()).json()['id']
        relationships = downstream + '/relationships'
        body = {'expected_version': 1, 'goal_id': goal, 'prerequisite_ids': [ident(prerequisite)]}
        assert client.put(relationships, json={**body, 'goal_id': foreign_goal}).status_code == 404
        assert client.put(relationships, json={**body, 'prerequisite_ids': [ident(foreign)]}).status_code == 404
        updated = client.put(relationships, json=body)
        assert updated.status_code == 200, updated.text
        assert updated.json()['task_version'] == 2
        assert client.get(relationships).json()['goal']['id'] == goal
        filtered = client.get(base, params={'goal_id': goal}).json()['items']
        assert [row['id'] for row in filtered] == [ident(downstream)]
        assert filtered[0]['unfinished_prerequisites'] == 1
        inbox = workspaces + '/work-inbox'
        query = {'owner': 'mine', 'q': 'Review source data'}
        assert client.get(inbox, params=query).json()['items'][0]['unfinished_prerequisites'] == 1
        assert client.put(relationships, json=body).status_code == 409
        cycle = {'expected_version': 1, 'goal_id': None, 'prerequisite_ids': [ident(downstream)]}
        assert client.put(prerequisite + '/relationships', json=cycle).status_code == 409
        assert progress(downstream, 2, 'start').status_code == 409

        assert progress(prerequisite, 1, 'start').status_code == 200
        assert progress(prerequisite, 2, 'report_done', 'The source data was reviewed.').status_code == 200
        assert client.get(inbox, params=query).json()['items'][0]['unfinished_prerequisites'] == 0
        assert progress(downstream, 2, 'start').status_code == 200
        assert client.put(relationships, json={**body, 'expected_version': 3, 'prerequisite_ids': []}).status_code == 409
        assert progress(prerequisite, 3, 'reopen', 'The source data needs another review.').status_code == 200
        assert client.get(inbox, params=query).json()['items'][0]['unfinished_prerequisites'] == 1
        assert progress(downstream, 3, 'report_done', 'Reviewed the output.').status_code == 409


def test_progress_migration_guard_preserves_reports(tmp_path,monkeypatch):
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text
    url=f"sqlite:///{tmp_path / 'progress-migration.db'}";monkeypatch.setenv('DATABASE_URL',url)
    config=Config(str(Path(__file__).resolve().parents[1]/'alembic.ini'));command.upgrade(config,'head')
    with TestClient(create_app(url)) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/manual-tasks'
        task=client.post(base,json={'request_id':str(uuid4()),'title':'Review work',
            'expected_result':'A checked useful result','assign_to_self':True}).json()
        path=f"{base}/{task['id']}/progress"
        assert client.post(path,json={'request_id':str(uuid4()),'expected_version':1,'action':'start'}).status_code==200
        with pytest.raises(RuntimeError,match='application data exists'):command.downgrade(config,'manual_task_planning')
        engine=create_engine(url)
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT COUNT(*) FROM manual_task_progress_events WHERE task_id=:task_id'),
                                     {'task_id':task['id']})==1
        engine.dispose()


def test_original_progress_revision_preserves_even_orphaned_reports(tmp_path, monkeypatch):
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text
    url = f"sqlite:///{tmp_path / 'original-progress.db'}"
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config(str(Path(__file__).resolve().parents[1] / 'alembic.ini'))
    command.upgrade(config, 'manual_task_progress')
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            connection.execute(text("INSERT INTO manual_task_progress_events "
                "(id,workspace_id,task_id,actor_principal_id,request_key,action,note,from_state,"
                "to_state,task_version,created_at) VALUES "
                "('event','legacy-workspace','missing-task','fixture-human','request','start',"
                "'Synthetic retained report','pending','human_in_progress',2,CURRENT_TIMESTAMP)"))
        with pytest.raises(RuntimeError, match='manual task progress history'):
            command.downgrade(config, 'manual_task_planning')
        with engine.connect() as connection:
            assert connection.scalar(text('SELECT COUNT(*) FROM manual_task_progress_events')) == 1
            assert connection.scalar(text('SELECT version_num FROM alembic_version')) == 'manual_task_progress'
    finally:
        engine.dispose()
