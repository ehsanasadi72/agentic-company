from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from agentic_company.conversation_context import ConversationContextError, build_conversation_context
from agentic_company.db import ConversationMessageRow, make_session_factory
from agentic_company.main import create_app
from test_security import secured, signing_key  # noqa: F401


def test_context_is_private_cutoff_bounded_and_not_logged(tmp_path):
    url=f"sqlite:///{tmp_path / 'context.db'}"
    with TestClient(create_app(url)) as client:
        def workspace(name):return client.post('/api/workspaces',json={'name':name,'blueprint_id':'blank'}).json()['id']
        wid,other=workspace('One workspace'),workspace('Other workspace')
        base=f'/api/workspaces/{wid}/conversations'
        conversation=client.post(base,json={'request_id':str(uuid4()),'title':'Private','agent_id':None}).json()
        conv=conversation['id'];messages=f'{base}/{conv}/messages'
        first=client.post(messages,json={'request_id':str(uuid4()),'content':'First private message'}).json()
        second=client.post(messages,json={'request_id':str(uuid4()),'content':'Private second message'}).json()
        engine,factory=make_session_factory(url)
        with factory() as session:
            snapshot=build_conversation_context(session,wid,conv,'local-operator',second['id'])
            assert snapshot.message_count==2 and snapshot.through_sequence==2
            assert [item.sequence for item in snapshot.messages]==[1,2]
            assert snapshot.messages[0].content=='First private message'
            assert 'Private second message' not in repr(snapshot) and 'First private message' not in repr(snapshot)
            assert not snapshot.snapshot()['token_bound_verified'] and not snapshot.snapshot()['assistant_history_available']
            with pytest.raises(ConversationContextError,match='CONVERSATION_NOT_FOUND'):
                build_conversation_context(session,other,conv,'local-operator',second['id'])
            with pytest.raises(ConversationContextError,match='CONVERSATION_NOT_FOUND'):
                build_conversation_context(session,wid,conv,'other-user',second['id'])
            with pytest.raises(ConversationContextError,match='MESSAGE_NOT_FOUND'):
                build_conversation_context(session,wid,conv,'local-operator',str(uuid4()))
        client.post(messages,json={'request_id':str(uuid4()),'content':'Later message'})
        with factory() as session:
            after=build_conversation_context(session,wid,conv,'local-operator',second['id'])
            assert after.sha256==snapshot.sha256 and after.message_count==2
            assert build_conversation_context(session,wid,conv,'local-operator',first['id']).sha256!=snapshot.sha256
        with factory.begin() as session:
            session.get(ConversationMessageRow,first['id']).author_principal_id='different-user'
        with factory() as session:
            with pytest.raises(ConversationContextError,match='CONTEXT_INVALID'):
                build_conversation_context(session,wid,conv,'local-operator',second['id'])
        engine.dispose()


def test_context_refuses_silent_truncation_and_oversized_text(tmp_path):
    url=f"sqlite:///{tmp_path / 'limits.db'}"
    with TestClient(create_app(url)) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/conversations'
        conv=client.post(base,json={'request_id':str(uuid4()),'title':'Many','agent_id':None}).json()['id']
        engine,factory=make_session_factory(url)
        with factory.begin() as session:
            for i in range(1,102):
                session.add(ConversationMessageRow(id=str(uuid4()),workspace_id=wid,conversation_id=conv,
                    request_key=str(uuid4()),sequence=i,author_principal_id='local-operator',content='short'))
        from sqlalchemy import select
        with factory() as session:
            cutoff=session.scalar(select(ConversationMessageRow).where(ConversationMessageRow.conversation_id==conv,
                                                                         ConversationMessageRow.sequence==101))
            with pytest.raises(ConversationContextError,match='CONTEXT_MESSAGE_LIMIT'):
                build_conversation_context(session,wid,conv,'local-operator',cutoff.id)
        other=client.post(base,json={'request_id':str(uuid4()),'title':'Large','agent_id':None}).json()['id']
        with factory.begin() as session:
            for i in range(1,7):
                session.add(ConversationMessageRow(id=str(uuid4()),workspace_id=wid,conversation_id=other,
                    request_key=str(uuid4()),sequence=i,author_principal_id='local-operator',content='x'*11000))
        with factory() as session:
            cutoff=session.scalar(select(ConversationMessageRow).where(ConversationMessageRow.conversation_id==other,
                                                                         ConversationMessageRow.sequence==6))
            with pytest.raises(ConversationContextError,match='CONTEXT_BYTE_LIMIT'):
                build_conversation_context(session,wid,other,'local-operator',cutoff.id)
        engine.dispose()


def test_current_membership_is_rechecked_for_private_context(secured):
    from agentic_company.conversation_context import reauthorize_and_build_context
    from agentic_company.security import principal_id
    from test_security import workspace, grant
    client,app,token,_=secured
    wid=workspace(client,token);grant(client,token,wid,'writer','editor');grant(client,token,wid,'viewer','viewer')
    writer={'Authorization':'Bearer '+token('writer')};base=f'/api/workspaces/{wid}/conversations'
    conv=client.post(base,headers=writer,json={'request_id':str(uuid4()),'title':'Private','agent_id':None}).json()['id']
    message=client.post(f'{base}/{conv}/messages',headers=writer,json={'request_id':str(uuid4()),'content':'Private text'}).json()['id']
    security=app.state.security;actor=principal_id(security.settings.issuer,'writer')
    with security.factory.begin() as session:
        assert reauthorize_and_build_context(session,security.settings,actor,wid,conv,message).message_count==1
    with security.factory.begin() as session:
        with pytest.raises(ConversationContextError,match='MEMBERSHIP_REQUIRED'):
            reauthorize_and_build_context(session,security.settings,principal_id(security.settings.issuer,'viewer'),wid,conv,message)
    admin={'Authorization':'Bearer '+token('admin')}
    admin_conv=client.post(base,headers=admin,json={'request_id':str(uuid4()),'title':'Admin private','agent_id':None}).json()['id']
    admin_message=client.post(f'{base}/{admin_conv}/messages',headers=admin,json={'request_id':str(uuid4()),'content':'Admin text'}).json()['id']
    with security.factory.begin() as session:
        assert reauthorize_and_build_context(session,security.settings,principal_id(security.settings.issuer,'admin'),wid,admin_conv,admin_message).message_count==1
    assert client.delete(f'/api/workspaces/{wid}/members/{actor}',headers=admin).status_code in (200,204)
    with security.factory.begin() as session:
        with pytest.raises(ConversationContextError,match='MEMBERSHIP_REQUIRED'):
            reauthorize_and_build_context(session,security.settings,actor,wid,conv,message)


def test_local_context_reauthorization_rejects_other_actor(tmp_path):
    from agentic_company.conversation_context import reauthorize_and_build_context
    from agentic_company.oidc import SecuritySettings
    url=f"sqlite:///{tmp_path / 'local-auth.db'}"
    with TestClient(create_app(url)) as client:
        wid=client.post('/api/workspaces',json={'name':'Fixture','blueprint_id':'blank'}).json()['id']
        base=f'/api/workspaces/{wid}/conversations';conv=client.post(base,json={'request_id':str(uuid4()),'title':'Private','agent_id':None}).json()['id']
        message=client.post(f'{base}/{conv}/messages',json={'request_id':str(uuid4()),'content':'Private text'}).json()['id']
        engine,factory=make_session_factory(url)
        with factory.begin() as session:
            assert reauthorize_and_build_context(session,SecuritySettings(), 'local-operator',wid,conv,message).message_count==1
        with factory.begin() as session:
            with pytest.raises(ConversationContextError,match='MEMBERSHIP_REQUIRED'):
                reauthorize_and_build_context(session,SecuritySettings(), 'other-user',wid,conv,message)
        engine.dispose()
