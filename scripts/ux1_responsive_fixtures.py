"""Synthetic data for UX1-29 viewport and zoom checks; never used by the application."""

from collections import ChainMap
import json
from urllib.parse import urlparse


STAMP = '2026-01-01T00:00:00Z'
AGENT, TEAM, MISSION, TASK, PROJECT, GOAL, THREAD, MESSAGE, SOURCE, EXECUTION = [
    f'00000000-0000-4000-8000-{number:012d}' for number in range(5101, 5111)]
SPECIALIST = '00000000-0000-4000-8000-000000005111'
LONG = 'Review the product and coordinate the team — SKU-VERY-LONG-UNBROKEN-REFERENCE-123456789012345678901234567890'
URL = 'https://example.invalid/products/very-long-unbroken-reference-123456789012345678901234567890'


def supplemental_reads():
    """Endpoints added after the frozen v1 scenario records."""
    return {
        'work-tags': {'items': []}, f'work-inbox/{TASK}/tags': {'tags': []},
        f'projects/{PROJECT}/sites': {'items': [], 'next_cursor': None},
        f'goals/{GOAL}/missions': {'items': [], 'next_cursor': None}, f'goals/{GOAL}/progress': None,
        'manual-tasks': {'items': [], 'next_cursor': None},
        'assistant/settings': {'agent_id': None, 'version': 0},
    }


def records_for(workspace_id, *, include_supplemental=True):
    """Return a fresh synthetic record set; IDs/content/time are deterministic."""
    project = {'id': PROJECT, 'workspace_id': workspace_id, 'name': LONG, 'description': URL,
               'status': 'active', 'version': 1, 'created_at': STAMP, 'updated_at': STAMP}
    goal = {'id': GOAL, 'workspace_id': workspace_id, 'title': LONG, 'description': URL,
            'metric_name': LONG, 'metric_unit': 'USD', 'baseline_value': '1234567890.50', 'target_value': '2345678901.75',
            'direction': 'increase', 'horizon_on': '2027-01-01', 'status': 'active', 'version': 1,
            'owner_is_current_user': False, 'created_at': STAMP, 'updated_at': STAMP}
    agent = {'id': AGENT, 'workspace_id': workspace_id, 'name': LONG, 'role': LONG, 'enabled': True,
             'capabilities': ['research'], 'skills': [], 'model_profile': None, 'version': 1}
    mission = {'id': MISSION, 'workspace_id': workspace_id, 'objective': LONG, 'state': 'review_ready',
               'attempts': 1, 'error_code': None, 'proposal': {'summary': LONG, 'steps': [LONG, URL],
               'acceptance_criteria': [LONG], 'open_questions': [], 'tasks': []}}
    task = {'id': TASK, 'workspace_id': workspace_id, 'mission_id': MISSION, 'plan_sha256': 'a' * 64,
            'task_key': 'long-task', 'title': LONG, 'expected_result': URL, 'required_capabilities': ['research'],
            'owner_agent_id': AGENT, 'state': 'review_ready', 'readiness': 'review_ready', 'attempts': 1,
            'attempt_limit': 3, 'version': 1, 'prerequisite_ids': [], 'waiting_for_ids': [],
            'waiting_for_delegated_child_ids': [], 'evidence_kind': 'consultation', 'evidence_ref_id': 'fixture-advice',
            'evidence_sha256': 'b' * 64, 'review_note': None, 'review_level': None,
            'consultation_id': None, 'consultation_state': None, 'created_at': STAMP}
    thread = {'id': THREAD, 'workspace_id': workspace_id, 'title': LONG, 'agent_id': AGENT,
              'visibility': 'private', 'response_available': True, 'created_at': STAMP}
    source = {'id': SOURCE, 'workspace_id': workspace_id, 'title': LONG, 'format': 'markdown',
              'visibility': 'workspace', 'status': 'active', 'version': 1, 'current_revision': 1,
              'content_revision': 1, 'content': '# Product\n\n' + URL + '\n\n```text\n' + 'SKU-' * 90 + '\n```',
              'content_sha256': 'c' * 64, 'owner_is_current_user': False, 'created_at': STAMP}
    inbox = {'id': TASK, 'kind': 'mission', 'mission_id': MISSION, 'title': LONG, 'expected_result': URL,
             'state': 'review_ready', 'owner_agent_id': AGENT, 'owner_type': 'agent', 'owner_is_current_user': False,
             'priority': 'normal', 'due_on': None, 'created_at': STAMP}
    records = {
        'capabilities': {'mode': 'local', 'role': 'operator', 'edit': True, 'review': True, 'manage': False, 'operations': []},
        'missions': [mission], 'reviews': {'items': [{'kind': 'advisory', 'mission_id': MISSION, 'task_id': TASK,
            'title': LONG, 'state': 'review_ready'}], 'total': 1, 'offset': 0, 'truncated': False, 'release_ready': False},
        'work-inbox': {'items': [inbox], 'next_cursor': None},
        'overview/resources': {'my_conversations': 1, 'standalone_tasks': 0, 'visible_knowledge_sources': 1,
            'work_projects': [{**project, 'mission_ids': [MISSION], 'task_ids': [TASK]}], 'project_preview_truncated': False},
        'organization/agents': [agent, {**agent, 'id': SPECIALIST, 'name': 'Specialist ' + LONG}], 'organization/teams': [{'id': TEAM, 'workspace_id': workspace_id, 'name': LONG, 'member_ids': [AGENT, SPECIALIST]}],
        'organization/relations': [], 'organization/templates': [], 'skills': [],
        'organization/collaborations': [{'id': 'fixture-advice', 'mission_id': MISSION, 'parent_id': None,
            'from_agent_id': AGENT, 'to_agent_id': SPECIALIST, 'kind': 'consult', 'purpose': LONG,
            'expected_result': URL, 'state': 'returned', 'response': LONG + '\n' + URL, 'hops': 1}],
        f'model-connections/agent-bindings/{AGENT}': {'agent_id': AGENT, 'model_profile_id': None, 'version': 1, 'execution_available': False},
        f'missions/{MISSION}/tasks': [task], f'missions/{MISSION}/tasks/{TASK}/develop': None,
        f'missions/{MISSION}/tasks/{TASK}/functional-qa': None, f'missions/{MISSION}/plan/revisions': {'items': []},
        f'missions/{MISSION}/execution': {'id': EXECUTION, 'mission_id': MISSION, 'workspace_id': workspace_id,
            'worktree_id': 'fixture-tree', 'file_path': 'src/long-source-file-name.py', 'expected_sha256': 'a' * 64,
            'replacement_sha256': 'b' * 64, 'state': 'review_ready', 'error_code': None, 'attempts': 1,
            'evidence': {'before_sha256': 'a' * 64, 'after_sha256': 'b' * 64, 'file_path': 'src/long-source-file-name.py', 'recovered_prior_write': False}},
        f'missions/{MISSION}/execution/qa': None,
        'projects': {'items': [project], 'next_cursor': None}, f'projects/{PROJECT}': project,
        f'projects/{PROJECT}/work': {'missions': [{'id': MISSION, 'objective': LONG, 'state': 'review_ready'}],
            'tasks': [{'id': TASK, 'mission_id': MISSION, 'title': LONG, 'state': 'review_ready'}], 'next_mission_cursor': None, 'next_task_cursor': None},
        'goals': {'items': [goal], 'next_cursor': None}, f'goals/{GOAL}': goal,
        f'goals/{GOAL}/observations': {'items': [{'id': 'fixture-observation', 'goal_id': GOAL, 'measured_value': '2000000000.25',
            'evidence_note': LONG + URL, 'recorded_by_current_user': False, 'verification': 'unverified', 'created_at': STAMP}], 'next_cursor': None},
        'conversations': {'items': [thread], 'next_cursor': None}, f'conversations/{THREAD}': thread,
        f'conversations/{THREAD}/messages': {'items': [{'id': MESSAGE, 'conversation_id': THREAD, 'sequence': 1,
            'role': 'user', 'content': LONG + '\n' + URL, 'created_at': STAMP}], 'next_cursor': None},
        f'conversations/{THREAD}/turns': {'items': [{'id': 'fixture-turn', 'conversation_id': THREAD, 'message_id': MESSAGE,
            'state': 'completed', 'blocked_reason': '', 'run_id': None, 'response_available': True,
            'response_text': LONG + '\n\n```text\n' + 'SKU-' * 90 + '\n```', 'grounding_state': 'unverified', 'response_evidence': [], 'created_at': STAMP}], 'next_cursor': None},
        'knowledge/sources': {'items': [source], 'next_cursor': None}, f'knowledge/sources/{SOURCE}': source,
        'model-connections': [{'id': 'fixture-connection', 'workspace_id': workspace_id, 'name': LONG,
            'provider_kind': 'openai_compatible', 'transport': 'openai_chat', 'base_url': URL,
            'enabled': False, 'version': 1, 'credential_saved': False, 'connectivity': 'not_checked', 'execution_available': False}],
        'sources': [], 'checkouts': [],
        'setup': {'enabled_agents': 2, 'ready_checkouts': 0, 'ready_worktrees': 0, 'workers': [],
                  'provider_connectivity': 'not_checked', 'execution_isolation': 'not_checked', 'release_ready': False},
    }

    if include_supplemental:
        records.update(supplemental_reads())
    return records


def install(page, workspace_id, *, records=None, http_errors=None, workspace_name=LONG, operating_model='company'):
    """Intercept every API read; unexpected reads and all writes fail explicitly."""
    unexpected = []
    records = records_for(workspace_id) if records is None else ChainMap(records, supplemental_reads())
    http_errors = {} if http_errors is None else http_errors

    def respond(route):
        path = urlparse(route.request.url).path
        if route.request.method != 'GET':
            unexpected.append(route.request.method + ' ' + path)
            route.fulfill(status=405, json={'detail': 'Synthetic read-only fixture'})
        elif path == '/api/auth/session':
            route.fulfill(json={'mode': 'local', 'authenticated': True, 'platform_admin': False,
                                'identity_id': 'fixture-viewer', 'display_name': 'Synthetic viewer'})
        elif path == '/api/workspaces':
            route.fulfill(json=[{'id': workspace_id, 'name': workspace_name, 'description': URL, 'blueprint_id': 'fixture-company', 'created_at': STAMP}])
        elif path == '/api/blueprints':
            route.fulfill(json=[{'id': 'fixture-company', 'name': 'Synthetic company', 'operating_model': operating_model, 'description': LONG, 'starter_roles': []}])
        elif path.startswith(f'/api/workspaces/{workspace_id}/'):
            key = path.split(f'/api/workspaces/{workspace_id}/', 1)[1]
            if key in http_errors:
                route.fulfill(status=http_errors[key], json={'detail': 'Synthetic explicit HTTP failure'})
            elif key in records:
                route.fulfill(content_type='application/json', body=json.dumps(records[key]))
            else:
                unexpected.append(path)
                route.fulfill(status=503, json={'detail': 'Fixture read not configured'})
        else:
            unexpected.append(path)
            route.fulfill(status=404, json={'detail': 'Outside synthetic fixture scope'})

    page.route('**/api/**', respond)
    return unexpected


def sections():
    return ['overview', 'assistant', 'conversations', 'tasks', 'missions', f'missions/{MISSION}',
            f'missions/{MISSION}/tasks/{TASK}', 'projects', f'projects/{PROJECT}', 'goals',
            f'goals/{GOAL}', 'team', f'team/agents/{AGENT}', 'knowledge', 'reviews', 'settings']
