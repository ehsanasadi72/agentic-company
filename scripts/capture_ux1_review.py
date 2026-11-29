"""Prepare a private UX1-35 review gallery using only synthetic read fixtures.

Capturing images does not constitute human visual approval or usability success.
"""

import argparse
from datetime import datetime, timezone
import html
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from ux1_fixture_catalog import CLOCK, scenario
from ux1_responsive_fixtures import AGENT, PROJECT, MISSION, TASK, SPECIALIST, TEAM, install, records_for


REVIEW_ROUTES = [
    ('overview-populated', 'overview'), ('agent-profile', f'team/agents/{AGENT}'),
    ('conversation', 'conversations'), ('task-inbox', 'tasks'),
    ('task-evidence', f'missions/{MISSION}/tasks/{TASK}'), ('team', 'team'), ('team-recorded', 'team'),
    ('project', f'projects/{PROJECT}'), ('knowledge', 'knowledge'), ('review-inbox', 'reviews'),
]


def review_records(workspace_id):
    data = records_for(workspace_id)
    agents = data['organization/agents']
    agents[0].update(name='Synthetic Catalog Lead', role='Catalog manager')
    agents[1].update(name='Synthetic Reviewer', role='Independent reviewer')
    for index in range(2, 11):
        agents.append({**agents[0], 'id': f'00000000-0000-4000-8000-{8500+index:012d}',
                       'name': f'Synthetic specialist {index+1}', 'role': 'Specialist', 'enabled': index < 8})
    data['organization/teams'] = [
        {'id': TEAM, 'workspace_id': workspace_id, 'name': 'Catalog', 'member_ids': [a['id'] for a in agents[:8]]},
        {'id': '00000000-0000-4000-8000-000000008599', 'workspace_id': workspace_id,
         'name': 'Technical', 'member_ids': [a['id'] for a in agents[8:]]},
    ]
    data['missions'][0]['objective'] = 'Prepare product draft evidence'
    data['missions'][0]['proposal'].update(summary='Prepare and independently review bounded drafts.',
        steps=['Collect source facts', 'Prepare a draft', 'Review evidence'], acceptance_criteria=['Missing facts remain explicit'])
    data[f'missions/{MISSION}/tasks'][0].update(title='Review product draft', expected_result='Report missing specifications')
    data['work-inbox']['items'][0].update(title='Review product draft', expected_result='Report missing specifications')
    data['reviews']['items'][0]['title'] = 'Review product draft'
    data['projects']['items'][0]['name'] = 'Catalog refresh'
    data[f'projects/{PROJECT}']['name'] = 'Catalog refresh'
    for item in data['overview/resources']['work_projects']:
        item['name'] = 'Catalog refresh'
    requests = data['organization/collaborations']
    requests[0].update(purpose='Inspect product facts', expected_result='Advice with missing facts', response='Synthetic advice: a specification is missing.')
    requests.extend([
        {**requests[0], 'id': 'fixture-delegation', 'kind': 'delegate', 'parent_id': None,
         'to_agent_id': agents[8]['id'], 'purpose': 'Prepare a bounded technical draft', 'response': None},
        {**requests[0], 'id': 'fixture-child-return', 'kind': 'report', 'parent_id': 'fixture-delegation',
         'from_agent_id': agents[8]['id'], 'to_agent_id': SPECIALIST, 'purpose': 'Return the draft for independent review',
         'response': 'Synthetic child return; review remains required.'},
    ])
    return data


def run(args):
    if urlparse(args.base_url).hostname not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('The review gallery is limited to Local synthetic fixtures.')
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    captures = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.chrome)
        try:
            for width, height in ((1440, 900), (390, 844)):
                cases = [(name, route, review_records(args.workspace_id), {}) for name, route in REVIEW_ROUTES]
                for name in ('blank', 'configured-no-provider', 'partial-api'):
                    case = scenario(args.workspace_id, name)
                    cases.append(('overview-' + name, case.route, case.records, case.http_errors))
                for name, route, records, failures in cases:
                    page = browser.new_page(viewport={'width': width, 'height': height}, reduced_motion='reduce')
                    page.clock.set_fixed_time(CLOCK)
                    unexpected = install(page, args.workspace_id, records=records, http_errors=failures,
                                         workspace_name='Synthetic review workspace')
                    writes, errors = [], []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.on('request', lambda request: writes.append(request.url)
                            if request.method not in ('GET', 'HEAD', 'OPTIONS') else None)
                    page.goto(f'{args.base_url.rstrip("/")}/workspaces/{args.workspace_id}/{route}', wait_until='networkidle')
                    page.locator('.workspace-header h1,.workspace-page-header h1').wait_for()
                    if route == 'knowledge':
                        page.locator('.knowledge-layout aside button').first.click()
                        page.locator('.knowledge-source-text').wait_for()
                    if name == 'team-recorded':
                        page.get_by_role('button', name='Recorded', exact=True).click()
                        page.locator('.ux-team-collaboration summary').last.click()
                    assert not unexpected and not writes and not errors, (name, unexpected, writes, errors)
                    filename = f'{name}-{width}.png'
                    page.screenshot(path=str(output / filename), full_page=True)
                    captures.append({'name': name, 'width': width, 'file': filename, 'route': route})
                    page.close()
        finally:
            browser.close()
    cards = ''.join(f'<article><h2>{html.escape(item["name"])} · {item["width"]}</h2>'
                    f'<a href="{html.escape(item["file"])}"><img loading="lazy" src="{html.escape(item["file"])}"'
                    f' alt="Synthetic {html.escape(item["name"])} at {item["width"]} pixels"></a></article>' for item in captures)
    (output / 'index.html').write_text('<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"><title>Agentic Company Local review</title>'
        '<style>body{background:#0b1018;color:#edf2fa;font:15px system-ui;margin:24px}main{display:grid;'
        'grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:24px}article{min-width:0}img{width:100%;'
        'border:1px solid #65758e;border-radius:10px}h2{font-size:16px}</style>'
        '<h1>Agentic Company Local review · synthetic data</h1><p>Review packet only. Human approval is pending.</p>'
        '<p>Review: workspace understanding; private Chat; exact Task evidence; collaboration; source trust.</p>'
        '<main>' + cards + '</main></html>')
    (output / 'review.json').write_text(json.dumps({'timestamp': datetime.now(timezone.utc).isoformat(),
        'human_visual_acceptance': 'PENDING', 'usability_scenarios': ['S1', 'S2', 'S3', 'S4', 'S5'],
        'synthetic_only': True, 'captures': captures}, indent=2))
    print(json.dumps({'captures': len(captures), 'human_visual_acceptance': 'PENDING'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5173')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    parser.add_argument('--output', default='.local/ux-audit/ux1-35')
    run(parser.parse_args())
