#!/usr/bin/env python3
"""Read-only browser smoke for the seeded company overview."""
import argparse
from uuid import UUID
from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace-id', required=True)
    args = parser.parse_args()
    wid = str(UUID(args.workspace_id))
    target = f'http://127.0.0.1:5173/workspaces/{wid}/overview'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True, args=['--no-sandbox'])
        try:
            for width in (390, 1360):
                page = browser.new_page(viewport={'width': width, 'height': 844})
                writes = []
                page.on('request', lambda req: writes.append(req.method) if req.method not in ('GET', 'HEAD', 'OPTIONS') else None)
                page.goto(target, wait_until='networkidle')
                panel = page.locator('section[aria-labelledby="company-structure-heading"]')
                panel.get_by_text('1 teams · 11 profiles', exact=True).wait_for()
                assert panel.get_by_text('Store Operations', exact=True).is_visible()
                assert panel.get_by_text('Unassigned profiles', exact=True).is_visible()
                assert panel.get_by_text('wordpress_developer', exact=True).is_visible()
                assert panel.get_by_text('Recorded relationships · 16', exact=True).is_visible()
                panel.locator('summary').click()
                assert panel.get_by_text('reports to', exact=True).count() == 10
                assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                assert not writes
                page.close()
                print(f'{width}px: real organization structure PASS; no writes or horizontal overflow')
            page = browser.new_page()
            page.route('**/organization/agents', lambda route: route.fulfill(status=503, body='{}', content_type='application/json'))
            page.goto(target, wait_until='networkidle')
            panel = page.locator('section[aria-labelledby="company-structure-heading"]')
            assert panel.get_by_role('alert').is_visible()
            assert panel.get_by_text('No teams or profiles have been recorded yet.').count() == 0
            page.close()
            print('synthetic API failure: explicit error without empty-state claim PASS')
        finally:
            browser.close()


if __name__ == '__main__':
    main()
