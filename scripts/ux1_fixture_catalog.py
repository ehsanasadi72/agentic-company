"""UX1 fixture catalog v1. Entirely synthetic, never imported by the product.

No account export, real credentials, Provider response or successful execution is
represented here. All reads are intercepted and all writes fail in the harness.
"""

from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json

from ux1_responsive_fixtures import AGENT, TEAM, MISSION, TASK, SOURCE, records_for


VERSION = 1
CLOCK = datetime(2026, 11, 17, 12, tzinfo=timezone.utc)
STATES = (
    'blank', 'configured-no-provider', 'company-11-2', 'peer-team',
    'standalone-task', 'mission-two-roots-child', 'review-waiting', 'needs-changes',
    'external-unknown', 'partial-api', 'viewer', 'session-expired',
    'persian-long-labels', 'graph-80', 'roster-500', 'source-revoked',
)


@dataclass
class Scenario:
    name: str
    route: str
    records: dict
    http_errors: dict
    operating_model: str = 'company'

    def fingerprint(self):
        value = {'version': VERSION, 'clock': CLOCK.isoformat(), 'name': self.name,
                 'route': self.route, 'records': self.records, 'http_errors': self.http_errors,
                 'operating_model': self.operating_model}
        return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def fixed_id(number):
    return f'00000000-0000-4000-8000-{number:012d}'


def scenario(workspace_id, name):
    if name not in STATES:
        raise ValueError('Unknown UX1 fixture state: ' + name)
    data = records_for(workspace_id, include_supplemental=False)
    errors, route, model = {}, 'overview', 'company'
    tasks_key = f'missions/{MISSION}/tasks'
    task = data[tasks_key][0]

    if name in ('blank', 'configured-no-provider'):
        for key in ('missions', 'organization/relations', 'organization/collaborations'):
            data[key] = []
        for key in ('projects', 'goals', 'conversations', 'knowledge/sources', 'work-inbox'):
            data[key] = {'items': [], 'next_cursor': None}
        data['reviews'] = {'items': [], 'total': 0, 'offset': 0, 'truncated': False, 'release_ready': False}
        data['overview/resources'] = {'my_conversations': 0, 'standalone_tasks': 0,
                                     'visible_knowledge_sources': 0, 'work_projects': [], 'project_preview_truncated': False}
        data[tasks_key] = []
        data['model-connections'] = []
        for key in list(data):
            if key.startswith(('missions/', 'projects/', 'goals/', 'conversations/', 'knowledge/sources/')):
                del data[key]
        if name == 'blank':
            data['organization/agents'], data['organization/teams'] = [], []
            data['setup']['enabled_agents'] = 0
            model = 'custom'

    if name in ('company-11-2', 'peer-team', 'graph-80', 'roster-500'):
        count = {'company-11-2': 11, 'peer-team': 3, 'graph-80': 79, 'roster-500': 500}[name]
        prototype = data['organization/agents'][0]
        agents = [{**deepcopy(prototype), 'id': fixed_id(6000 + i), 'name': f'Synthetic Agent {i:03}',
                   'role': 'Synthetic specialist', 'enabled': i < 8 if name == 'company-11-2' else i % 2 == 0}
                  for i in range(count)]
        data['organization/agents'] = agents
        data['organization/collaborations'] = []
        if name == 'roster-500':
            data['organization/teams'] = []
        elif name == 'company-11-2':
            data['organization/teams'] = [
                {'id': fixed_id(7001), 'workspace_id': workspace_id, 'name': 'Synthetic Catalog', 'member_ids': [a['id'] for a in agents[:8]]},
                {'id': fixed_id(7002), 'workspace_id': workspace_id, 'name': 'Synthetic Technical', 'member_ids': [a['id'] for a in agents[8:]]},
            ]
        else:
            data['organization/teams'] = [{'id': TEAM, 'workspace_id': workspace_id,
                'name': 'Synthetic peer team' if name == 'peer-team' else 'Synthetic large graph',
                'member_ids': [a['id'] for a in agents]}]
        data['organization/relations'] = [{'id': fixed_id(7100), 'source_id': agents[0]['id'],
            'target_id': agents[1]['id'], 'kind': 'peers'}] if name == 'peer-team' else []
        route, model = 'team', 'team' if name == 'peer-team' else 'company'

    if name == 'standalone-task':
        route = 'tasks'
        item = data['work-inbox']['items'][0]
        item.update({'kind': 'standalone', 'mission_id': None, 'title': 'Synthetic standalone task',
                     'owner_type': 'human', 'owner_agent_id': None, 'owner_is_current_user': True, 'state': 'pending'})

    if name == 'mission-two-roots-child':
        route = f'missions/{MISSION}'
        data['missions'][0]['state'] = 'approved'
        roots = [{**deepcopy(task), 'id': fixed_id(7200 + i), 'task_key': f'root-{i+1}',
                  'title': f'Synthetic root {i+1}', 'state': 'pending', 'readiness': 'ready_to_start',
                  'evidence_kind': None, 'evidence_ref_id': None, 'evidence_sha256': None} for i in range(2)]
        child = {**deepcopy(roots[0]), 'id': fixed_id(7202), 'task_key': 'dependent', 'title': 'Synthetic dependent',
                 'prerequisite_ids': [root['id'] for root in roots], 'waiting_for_ids': [root['id'] for root in roots],
                 'readiness': 'waiting'}
        data[tasks_key] = roots + [child]
        for item in data[tasks_key]:
            data[f'missions/{MISSION}/tasks/{item["id"]}/develop'] = None
            data[f'missions/{MISSION}/tasks/{item["id"]}/functional-qa'] = None

    if name in ('review-waiting', 'needs-changes', 'external-unknown'):
        route = f'missions/{MISSION}/tasks/{TASK}'
    if name == 'needs-changes':
        task.update({'state': 'needs_changes', 'review_note': 'Synthetic feedback: correct the source before review.'})
    if name == 'external-unknown':
        data[f'missions/{MISSION}/tasks/{TASK}/develop'] = {
            'task_id': TASK, 'state': 'execution_interrupted', 'patch_id': fixed_id(7300), 'patch_state': 'accepted',
            'execution_id': fixed_id(7301), 'execution_state': 'interrupted', 'static_qa_state': None,
            'functional_tests': 'not_run', 'functional_qa': None, 'release_ready': False,
            'error_code': 'EXECUTION_OUTCOME_UNKNOWN'}
    if name == 'partial-api':
        errors = {'organization/agents': 403, 'reviews': 503}
    if name == 'viewer':
        data['capabilities'] = {'mode': 'oidc', 'role': 'viewer', 'edit': False, 'review': False, 'manage': False, 'operations': []}
    if name == 'session-expired':
        errors = {'capabilities': 401}
    if name == 'persian-long-labels':
        route = 'knowledge'
    if name == 'source-revoked':
        route = 'knowledge'
        # A formerly readable list row, followed by an explicit inaccessible detail.
        errors = {f'knowledge/sources/{SOURCE}': 404}
    return Scenario(name, route, data, errors, model)
