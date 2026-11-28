"""Operations reports reveal only administrator-scoped aggregate Run data."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from agentic_company.db import ModelRunRow
from agentic_company.run_events import record_run_state
from test_security import grant, secured, signing_key, workspace  # noqa: F401


def test_operations_reports_queue_age_and_diagnostics_without_cross_workspace_data(secured):
    client, app, token, _ = secured
    wid = workspace(client, token)
    other = workspace(client, token, 'Other workspace')
    grant(client, token, wid, 'observer', 'viewer')
    owner = {'Authorization':'Bearer '+token()}
    viewer = {'Authorization':'Bearer '+token('observer')}
    oldest = datetime.now(timezone.utc) - timedelta(days=2)
    agents = {scope: client.post(f'/api/workspaces/{scope}/organization/agents', headers=owner,
        json={'name':'Operator','role':'Test worker'}).json()['id'] for scope in (wid, other)}
    with app.state.security.factory.begin() as session:
        for scope, state, created in [(wid, 'queued', oldest), (wid, 'unknown', datetime.now(timezone.utc)),
                                      (other, 'queued', oldest), (other, 'unknown', datetime.now(timezone.utc))]:
            run = ModelRunRow(id=str(uuid4()), workspace_id=scope, request_key=str(uuid4()), agent_id=agents[scope],
                budget_microusd=1, config_snapshot_json='{}', state=state, version=2, created_at=created)
            session.add(run)
            session.flush()
            if state == 'unknown':
                record_run_state(session, scope, run.id, 2, 'unknown', 'PROVIDER_TIMEOUT')
    path = f'/api/workspaces/{wid}/operations'
    assert client.get(path, headers=viewer).status_code == 403
    response = client.get(path, headers=owner)
    assert response.is_success, response.text
    assert response.headers['Cache-Control'] == 'no-store'
    result = response.json()
    assert result['active'] == {'queued':1,'unknown':1}
    assert result['recent'] == {'unknown':1}
    assert result['failures'] == [{'reason':'PROVIDER_TIMEOUT','count':1}]
    assert result['oldest_queued_at'].startswith(oldest.date().isoformat())
    assert all(agent not in response.text for agent in agents.values())
