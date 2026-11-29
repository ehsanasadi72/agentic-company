"""Synthetic 500-profile roster: bounded rendering, search, filters and inspector."""

import argparse
import json
from datetime import datetime, timezone

from playwright.sync_api import sync_playwright


def run(base_url, workspace_id, chrome):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=chrome)
        try:
            results = []
            for width in (1440, 390):
                page = browser.new_page(viewport={'width': width, 'height': 900})
                page.clock.install(time=datetime(2026, 11, 17, 12, tzinfo=timezone.utc))
                errors, writes = [], []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('request', lambda request: writes.append(request.url)
                        if request.method not in ('GET', 'HEAD', 'OPTIONS') else None)
                profiles = [{'id': f'fixture-profile-{i:03}', 'workspace_id': workspace_id,
                             'name': f'Fixture Agent {i:03}', 'role': 'Researcher SKU-123', 'enabled': i % 2 == 0,
                             'capabilities': ['research'], 'skills': [], 'model_profile': None, 'version': 1}
                            for i in range(500)]
                root = f'**/api/workspaces/{workspace_id}/organization/'
                page.route(root + 'agents', lambda route: route.fulfill(json=profiles))
                page.route(root + 'teams', lambda route: route.fulfill(json=[]))
                page.route(root + 'relations', lambda route: route.fulfill(json=[]))
                page.route(root + 'collaborations', lambda route: route.fulfill(json=[]))
                page.goto(f'{base_url.rstrip("/")}/workspaces/{workspace_id}/team', wait_until='networkidle')
                roster = page.locator('.ux-team-explorer-list')
                roster.wait_for()
                assert roster.locator('li').count() == 12
                page.get_by_role('button', name='Next profiles', exact=True).click()
                assert roster.get_by_text('Fixture Agent 012', exact=True).count() == 1
                page.get_by_label('Find an Agent', exact=True).fill('Agent 499')
                assert roster.locator('li').count() == 1
                page.get_by_label('Profile status', exact=True).select_option('enabled')
                assert roster.locator('li').count() == 0
                page.get_by_role('button', name='Clear filters', exact=True).click()
                assert roster.locator('li').count() == 12
                roster.get_by_role('button').first.click()
                if width == 390:
                    page.get_by_role('dialog', name='Selected profile', exact=True).wait_for()
                    page.keyboard.press('Escape')
                    page.get_by_role('dialog', name='Selected profile', exact=True).wait_for(state='hidden')
                else:
                    page.get_by_role('complementary', name='Selected profile', exact=True).wait_for()
                    page.get_by_role('button', name='Close details', exact=True).click()
                    assert page.get_by_role('complementary', name='Selected profile', exact=True).count() == 0
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
                assert not writes and not errors, (writes, errors)
                results.append({'width': width, 'fixture_profiles': 500, 'rendered_roster': 12,
                                'search_filter_paging': 'pass', 'inspector_dismiss': 'pass', 'writes': 0, 'pageerrors': 0})
                page.close()
            print(json.dumps(results))
        finally:
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5175')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
