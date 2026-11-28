"""Exercise all sixteen UX1 catalog v1 states with fixed time and no live API."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

from ux1_fixture_catalog import CLOCK, STATES, VERSION, scenario
from ux1_responsive_fixtures import TASK, install


def check(page, case):
    name = case.name
    if name == 'session-expired':
        page.get_by_role('dialog', name='Sign in again to continue').wait_for()
        page.keyboard.press('Escape')
        assert page.get_by_role('dialog', name='Sign in again to continue').is_visible()
        return
    page.locator('.workspace-page-header h1,.workspace-header h1').wait_for()
    if name == 'blank':
        assert 'Set up an Agent' in page.locator('.ux-dashboard-primary').inner_text()
        assert page.get_by_text('Your team starts here', exact=True).is_visible()
    elif name == 'configured-no-provider':
        assert 'Open Agent setup' in page.locator('.ux-dashboard-primary').inner_text()
        assert 'Live agents' not in page.locator('body').inner_text()
    elif name in ('company-11-2', 'peer-team', 'graph-80', 'roster-500'):
        page.get_by_role('button', name='List', exact=True).first.click()
        roster = page.locator('.ux-team-explorer-list')
        roster.wait_for()
        expected = {'company-11-2': 11, 'peer-team': 3, 'graph-80': 12, 'roster-500': 12}[name]
        assert roster.locator('li').count() == expected
        if name == 'roster-500':
            page.get_by_label('Find an Agent', exact=True).fill('Agent 499')
            assert roster.locator('li').count() == 1
            assert roster.get_by_text('Synthetic Agent 499', exact=True).is_visible()
        else:
            page.get_by_role('button', name='Map', exact=True).first.click()
            graph = page.locator('.ux-team-explorer .react-flow__node')
            graph.first.wait_for()
            expected_nodes = {'company-11-2': 13, 'peer-team': 4, 'graph-80': 80}[name]
            page.wait_for_function('(count)=>document.querySelectorAll(".ux-team-explorer .react-flow__node").length===count', arg=expected_nodes)
    elif name == 'standalone-task':
        link = page.get_by_role('link', name='Synthetic standalone task', exact=True)
        assert link.get_attribute('href').endswith(f'/tasks/{TASK}')
        assert '/missions/' not in link.get_attribute('href')
    elif name == 'mission-two-roots-child':
        assert page.locator('.mission-task-card').count() == 3
        graph = page.get_by_role('region', name='Task dependency map', exact=True)
        graph.get_by_role('button', name='List', exact=True).click()
        stages = graph.locator('.task-dependency-stage')
        assert stages.count() == 2
        assert stages.nth(0).locator('li').count() == 2
        assert stages.nth(1).locator('li').count() == 1
        assert 'root-1, root-2' in stages.nth(1).inner_text()
    elif name == 'review-waiting':
        assert page.get_by_label('Decision for this exact evidence', exact=True).is_visible()
        assert page.get_by_text('Recorded consultation, evidence hash available', exact=True).is_visible()
    elif name == 'needs-changes':
        assert page.get_by_text('Synthetic feedback: correct the source before review.', exact=True).is_visible()
        assert page.get_by_label('Decision for this exact evidence', exact=True).count() == 0
    elif name == 'external-unknown':
        page.get_by_text('The execution outcome needs reconciliation.', exact=False).wait_for()
        assert page.get_by_text('Functional tests: not run.', exact=False).is_visible()
        assert page.get_by_role('button', name='Retry automatically', exact=False).count() == 0
    elif name == 'partial-api':
        assert page.get_by_text('Review status is unavailable', exact=True).is_visible()
        page.get_by_role('button', name='Structure', exact=True).click()
        page.get_by_text('This section is unavailable for your access.', exact=True).wait_for()
        assert page.get_by_text('Your team starts here', exact=True).count() == 0
    elif name == 'viewer':
        assert page.locator('.ux-dashboard-create').count() == 0
        assert page.get_by_role('button', name='Open Chat', exact=True).is_disabled()
    elif name in ('persian-long-labels', 'source-revoked'):
        page.locator('.knowledge-layout aside button').first.click()
        if name == 'source-revoked':
            page.get_by_role('alert').filter(has_text='Refresh the list').wait_for()
            assert page.locator('.knowledge-source-text').count() == 0
        else:
            content = page.locator('.knowledge-source-text')
            content.wait_for()
            assert content.get_attribute('dir') == 'auto'
            assert content.locator('code').inner_text().startswith('SKU-')


def run(args):
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.chrome)
        try:
            for width in (args.width,) if args.width else (390, 1440):
                for name in (args.state,) if args.state else STATES:
                    page = browser.new_page(viewport={'width': width, 'height': 900})
                    page.clock.set_fixed_time(CLOCK)
                    case = scenario(args.workspace_id, name)
                    unexpected = install(page, args.workspace_id, records=case.records, http_errors=case.http_errors,
                                         workspace_name='Synthetic UX1 — ' + name, operating_model=case.operating_model)
                    errors, writes = [], []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.on('request', lambda request: writes.append(request.url)
                            if request.method not in ('GET', 'HEAD', 'OPTIONS') else None)
                    page.goto(f'{args.base_url.rstrip("/")}/workspaces/{args.workspace_id}/{case.route}', wait_until='networkidle')
                    check(page, case)
                    assert page.evaluate('Date.now()') == int(CLOCK.timestamp() * 1000)
                    assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
                    assert not unexpected and not writes and not errors, (name, unexpected, writes, errors)
                    results.append({'state': name, 'width': width, 'fingerprint': case.fingerprint(),
                                    'clock': CLOCK.isoformat(), 'writes': 0, 'pageerrors': 0, 'pass': True})
                    print(json.dumps(results[-1]), flush=True)
                    page.close()
        finally:
            browser.close()
    report = Path(args.report)
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps({'catalog_version': VERSION, 'synthetic_only': True, 'results': results}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5175')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    parser.add_argument('--state', choices=STATES)
    parser.add_argument('--width', type=int, choices=[390, 1440])
    parser.add_argument('--report', default='.local/ux-audit/ux1-31/catalog.json')
    run(parser.parse_args())
