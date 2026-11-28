"""Create example business Tasks through the local API without model traffic."""
import argparse
import json
from urllib.request import Request, urlopen
from uuid import NAMESPACE_URL, uuid5

NAME = 'Agentic Company sample studio'
DESCRIPTION = 'Synthetic onboarding workspace for the Agentic Company sample script.'
TASKS = (
    ('Outline the release notes', 'Describe the intended changes and the evidence required before release.'),
    ('Review the accessibility checklist', 'Record the keyboard navigation and small-screen checks that passed.'),
)


def request(base, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    with urlopen(Request(base + path, data=data, headers={'Content-Type':'application/json'}), timeout=10) as response:
        return json.load(response)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api-port', type=int, default=8000)
    parser.add_argument('--web-port', type=int, default=5173)
    args = parser.parse_args()
    api = f'http://127.0.0.1:{args.api_port}/api'
    workspaces = request(api, '/workspaces')
    existing = [item for item in workspaces if item['name'] == NAME and not item.get('archived_at')]
    if any(item['description'] != DESCRIPTION for item in existing) or len(existing) > 1:
        raise SystemExit('The example workspace name is already in use. Choose a clean Local instance.')
    workspace = existing[0] if existing else request(api, '/workspaces',
        {'name': NAME, 'description': DESCRIPTION, 'blueprint_id': 'collaborative-team'})
    workspace_id = workspace['id']
    for title, outcome in TASKS:
        request(api, f'/workspaces/{workspace_id}/manual-tasks', {
            'request_id': str(uuid5(NAMESPACE_URL, f'agentic-company:{workspace_id}:{title}')),
            'title': title, 'expected_result': outcome, 'assign_to_self': True,
        })
    print(f'Open the sample Tasks at http://localhost:{args.web_port}/workspaces/{workspace_id}/tasks')


if __name__ == '__main__':
    main()
