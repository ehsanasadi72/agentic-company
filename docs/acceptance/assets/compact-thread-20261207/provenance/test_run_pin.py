"""A historical configuration pin survives withdrawal of current Agent authority."""
from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.oidc import SecuritySettings
from test_model_connections import master_key  # noqa: F401
from test_task_native_execution import native_task, start_task  # noqa: F401


def test_original_pin_survives_agent_disablement_before_send(native_task):
    api, factory, worker, wid, task_url, task, _, _ = native_task
    _, admitted = start_task(api, factory, wid, task_url + '/native-run', task)
    root = f'/api/workspaces/{wid}'
    path = f"{root}/conversations/{admitted['conversation_id']}/turns/{admitted['turn_id']}/run"
    first = api.get(path)
    assert first.status_code == 200, first.text
    pin = first.json()['configuration_pin']
    assert pin['identity']['run_id'] == admitted['run_id']
    aid = pin['identity']['agent']['resource_id']
    agents = root + '/organization/agents'
    current = next(agent for agent in api.get(agents).json() if agent['id'] == aid)
    changed = api.put(f'{agents}/{aid}', json={'expected_version': current['version'], 'enabled': False, 'role': current['role']})
    assert changed.status_code == 200 and not changed.json()['enabled'], changed.text
    called = []
    def record(*args, **kwargs):
        called.append(True)
        raise AssertionError('Provider invoked after Agent disablement')
    dispatch_reserved_chat_run(worker, SecuritySettings(), wid, admitted['run_id'], send=record)
    after = api.get(path)
    assert not called and after.status_code == 200, after.text
    assert after.json()['configuration_pin'] == pin
    assert after.json()['state'] not in {'queued', 'completed', 'dispatching'}
