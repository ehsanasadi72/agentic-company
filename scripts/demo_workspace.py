"""Seed a fictional project in the trusted Local instance."""
import argparse
import json
from dataclasses import dataclass
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener
from uuid import NAMESPACE_URL, uuid5

NAME = 'Agentic Company sample studio'
DESCRIPTION = 'Synthetic onboarding workspace for the Agentic Company sample script.'
LOCAL_HTTP = build_opener(ProxyHandler({}))


@dataclass(frozen=True)
class Sample:
    project: str
    description: str
    source_title: str
    source_content: str
    review: tuple[str, str]
    follow_up: tuple[str, str]
    project_label: str
    source_label: str


SAMPLES = {
    'workshop': Sample(
        project='Community workshop',
        description='Practice reviewing a workshop invitation with fictional data.',
        source_title='Sample workshop invitation',
        source_content="""# Community workshop invitation

This fictional workshop introduces volunteer mentors to a shared agenda.

- Welcome and introductions, 15 minutes.
- Work in pairs on a sample project, 30 minutes.
- Share questions and next steps, 15 minutes.

Before sending, confirm the event date, time zone, and access instructions.
""",
        review=(
            'Review the workshop invitation',
            'Read Sample workshop invitation in Knowledge. Record the confirmed agenda and any missing event or access details.',
        ),
        follow_up=(
            'Prepare the final workshop invitation',
            'Use the reviewed draft and address each open item. Save a final version for the organizer.',
        ),
        project_label='Workshop project',
        source_label='Invitation draft',
    ),
    'software': Sample(
        project='Preview service release',
        description='Practice collecting preview verification evidence before writing release notes.',
        source_title='Preview release checklist',
        source_content="""# Preview release checklist

Use the Agentic Company Local installation as the preview service for this exercise.

1. Run `curl -fsS -w '\\nHTTP %{http_code}\\n' http://localhost:5173/api/health`.
   Use your configured Local Web port if it differs.
2. Confirm HTTP 200 and a JSON response with `status: ok` and `scope: api-only`.
3. Record the command, observed result, and UTC time in the verification task.
   If the check fails, leave the task open and record the issue before retrying.
4. Use the recorded result to write a draft release note that states what the endpoint verifies.

The API health route checks API availability. Database, workers, and model access need separate checks.
""",
        review=(
            'Verify the preview health endpoint',
            'Follow Preview release checklist in Knowledge. Record the command, HTTP status, JSON response, and UTC time.',
        ),
        follow_up=(
            'Write preview release notes',
            'Use the verification task evidence to draft a release note with the observed result and the scope of the check.',
        ),
        project_label='Software project',
        source_label='Release checklist',
    ),
}


def request(base, path, body=None, *, method=None):
    data = json.dumps(body).encode() if body is not None else None
    with LOCAL_HTTP.open(Request(base + path, data=data, method=method,
                                 headers={'Content-Type': 'application/json'}), timeout=10) as response:
        return json.load(response)


def seed_example(api, scenario='workshop'):
    sample = SAMPLES[scenario]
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
        return str(uuid5(NAMESPACE_URL, f'agentic-company:{workspace_id}:{scenario}:{resource}'))

    project = request(api, scope + '/projects', {'request_id': key('project'), 'name': sample.project,
        'description': sample.description})
    if project['status'] != 'active':
        raise SystemExit('The example project is archived. Use an active Local sample workspace.')
    source = request(api, scope + '/knowledge/sources', {'request_id': key('draft'), 'title': sample.source_title,
        'format': 'markdown', 'visibility': 'workspace', 'content': sample.source_content})

    task_path = scope + '/manual-tasks'
    tasks = []
    for resource, (title, expected_result) in (('review', sample.review), ('final', sample.follow_up)):
        task = request(api, task_path, {'request_id': key(resource), 'assign_to_self': True,
            'title': title, 'expected_result': expected_result})
        request(api, f"{scope}/projects/{project['id']}/tasks/{task['id']}", method='PUT')
        tasks.append(task)
    review, final = tasks
    # Set the example dependency on a new task, preserving later operator edits on replays.
    if final['version'] == 1:
        request(api, f"{task_path}/{final['id']}/relationships",
                {'expected_version': 1, 'goal_id': None, 'prerequisite_ids': [review['id']]}, method='PUT')
    return workspace_id, project['id'], source['id']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', choices=SAMPLES, default='workshop')
    parser.add_argument('--api-port', type=int, default=8000)
    parser.add_argument('--web-port', type=int, default=5173)
    args = parser.parse_args()
    if not (1 <= args.api_port <= 65535 and 1 <= args.web_port <= 65535):
        parser.error('Ports must be between 1 and 65535.')
    api = f'http://127.0.0.1:{args.api_port}/api'
    try:
        workspace_id, project_id, source_id = seed_example(api, args.scenario)
    except HTTPError as error:
        raise SystemExit(f'Local API rejected the example (HTTP {error.code}). Check the Local service and retry.') from None
    except (TimeoutError, URLError):
        raise SystemExit('The Local API is unavailable. Run make local-smoke or check --api-port.') from None
    web = f'http://localhost:{args.web_port}/workspaces/{workspace_id}'
    sample = SAMPLES[args.scenario]
    print(f'{sample.project_label}: {web}/projects/{project_id}')
    print(f'{sample.source_label}: {web}/knowledge/{source_id}')
    print(f'Sample tasks: {web}/tasks')


if __name__ == '__main__':
    main()
