"""Private Run inspection exposes evidence without leaking tool content."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from agentic_company.db import ConversationTurnRow, ModelBudgetReservationRow, ModelBudgetRow, ModelRunRow
from agentic_company.tool_models import ToolGrantRow, ToolInvocationRow
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_private_run_inspection_scopes_owner_and_redacts_tool_data(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    owner = {'Authorization': 'Bearer ' + token()}
    agent = client.post(f'/api/workspaces/{wid}/organization/agents', headers=owner,
                        json={'name': 'Reader', 'role': 'Reader'}).json()['id']
    base = f'/api/workspaces/{wid}/conversations'
    conv = client.post(base, headers=owner,
        json={'request_id': str(uuid4()), 'title': 'Private', 'agent_id': agent}).json()
    other = client.post(base, headers=owner,
        json={'request_id': str(uuid4()), 'title': 'Other', 'agent_id': agent}).json()
    message = client.post(f"{base}/{conv['id']}/messages", headers=owner,
        json={'request_id': str(uuid4()), 'content': 'Question'}).json()
    turn = client.post(f"{base}/{conv['id']}/turns", headers=owner,
        json={'request_id': str(uuid4()), 'message_id': message['id']}).json()
    assert turn['state'] == 'blocked'
    path = f"{base}/{conv['id']}/turns/{turn['id']}/run"
    assert client.get(path, headers=owner).status_code == 404
    run_id, grant_id = str(uuid4()), str(uuid4())
    now = datetime.now(timezone.utc)
    with app.state.security.factory.begin() as session:
        session.add(ModelBudgetRow(workspace_id=wid, limit_microusd=100,
            reserved_microusd=42, spent_microusd=0, version=1))
        session.add(ModelRunRow(id=run_id, workspace_id=wid, request_key=str(uuid4()),
            agent_id=agent, budget_microusd=42, config_snapshot_json='{}', state='unknown'))
        session.add(ModelBudgetReservationRow(workspace_id=wid, run_id=run_id,
            reserved_microusd=42, actual_microusd=None, state='reserved'))
        session.add(ToolGrantRow(id=grant_id, workspace_id=wid, agent_id=agent,
            request_key=str(uuid4()), request_sha256='a' * 64, tool_key='knowledge.search',
            tool_version=1, scope_json='{"visibility":"workspace"}', max_calls=1,
            used_calls=1, state='active', version=1, granted_by_principal_id='fixture',
            expires_at=now + timedelta(hours=1), created_at=now))
        session.add(ToolInvocationRow(workspace_id=wid, run_id=run_id, grant_id=grant_id,
            request_key=str(uuid4()), tool_key='knowledge.search', request_sha256='b' * 64,
            result_json='{"secret":"never-show-tool-result"}', result_sha256='c' * 64,
            state='completed', created_at=now))
        row = session.get(ConversationTurnRow, turn['id'])
        row.run_id, row.state, row.blocked_reason = run_id, 'unknown', 'PROVIDER_OUTCOME_UNKNOWN'
    response = client.get(path, headers=owner)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data['id'] == run_id and data['state'] == 'unknown'
    assert data['input_tokens_used'] is None and data['reservation']['actual_microusd'] is None
    assert data['tool_calls'][0]['tool_key'] == 'knowledge.search'
    assert 'never-show-tool-result' not in response.text
    assert 'config_snapshot_json' not in response.text and 'request_sha256' not in response.text
    closed = client.post(f'/api/workspaces/{wid}/model-runs/{run_id}/close-unknown',
        headers=owner, json={'request_id': str(uuid4()), 'expected_run_version': 1,
                             'confirm_charge_full_reservation': True})
    assert closed.status_code == 200, closed.text
    after = client.get(path, headers=owner).json()
    assert after['configuration_pin'] is None
    assert after['state'] == 'unknown' and after['turn_state'] == 'unknown'
    assert after['reservation']['source'] == 'conservative_declared_max'
    assert after['unknown_close']['charged_microusd'] == 42
    assert 'never-show-tool-result' not in str(after)
    events = client.get(path + '/events', headers=owner)
    assert events.status_code == 200
    assert events.json()['history_complete'] is False and events.json()['next_cursor'] is None
    assert [(item['run_version'], item['state'], item['reason']) for item in events.json()['items']] == [
        (2, 'unknown', 'UNKNOWN_RESERVATION_CHARGED_FULL')]
    grant(client, token, wid, 'editor', 'editor')
    editor = {'Authorization': 'Bearer ' + token('editor')}
    assert client.get(path, headers=editor).status_code == 404
    assert client.get(path + '/events', headers=editor).status_code == 404
    assert client.get(path).status_code == 401
    assert client.get(f"{base}/{other['id']}/turns/{turn['id']}/run", headers=owner).status_code == 404
    second_wid = workspace(client, token, 'Second')
    assert client.get(path.replace(wid, second_wid), headers=owner).status_code == 404
