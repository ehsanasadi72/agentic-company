"""Read-only, intercepted browser checks for the workspace design recovery.

Exercises the built React app through its normal routes. This is synthetic UI
evidence, not an API, provider, permission-enforcement or release acceptance test.
All unexpected API routes and every attempted mutation fail the run.
"""
import argparse
import json
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import expect, sync_playwright

from ux1_responsive_fixtures import AGENT, MISSION, PROJECT, SPECIALIST, TASK, install, records_for

WORKSPACE = '12345678-1234-4123-8123-123456789abc'
SECOND_PROJECT = '00000000-0000-4000-8000-000000005120'
MANUAL_TASK = '00000000-0000-4000-8000-000000005121'
SECOND_MISSION = '00000000-0000-4000-8000-000000005122'
SECOND_TASK = '00000000-0000-4000-8000-000000005123'
REPORT = '00000000-0000-4000-8000-000000005124'
PLAN = 'a' * 64


def recovery_records():
    records = records_for(WORKSPACE)
    mission = records['missions'][0]
    mission.update(objective='Prepare the release brief', state='approved', plan_sha256=PLAN)
    mission['proposal'].update(summary='A concise release brief grounded in the recorded preview checks.',
        steps=['Review the preview checks.', 'Prepare the release brief.'],
        acceptance_criteria=['Claims match the recorded checks.'], open_questions=[])
    second = {**mission, 'id': SECOND_MISSION, 'objective': 'Prepare the workshop invitation',
        'proposal': {**mission['proposal'], 'summary': 'An invitation with the confirmed agenda and open questions.'}}
    records['missions'].append(second)
    project = records['projects']['items'][0]
    project.update(name='Preview service release', description='Turn the recorded checks into a clear team brief.')
    second_project = {**project, 'id': SECOND_PROJECT, 'name': 'Community workshop',
        'description': 'Give attendees the details they need.'}
    records['projects']['items'].append(second_project)
    records['overview/resources']['work_projects'] = [
        {**project, 'mission_ids': [MISSION], 'task_ids': [TASK]},
        {**second_project, 'mission_ids': [SECOND_MISSION], 'task_ids': [SECOND_TASK]},
    ]
    agents = records['organization/agents']
    agents[0].update(name='Coordinator', role='Planning and coordination', capabilities=['research'])
    agents[1].update(name='Researcher', role='Source review', capabilities=['research'])
    task = records[f'missions/{MISSION}/tasks'][0]
    task.update(title='Review the source notes', expected_result='A source summary with the remaining gaps.',
        version=3, work_reports=[{'id': REPORT, 'kind': 'local_validation',
            'summary': 'The recorded preview checks include the Home route and the work queue.\n\nIndependent QA is still pending.',
            'created_at': '2026-01-01T13:00:00Z', 'task_version': 2, 'artifact_sha256': 'c' * 64, 'artifact': None}])
    other_task = {**task, 'id': SECOND_TASK, 'mission_id': SECOND_MISSION, 'title': 'Review the workshop invitation',
        'evidence_ref_id': 'workshop-advice', 'work_reports': []}
    records[f'missions/{SECOND_MISSION}/tasks'] = [other_task]
    collaboration = records['organization/collaborations'][0]
    collaboration.update(response='## Preview release · source review\n\n**Recorded scope.** The source notes describe the Home and work-queue checks.\n\n**Open item.** Confirm the remaining evidence before publication.',
        purpose='Review the preview notes', expected_result='A source summary')
    records['organization/collaborations'].append({**collaboration, 'id': 'workshop-advice',
        'mission_id': SECOND_MISSION, 'response': '## Workshop invitation\n\nThe agenda is recorded. Confirm the venue before sharing.'})
    inbox = records['work-inbox']['items'][0]
    inbox.update(title=task['title'], expected_result=task['expected_result'], projects=[{'id': PROJECT, 'name': project['name']}])
    records['work-inbox']['items'].extend([
        {**inbox, 'id': SECOND_TASK, 'mission_id': SECOND_MISSION, 'title': other_task['title'],
            'projects': [{'id': SECOND_PROJECT, 'name': second_project['name']}]},
        {**inbox, 'id': MANUAL_TASK, 'kind': 'standalone', 'mission_id': None, 'title': 'Write the preview release notes',
            'state': 'pending', 'owner_agent_id': None, 'owner_type': 'human', 'owner_is_current_user': True},
    ])
    records['reviews'].update(items=[{'kind': 'task', 'mission_id': value['mission_id'], 'task_id': value['id'],
        'title': value['title'], 'state': 'review_ready', 'task_version': 3, 'evidence_sha256': 'b' * 64}
        for value in (task, other_task)], total=2)
    records['conversations'] = {'items': [], 'next_cursor': None}
    records[f'missions/{MISSION}/execution'] = None
    records[f'missions/{SECOND_MISSION}/execution'] = None
    records[f'missions/{SECOND_MISSION}/plan/revisions'] = {'items': []}
    return records


def run(args):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    checks, captures = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=args.chrome, headless=True)
        try:
            for width in (1440, 390, 320):
                for appearance in ('dark', 'light'):
                    page = browser.new_page(viewport={'width': width, 'height': 900}, color_scheme=appearance)
                    page.set_default_timeout(10000)
                    records, failures, requests, http_errors = recovery_records(), [], [], {}
                    unexpected = install(page, WORKSPACE, records=records, http_errors=http_errors, workspace_name='Sample studio', operating_model='team')
                    page.on('pageerror', lambda error: failures.append(str(error)))
                    page.on('request', lambda request: requests.append(request.url) if '/api/' in request.url else None)

                    def filtered(route):
                        if route.request.method != 'GET':
                            unexpected.append(route.request.method + ' ' + route.request.url)
                            route.fulfill(status=405, json={'detail': 'Synthetic read-only fixture'})
                            return
                        query = parse_qs(urlparse(route.request.url).query)
                        values = records['work-inbox']['items']
                        if query.get('owner') == ['mine']:
                            values = [item for item in values if item['owner_is_current_user']]
                        if query.get('q'):
                            values = [item for item in values if query['q'][0].casefold() in item['title'].casefold()]
                        route.fulfill(json={'items': values, 'next_cursor': None})

                    page.route('**/work-inbox?*', filtered)
                    for label, section in [('home', 'overview'), ('work', 'tasks'), ('mission', f'missions/{MISSION}')]:
                        page.goto(f'{args.base_url.rstrip("/")}/workspaces/{WORKSPACE}/{section}', wait_until='networkidle')
                        if label == 'home':
                            expect(page.get_by_role('heading', name='Let’s move work forward.')).to_be_visible()
                            expect(page.locator('.overview-project-card')).to_have_count(2)
                            expect(page.locator('.overview-focus')).to_contain_text('2 decisions')
                            assert page.locator('.overview-context').get_attribute('open') is None
                            # A normal route transition preserves both the request and optional context.
                            page.get_by_role('textbox', name='Ask the Assistant').fill('Prepare the release brief from the saved checks.')
                            page.locator('.overview-context > summary').click()
                            page.get_by_label('Project context', exact=True).select_option(PROJECT)
                            page.locator('input[type=file]').set_input_files({'name': 'preview-notes.txt', 'mimeType': 'text/plain', 'buffer': b'Synthetic preview checks.'})
                            page.get_by_role('button', name='Open Assistant', exact=True).click()
                            expect(page.get_by_role('textbox', name='Message the Assistant')).to_have_value('Prepare the release brief from the saved checks.')
                            expect(page.get_by_label('Project context', exact=True)).to_have_value(PROJECT)
                            expect(page.get_by_role('list', name='Draft attachments')).to_contain_text('preview-notes.txt')
                            page.go_back(wait_until='networkidle')
                            expect(page.get_by_role('textbox', name='Ask the Assistant')).to_have_value('Prepare the release brief from the saved checks.')
                            expect(page.locator('.overview-context-selection')).to_contain_text('Preview service release')
                            expect(page.locator('.overview-context-selection')).to_contain_text('1 attachment')
                            checks.append(f'{width}/{appearance}: Home request/context/file navigation retained')
                        elif label == 'work':
                            expect(page.get_by_role('button', name='Filters', exact=False)).to_be_visible()
                            # The toolbar must send server filters, not filter only a loaded subset.
                            page.get_by_role('button', name='My tasks', exact=True).click()
                            expect(page.locator('.work-inbox')).to_contain_text('Write the preview release notes')
                            page.wait_for_timeout(150)
                            assert any('owner=mine' in url for url in requests), requests
                            page.get_by_role('button', name='All tasks', exact=True).click()
                            checks.append(f'{width}/{appearance}: Work server ownership filter')
                        else:
                            expect(page.get_by_role('heading', name='Results from this mission')).to_be_visible()
                            expect(page.locator('.mission-result-preview')).to_contain_text('Preview release · source review')
                            expect(page.locator('.mission-result-preview')).to_contain_text('Task version 3')
                            expect(page.locator('.mission-result-preview')).to_contain_text('Advice needs review')
                            advice_link = page.get_by_role('link', name='Inspect task advice')
                            assert 'revision=3' in advice_link.get_attribute('href')
                            page.get_by_role('button', name='Local validation report', exact=False).click()
                            expect(page.locator('.mission-result-preview')).to_contain_text('Report recorded')
                            expect(page.locator('.mission-result-preview')).to_contain_text('Reported at task version 2')
                            expect(page.get_by_role('link', name='Download report')).to_have_count(0)
                            page.get_by_role('button', name='Recorded advice', exact=False).click()
                            checks.append(f'{width}/{appearance}: Scoped recorded advice/report and exact revision link')
                        page.evaluate('window.scrollTo(0, 0)')
                        page.wait_for_timeout(100)
                        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), (width, appearance, label, 'page overflow')
                        filename = f'{label}-{appearance}-{width}.png'
                        page.screenshot(path=str(output / filename), full_page=False)
                        captures.append(filename)
                        assert not unexpected and not failures, (label, unexpected, failures)
                        checks.append(f'{width}/{appearance}: {label} renders without errors or page overflow')
                    # Lost access must remove the private result immediately, not display an empty success.
                    http_errors['capabilities'] = 403
                    page.evaluate("window.dispatchEvent(new Event('agentic_company:permissions-refresh'))")
                    expect(page.locator('.mission-result-preview')).to_have_count(0)
                    checks.append(f'{width}/{appearance}: access refresh clears result preview')
                    page.close()
        finally:
            browser.close()
    report = {'status': 'PASS', 'evidence_kind': 'synthetic browser fixture', 'executed': len(checks), 'failed': 0,
        'skipped': 0, 'checks': checks, 'screenshots': captures,
        'not_run': ['Live API mutations', 'Model-provider execution', 'Real OIDC', 'Docker/restore', 'User acceptance']}
    (output / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5173')
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    if urlparse(args.base_url).hostname not in ('127.0.0.1', 'localhost', '::1'):
        parser.error('Use a loopback-only preview; this check must not target a deployed installation.')
    run(args)
