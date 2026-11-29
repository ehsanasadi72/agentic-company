"""Capability discovery, clarification versioning, scoped read models and heartbeat truth."""
import hashlib
import json
import time
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from agentic_company.db import (AssistantActionReceiptRow, ConversationMessageRow, ConversationRow, ConversationTurnRow,
                         MissionRow, ProjectMissionLinkRow, ProjectRow)
from agentic_company.main import create_app
from agentic_company.security import allowed
from agentic_company.ux_models import PlanClarificationRow, WorkerObservationRow
from agentic_company.worker_observation import record, observation_state
from test_security import secured, signing_key, workspace, grant


@pytest.mark.parametrize("role,flags",[("viewer",(False,False,False)),("editor",(True,False,False)),("reviewer",(False,True,False)),("admin",(True,True,True))])
def test_capabilities_are_derived_from_actual_policy_and_are_scoped(secured,role,flags):
    client,app,token,_=secured
    wid,other=workspace(client,token),workspace(client,token,"Other scope")
    grant(client,token,wid,"member",role)
    headers={"Authorization":"Bearer "+token("member")}
    data=client.get(f"/api/workspaces/{wid}/capabilities",headers=headers).json()
    assert (data["edit"],data["review"],data["manage"])==flags
    actual={(op["method"],op["route"]) for op in data["operations"]}
    expected={(m,r.path) for r in app.routes if getattr(r,"path","").startswith(("/api/workspaces/{workspace_id}","/api/workspaces/{wid}")) for m in r.methods if allowed(role,m,r.path)}
    assert actual==expected
    for endpoint in ["capabilities","setup","reviews"]:
        assert client.get(f"/api/workspaces/{other}/{endpoint}",headers=headers).status_code==403
    pid=grant(client,token,wid,"member","viewer")
    assert not client.get(f"/api/workspaces/{wid}/capabilities",headers=headers).json()["edit"]
    assert client.delete(f"/api/workspaces/{wid}/members/{pid}",headers={"Authorization":"Bearer "+token()}).status_code==204
    assert client.get(f"/api/workspaces/{wid}/capabilities",headers=headers).status_code==403


@pytest.fixture
def local(tmp_path):
    app=create_app(f"sqlite:///{tmp_path/'ux.db'}")
    with TestClient(app) as client:
        wid=client.post('/api/workspaces',json={"name":"UX acceptance","blueprint_id":"focused-mission"}).json()['id']
        mid=client.post(f'/api/workspaces/{wid}/missions',json={"objective":"Inspect bounded UX evidence and review"}).json()['id']
        with app.state.security.factory.begin() as session:
            row=session.get(MissionRow,mid);row.state='proposed';row.proposal_json=json.dumps({"summary":"A reviewable test plan","steps":["Inspect the recorded evidence"],"acceptance_criteria":["Review the exact evidence independently"],"open_questions":["Which environment?"]})
        yield client,app,wid,mid


def test_clarifications_append_versions_without_mutating_or_approving_plan(local):
    client,app,wid,mid=local;url=f'/api/workspaces/{wid}/missions/{mid}/questions'
    first=client.get(url).json();sha=first['plan_sha256']
    payload={"plan_sha256":sha,"question_index":0,"expected_version":0,"answer":"Disposable test environment only"}
    assert client.put(url,json=payload).status_code==200
    assert client.put(url,json=payload).status_code==409
    payload.update(expected_version=1,answer="Private disposable staging only")
    assert client.put(url,json=payload).json()['questions'][0]['revisions']==[{"version":1,"answer":"Disposable test environment only"},{"version":2,"answer":"Private disposable staging only"}]
    with app.state.security.factory() as session:
        row=session.get(MissionRow,mid);assert row.state=='proposed';assert hashlib.sha256(row.proposal_json.encode()).hexdigest()==sha
        assert len(session.scalars(select(PlanClarificationRow)).all())==2
    assert client.put(url,json={**payload,"plan_sha256":"0"*64}).status_code==409
    assert client.put(url,json={**payload,"question_index":1}).status_code==409
    other=client.post('/api/workspaces',json={"name":"Other workspace","blueprint_id":"focused-mission"}).json()['id']
    assert client.get(f'/api/workspaces/{other}/missions/{mid}/questions').status_code==404
    assert client.post(f'/api/workspaces/{wid}/missions/{mid}/approve').status_code==200
    assert client.put(url,json={**payload,"expected_version":2}).status_code==409
    assert len(client.get(url).json()['questions'][0]['revisions'])==2


def test_changed_plan_does_not_inherit_old_answers(local):
    client,app,wid,mid=local;url=f'/api/workspaces/{wid}/missions/{mid}/questions';sha=client.get(url).json()['plan_sha256']
    assert client.put(url,json={"plan_sha256":sha,"question_index":0,"expected_version":0,"answer":"A bounded clarification"}).status_code==200
    with app.state.security.factory.begin() as session:
        row=session.get(MissionRow,mid);data=json.loads(row.proposal_json);data['open_questions']=['A different question?'];row.proposal_json=json.dumps(data)
    next=client.get(url).json();assert next['plan_sha256']!=sha;assert next['questions'][0]['revisions']==[]


def test_heartbeat_observation_is_not_model_connectivity_or_release(local):
    client,app,wid,_=local;factory=app.state.security.factory
    assert observation_state(None,100)=='never_observed'
    for now,state in [(100,'observed_recently'),(145,'observed_recently'),(146,'stale'),(90,'stale')]:
        assert observation_state(WorkerObservationRow(kind='planner',seen_at=100,model_configuration='configured'),now)==state
    record(factory,'planner','missing',now=int(time.time()))
    data=client.get(f'/api/workspaces/{wid}/setup').json();planner=next(w for w in data['workers'] if w['kind']=='planner')
    assert planner['observation']=='observed_recently';assert planner['model_configuration']=='missing'
    assert data['provider_connectivity']=='not_checked';assert data['execution_isolation']=='not_verified';assert not data['release_ready']
    assert 'API_KEY' not in json.dumps(data)
    with pytest.raises(ValueError):record(factory,'untrusted-kind','configured')


def test_review_inbox_is_bounded_scoped_and_never_approval(local):
    client,app,wid,mid=local
    with app.state.security.factory.begin() as session:
        project = ProjectRow(workspace_id=wid, name="Review project", request_key=str(uuid4()), request_digest="a"*64)
        session.add(project)
        session.flush()
        pid = project.id
        session.add(ProjectMissionLinkRow(workspace_id=wid, project_id=pid, mission_id=mid))
    data=client.get(f'/api/workspaces/{wid}/reviews?limit=1').json()
    assert data['total']==1 and data['items'][0]['mission_id']==mid and not data['release_ready']
    item = data["items"][0]
    assert item["kind"] == "plan" and item["review_id"] == mid
    assert item["projects"] == [{"id":pid,"name":"Review project"}]
    assert item["evidence_sha256"] == client.get(f'/api/workspaces/{wid}/missions/{mid}/questions').json()["plan_sha256"]
    assert item["recorded_at"].endswith("+00:00")
    assert client.get(f'/api/workspaces/{wid}/missions/{mid}').json()['state']=='proposed'
    with app.state.security.factory.begin() as session:
        session.add(MissionRow(id=str(uuid4()),workspace_id=wid,objective='Another waiting review',state='proposed'))
    data=client.get(f'/api/workspaces/{wid}/reviews?limit=1').json();assert data['total']==2 and data['truncated'] and len(data['items'])==1
    assert client.get(f'/api/workspaces/{wid}/reviews?limit=101').status_code==422


def test_private_assistant_origin_is_visible_only_to_the_conversation_owner(secured):
    client,app,token,_=secured
    wid = workspace(client, token)
    owner = grant(client, token, wid, "owner", "editor")
    grant(client, token, wid, "peer", "reviewer")
    with app.state.security.factory.begin() as session:
        mission = MissionRow(workspace_id=wid, objective="Track the scoped repair")
        convo = ConversationRow(workspace_id=wid, owner_principal_id=owner, title="Private request",
                                request_key=str(uuid4()), assistant_mode=True)
        session.add_all([mission,convo])
        session.flush()
        message = ConversationMessageRow(workspace_id=wid, conversation_id=convo.id, request_key=str(uuid4()),
                                         sequence=1, author_principal_id=owner, content="Review this repair")
        session.add(message)
        session.flush()
        turn = ConversationTurnRow(workspace_id=wid, conversation_id=convo.id, message_id=message.id,
                                   request_key=str(uuid4()), state="completed", blocked_reason="")
        session.add(turn)
        session.flush()
        session.add(AssistantActionReceiptRow(workspace_id=wid, turn_id=turn.id, index=0,
                                               proposal_hash="b"*64, target_id=mission.id))
        mid, cid, tid = mission.id, convo.id, turn.id
    base = f"/api/workspaces/{wid}/missions"
    for who, expected in [("owner", {"conversation_id":cid,"turn_id":tid}), ("peer", None), ("admin", None)]:
        headers = {"Authorization":"Bearer " + token(who)}
        opened = client.get(base + "/" + mid, headers=headers)
        listed = client.get(base, headers=headers)
        assert opened.status_code == listed.status_code == 200
        assert opened.json()["assistant_origin"] == listed.json()[0]["assistant_origin"] == expected


def test_clarification_writes_require_editor_and_current_membership(secured):
    client,_,token,_=secured;wid=workspace(client,token)
    for role in ['viewer','reviewer']:
        grant(client,token,wid,role,role)
        assert client.put(f'/api/workspaces/{wid}/missions/{uuid4()}/questions',headers={"Authorization":"Bearer "+token(role)},json={}).status_code==403


@pytest.mark.parametrize("answer",["\x00","a\ud800b","   "])
def test_clarifications_reject_nonportable_text_before_database_write(local,answer):
    client,_,wid,mid=local;url=f'/api/workspaces/{wid}/missions/{mid}/questions'
    payload={"plan_sha256":client.get(url).json()['plan_sha256'],"question_index":0,"expected_version":0,"answer":answer}
    response=client.put(url,content=json.dumps(payload).encode('ascii'),headers={"Content-Type":"application/json"})
    assert response.status_code==422
    assert client.get(url).json()['questions'][0]['revisions']==[]


def test_validation_errors_do_not_reflect_private_input(local):
    client,_,wid,_=local
    private='PRIVATE_SYNTHETIC_INPUT_DO_NOT_ECHO'
    response=client.post(f'/api/workspaces/{wid}/missions',json={"objective":private*200})
    assert response.status_code==422
    assert private not in response.text
    assert isinstance(response.json()['detail'],str)
