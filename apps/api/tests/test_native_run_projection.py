"""C3 projection compatibility, private scope, controls and durable identities."""
from datetime import datetime, timezone
import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, select

from agentic_company.db import (
    ConversationTurnRow, ModelBudgetReservationRow, ModelBudgetRow, ModelRunCallRow,
    ModelRunRow, SkillRevisionRow,
)
from agentic_company.native_run_projection import model_run_view, model_state_events
from agentic_company.main import create_app
from agentic_company.model_runs import claim_model_dispatch, mark_model_outcome_unknown, prepare_model_run
from agentic_company.project_scope_models import ProjectConversationRow, ProjectExecutorRow, ProjectRunRow
from agentic_company.run_events import ModelRunStateEventRow
from test_chat_transcript import add_message_turn
from test_model_connections import master_key  # noqa: F401
from test_model_runs import setup
from test_security import grant, secured, signing_key, workspace  # noqa: F401


@pytest.fixture
def private_run(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    member = grant(client, token, wid, 'member', 'editor')
    admin = {'Authorization': 'Bearer ' + token()}
    owner = {'Authorization': 'Bearer ' + token('member')}
    agent_response = client.post(f'/api/workspaces/{wid}/organization/agents', headers=admin,
                                json={'name': 'Fixture reader', 'role': 'Reader'})
    assert agent_response.status_code == 201, agent_response.text
    agent = agent_response.json()['id']
    base = f'/api/workspaces/{wid}/conversations'
    conversation = client.post(base, headers=owner,
        json={'request_id': str(uuid4()), 'title': 'Private fixture', 'agent_id': agent}).json()['id']
    message = client.post(f'{base}/{conversation}/messages', headers=owner,
        json={'request_id': str(uuid4()), 'content': 'Private question never in the projection'}).json()['id']
    turn = client.post(f'{base}/{conversation}/turns', headers=owner,
        json={'request_id': str(uuid4()), 'message_id': message}).json()['id']
    run_id = str(uuid4())
    factory = app.state.security.factory
    with factory.begin() as session:
        session.add(ModelBudgetRow(workspace_id=wid, limit_microusd=100, reserved_microusd=40,
                                   spent_microusd=0, version=1))
        session.add(ModelRunRow(id=run_id, workspace_id=wid, request_key=str(uuid4()), agent_id=agent,
            budget_microusd=40, config_snapshot_json='{"secret":"never expose configuration"}',
            state='queued', version=1, context_sha256='a' * 64))
        session.add(ModelBudgetReservationRow(workspace_id=wid, run_id=run_id,
                                             reserved_microusd=40, state='reserved'))
        row = session.get(ConversationTurnRow, turn)
        row.run_id, row.state, row.blocked_reason = run_id, 'queued', ''
    return {'client': client, 'factory': factory, 'token': token, 'wid': wid, 'owner': owner,
            'admin': admin, 'member': member, 'conversation': conversation, 'turn': turn,
            'run': run_id, 'path': f'{base}/{conversation}/turns/{turn}/run'}


def test_legacy_run_keeps_inspection_and_empty_history_without_invented_outputs(private_run):
    f = private_run
    response = f['client'].get(f['path'], headers=f['owner'])
    assert response.status_code == 200, response.text
    assert response.headers['cache-control'] == 'no-store'
    data = response.json()
    assert {'id', 'state', 'turn_state', 'blocked_reason', 'created_at', 'can_cancel', 'model_calls',
            'input_tokens_used', 'output_tokens_used', 'usage_steps', 'prompt_skills',
            'reservation', 'unknown_close', 'tool_calls', 'tool_calls_truncated'} <= data.keys()
    native = data['native']
    assert (native['schema_version'], native['run_kind'], native['run_id'], native['run_version']) == (
        1, 'model', f['run'], 1)
    assert native['scope'] == {'conversation_id': f['conversation'], 'turn_id': f['turn']}
    assert native['state'] == 'queued' and native['reason'] is None
    assert native['supported_controls'] == ['pause', 'cancel']
    assert native['input_refs'] == {'context_sha256': 'a' * 64}
    assert native['output_refs'] == [] and native['call_refs'] == []
    assert native['cost_ref']['actual_microusd'] is None
    assert native['cost_ref']['currency'] == 'USD'
    assert native['cost_ref']['source'] == 'administrator_declared_price'
    assert datetime.fromisoformat(native['observed_at'].replace('Z', '+00:00')).tzinfo is not None
    assert 'Private question' not in response.text and 'never expose configuration' not in response.text
    events = f['client'].get(f['path'] + '/events', headers=f['owner'])
    assert events.headers['cache-control'] == 'no-store'
    assert events.json() == {'items': [], 'native_items': [], 'history_complete': False, 'next_cursor': None}


def test_native_cost_keeps_credit_units_and_unknown_actual_amount(private_run):
    f = private_run
    with f['factory'].begin() as session:
        run = session.get(ModelRunRow, f['run'])
        run.budget_microusd, run.budget_microcredits = 0, 123
        reservation = session.scalar(select(ModelBudgetReservationRow).where(
            ModelBudgetReservationRow.run_id == run.id))
        reservation.reserved_microusd, reservation.reserved_microcredits = 0, 123
    response = f['client'].get(f['path'], headers=f['owner']).json()
    cost = response['native']['cost_ref']
    assert cost['currency'] == 'codex_credit' and cost['reserved_microcredits'] == 123
    assert cost['actual_microcredits'] is None and 'reserved_microusd' not in cost
    assert response['reservation']['currency'] == cost['currency']


def test_durable_event_cursor_and_call_reference_remain_stable_for_unknown_result(private_run):
    f = private_run
    now = datetime.now(timezone.utc)
    with f['factory'].begin() as session:
        run = session.get(ModelRunRow, f['run'])
        run.state, run.version, run.dispatch_protocol = 'unknown', 3, 1
        turn = session.get(ConversationTurnRow, f['turn'])
        turn.state, turn.blocked_reason = 'unknown', 'PROVIDER_OUTCOME_UNKNOWN'
        for version, state in enumerate(('queued', 'dispatching', 'unknown'), 1):
            session.add(ModelRunStateEventRow(workspace_id=f['wid'], run_id=f['run'], run_version=version,
                state=state, reason='PROVIDER_OUTCOME_UNKNOWN' if version == 3 else '', created_at=now))
        session.add(ModelRunCallRow(workspace_id=f['wid'], run_id=f['run'], sequence=1,
                                   state='started', started_at=now))
    path = f['path'] + '/events'
    first = f['client'].get(path, headers=f['owner'], params={'limit': 2}).json()
    again = f['client'].get(path, headers=f['owner'], params={'limit': 2}).json()
    assert first == again
    assert first['history_complete'] is True
    assert [item['state'] for item in first['items']] == ['queued', 'dispatching']
    for old, native in zip(first['items'], first['native_items'], strict=True):
        assert native['event_id'] == f"model_state:{old['id']}"
        assert native['cursor'] == old['id']
        assert native['occurred_at'] == old['created_at']
        assert native['run_version'] == old['run_version']
        assert native['scope']['turn_id'] == f['turn']
    second = f['client'].get(path, headers=f['owner'], params={'after': first['next_cursor']}).json()
    assert second['next_cursor'] is None
    assert second['native_items'][0]['state'] == 'unknown'
    assert second['native_items'][0]['reason'] == 'PROVIDER_OUTCOME_UNKNOWN'
    native = f['client'].get(f['path'], headers=f['owner']).json()['native']
    assert native['state'] == 'unknown' and native['supported_controls'] == []
    assert native['call_refs'][0]['ref_id'] == f"model_call:{f['run']}:1"
    assert native['call_refs'][0]['state'] == 'unknown'
    assert native['call_refs'][0]['input_tokens'] is None
    assert native['cost_ref']['state'] == 'reserved'
    assert native['output_refs'] == []
    assert f['client'].get(path, headers=f['owner'], params={'after': -1}).status_code == 422


def test_native_events_follow_actual_admission_claim_and_unknown_transitions(tmp_path, master_key):
    app = create_app(f"sqlite:///{tmp_path / 'native-transitions.db'}")
    with TestClient(app) as client:
        wid, agent, _, _, _ = setup(client)
        base = f'/api/workspaces/{wid}/conversations'
        conversation = client.post(base, json={'request_id': str(uuid4()), 'title': 'Native flow',
                                               'agent_id': agent}).json()['id']
        _, turn, _ = add_message_turn(client, wid, conversation, 'Read-only synthetic request')
        factory = app.state.security.factory
        with factory.begin() as session:
            run_id = prepare_model_run(session, wid, str(uuid4()), agent, 40).id
            row = session.get(ConversationTurnRow, turn['id'])
            row.run_id, row.state, row.blocked_reason = run_id, 'queued', ''
        with factory.begin() as session:
            assert claim_model_dispatch(session, wid, run_id)
        with factory.begin() as session:
            assert mark_model_outcome_unknown(session, wid, run_id)
        path = f"{base}/{conversation}/turns/{turn['id']}/run"
        native = client.get(path).json()['native']
        events = client.get(path + '/events').json()['native_items']
        assert native['state'] == 'unknown' and native['reason'] == 'PROVIDER_OUTCOME_UNKNOWN'
        assert [(row['run_version'], row['state']) for row in events] == [
            (1, 'queued'), (2, 'dispatching'), (3, 'unknown')]
        assert all(row['run_id'] == run_id and row['kind'] == 'run_state' for row in events)
        assert native['output_refs'] == [] and native['supported_controls'] == []


@pytest.mark.parametrize('state,protocol,started,controls', [
    ('queued', None, False, ['pause', 'cancel']),
    ('dispatching', None, False, ['pause', 'cancel']),
    ('dispatching', 1, False, ['pause', 'cancel']),
    ('dispatching', 1, True, ['pause', 'cancel']),
    ('completed', 1, False, []),
    ('unknown', 1, False, []),
    ('cancelled', None, False, []),
])
def test_controls_follow_existing_send_fence_and_current_role(private_run, state, protocol, started, controls):
    f = private_run
    with f['factory'].begin() as session:
        run = session.get(ModelRunRow, f['run'])
        run.state, run.dispatch_protocol = state, protocol
        if started:
            session.add(ModelRunCallRow(workspace_id=f['wid'], run_id=f['run'], sequence=1, state='started'))
    assert f['client'].get(f['path'], headers=f['owner']).json()['native']['supported_controls'] == controls
    grant(f['client'], f['token'], f['wid'], 'member', 'viewer')
    view = f['client'].get(f['path'], headers=f['owner']).json()
    assert view['native']['supported_controls'] == []
    assert not view['can_cancel'] and not view['can_pause']
    assert f['client'].post(f['path'] + '/cancel', headers=f['owner']).status_code == 403


def test_private_owner_workspace_and_project_revocation_guard_both_reads(private_run):
    f = private_run
    other_wid = workspace(f['client'], f['token'], 'Other fixture workspace')
    grant(f['client'], f['token'], other_wid, 'member', 'editor')
    for suffix in ('', '/events'):
        assert f['client'].get(f['path'] + suffix).status_code == 401
        assert f['client'].get(f['path'] + suffix, headers=f['admin']).status_code == 404
        assert f['client'].get((f['path'] + suffix).replace(f['wid'], other_wid), headers=f['owner']).status_code == 404
        assert f['client'].get((f['path'] + suffix).replace(f['conversation'], str(uuid4())), headers=f['owner']).status_code == 404
    project_response = f['client'].post(f"/api/workspaces/{f['wid']}/projects", headers=f['owner'],
        json={'request_id': str(uuid4()), 'name': 'Bound project'})
    assert project_response.status_code == 201, project_response.text
    project = project_response.json()['id']
    with f['factory'].begin() as session:
        session.add(ProjectExecutorRow(workspace_id=f['wid'], project_id=project,
            principal_id=f['member'], enabled=True, version=1))
        session.add(ProjectConversationRow(workspace_id=f['wid'], conversation_id=f['conversation'], project_id=project))
        session.add(ProjectRunRow(workspace_id=f['wid'], run_id=f['run'],
                                 conversation_id=f['conversation'], executor_version=1))
    native = f['client'].get(f['path'], headers=f['owner']).json()['native']
    assert native['scope']['project_id'] == project
    with f['factory'].begin() as session:
        session.get(ProjectExecutorRow, (f['wid'], project, f['member'])).enabled = False
    for suffix in ('', '/events'):
        response = f['client'].get(f['path'] + suffix, headers=f['owner'])
        assert response.status_code == 404
        assert project not in response.text


def test_scoped_input_references_and_safe_reason_never_copy_arbitrary_payload(private_run):
    f = private_run
    missing, own_skill, foreign_skill = str(uuid4()), str(uuid4()), str(uuid4())
    other_wid = workspace(f['client'], f['token'], 'Foreign source workspace')
    with f['factory'].begin() as session:
        for wid, revision_id in ((f['wid'], own_skill), (other_wid, foreign_skill)):
            session.add(SkillRevisionRow(id=revision_id, workspace_id=wid, slug='fixture', version=1,
                manifest_json='{"instructions":"private guidance"}', content_sha256='d' * 64))
        run = session.get(ModelRunRow, f['run'])
        run.capacity_revision_id, run.price_revision_id = missing, missing
        run.attachment_manifest_sha256 = 'not-a-recorded-hash'
        run.reference_preview_sha256 = 'b' * 64
        run.reference_claims_json = '[]'
        run.prompt_skill_pins_json = json.dumps({'scope': 'conversation', 'extra': 'not a reference', 'revisions': [
            {'revision_id': own_skill, 'version': 1, 'content_sha256': 'd' * 64, 'generation': 2,
             'instructions': 'never copy a prompt'},
            {'revision_id': foreign_skill, 'version': 1, 'content_sha256': 'd' * 64, 'generation': 1},
            {'revision_id': missing, 'version': 1, 'content_sha256': 'd' * 64, 'generation': 1}]})
        session.add(ModelRunStateEventRow(workspace_id=f['wid'], run_id=f['run'], run_version=1,
                                        state='queued', reason='ARBITRARY_PRIVATE_VALUE'))
    native = f['client'].get(f['path'], headers=f['owner']).json()['native']
    assert native['reason'] is None
    refs = native['input_refs']
    assert refs == {'context_sha256': 'a' * 64, 'reference_preview_sha256': 'b' * 64,
        'prompt_skills': {'scope': 'conversation', 'revisions': [
            {'revision_id': own_skill, 'version': 1, 'content_sha256': 'd' * 64, 'generation': 2}]}}
    assert 'private guidance' not in str(native) and 'never copy a prompt' not in str(native)
    assert foreign_skill not in str(native) and missing not in str(native)
    events = f['client'].get(f['path'] + '/events', headers=f['owner']).json()
    assert events['items'][0]['reason'] == 'ARBITRARY_PRIVATE_VALUE'  # Existing response is preserved.
    assert events['native_items'][0]['reason'] is None


def test_projection_reads_do_not_write_and_foreign_rows_are_not_adapted(private_run):
    f = private_run
    engine = f['factory'].kw['bind']
    statements = []
    def record(_connection, _cursor, statement, _parameters, _context, _many):
        statements.append(statement.lstrip().split(None, 1)[0].upper())
    with f['factory']() as session:
        turn, run = session.get(ConversationTurnRow, f['turn']), session.get(ModelRunRow, f['run'])
        reservation = session.scalar(select(ModelBudgetReservationRow).where(ModelBudgetReservationRow.run_id == run.id))
        event.listen(engine, 'before_cursor_execute', record)
        try:
            native = model_run_view(session, f['wid'], turn, run, f['member'], calls=[],
                                    reservation=reservation, unknown_close=None, can_edit=True)
            foreign = ModelRunStateEventRow(id=99, workspace_id=str(uuid4()), run_id=run.id,
                                           run_version=1, state='completed')
            assert model_state_events(f['wid'], run.id, native['scope'], [foreign]) == []
            with pytest.raises(ValueError, match='RUN_PROJECTION_SCOPE_MISMATCH'):
                model_run_view(session, str(uuid4()), turn, run, f['member'], calls=[],
                               reservation=None, unknown_close=None, can_edit=True)
        finally:
            event.remove(engine, 'before_cursor_execute', record)
        assert not session.new and not session.dirty and not session.deleted
    assert statements and set(statements) == {'SELECT'}
