"""Seed a fictional workshop project in the trusted Local instance."""
import argparse
import json
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import NAMESPACE_URL, uuid5

NAME = 'Agentic Company sample studio'
DESCRIPTION = 'Synthetic onboarding workspace for the Agentic Company sample script.'
PROJECT = 'Community workshop'
DRAFT_TITLE = 'Sample workshop invitation'
DRAFT = """# Community workshop invitation

This fictional workshop introduces volunteer mentors to a shared agenda.

- Welcome and introductions, 15 minutes.
- Work in pairs on a sample project, 30 minutes.
- Share questions and next steps, 15 minutes.

Before sending, confirm the event date, time zone, and access instructions.
"""
LOCAL_HTTP = build_opener(ProxyHandler({}))


def request(base, path, body=None, *, method=None):
    data = json.dumps(body).encode() if body is not None else None
    with LOCAL_HTTP.open(Request(base + path, data=data, method=method,
                                 headers={'Content-Type': 'application/json'}), timeout=10) as response:
        return json.load(response)


def seed_example(api):
    session = request(api, '/auth/session')
    if session['mode'] != 'local':
        raise SystemExit('Run the example against a trusted Local instance.')
    workspaces = request(api, '/workspaces')
    existing = [item for item in workspaces if item['name'] == NAME and not item.get('archived_at')]
    if len(existing) > 1 or any(item['description'] != DESCRIPTION or
                                item['blueprint_id'] != 'collaborative-team' for item in existing):
        raise SystemExit('The example workspace name is already in use. Choose a clean Local instance.')
    workspace = existing[0] if existing else request(api, '/workspaces',
        {'name': NAME, 'description': DESCRIPTION, 'blueprint_id': 'collaborative-team'})
    workspace_id = workspace['id']
    scope = f'/workspaces/{workspace_id}'

    def key(resource):
        return str(uuid5(NAMESPACE_URL, f'agentic-company:{workspace_id}:workshop:{resource}'))

    project = request(api, scope + '/projects', {'request_id': key('project'), 'name': PROJECT,
        'description': 'Practice reviewing a workshop invitation with fictional data.'})
    if project['status'] != 'active':
        raise SystemExit('The example project is archived. Use an active Local sample workspace.')
    draft = request(api, scope + '/knowledge/sources', {'request_id': key('draft'), 'title': DRAFT_TITLE,
        'format': 'markdown', 'visibility': 'workspace', 'content': DRAFT})

    task_path = scope + '/manual-tasks'
    review = request(api, task_path, {'request_id': key('review'), 'assign_to_self': True,
        'title': 'Review the workshop invitation',
        'expected_result': 'Read Sample workshop invitation in Knowledge. Record the confirmed agenda and any missing event or access details.'})
    final = request(api, task_path, {'request_id': key('final'), 'assign_to_self': True,
        'title': 'Prepare the final workshop invitation',
        'expected_result': 'Use the reviewed draft and address each open item. Save a final version for the organizer.'})
    for task in (review, final):
        request(api, f"{scope}/projects/{project['id']}/tasks/{task['id']}", method='PUT')
    # Set the example dependency on a new task, preserving later operator edits on replays.
    if final['version'] == 1:
        request(api, f"{task_path}/{final['id']}/relationships",
                {'expected_version': 1, 'goal_id': None, 'prerequisite_ids': [review['id']]}, method='PUT')
    return workspace_id, project['id'], draft['id']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api-port', type=int, default=8000)
    parser.add_argument('--web-port', type=int, default=5173)
    args = parser.parse_args()
    if not (1 <= args.api_port <= 65535 and 1 <= args.web_port <= 65535):
        parser.error('Ports must be between 1 and 65535.')
    api = f'http://127.0.0.1:{args.api_port}/api'
    try:
        workspace_id, project_id, source_id = seed_example(api)
    except HTTPError as error:
        raise SystemExit(f'Local API rejected the example (HTTP {error.code}). Check the Local service and retry.') from None
    except (TimeoutError, URLError):
        raise SystemExit('The Local API is unavailable. Run make local-smoke or check --api-port.') from None
    web = f'http://localhost:{args.web_port}/workspaces/{workspace_id}'
    print(f'Workshop project: {web}/projects/{project_id}')
    print(f'Invitation draft: {web}/knowledge/{source_id}')
    print(f'Sample tasks: {web}/tasks')


if __name__ == '__main__':
    main()
