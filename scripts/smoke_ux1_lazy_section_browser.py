"""A missing route chunk leaves navigation available and does not start work."""

import argparse
import json

from playwright.sync_api import sync_playwright


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            writes = []
            page.on('request', lambda request: writes.append(request.url)
                    if request.method not in ('GET', 'HEAD', 'OPTIONS') else None)
            # Vite development module and production lazy chunk paths.
            page.route('**/src/ProjectsPanel.tsx*', lambda route: route.abort())
            page.route('**/assets/ProjectsPanel-*.js', lambda route: route.abort())
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/projects", wait_until='networkidle')
            page.get_by_role('alert').filter(has_text='This workspace section could not load').wait_for()
            assert page.get_by_role('button', name='Reload this page').is_visible()
            page.get_by_role('navigation', name='Workspace areas').get_by_role('link', name='Work', exact=True).click()
            page.get_by_role('heading', name='Tasks', exact=True).wait_for()
            page.locator('.work-inbox').wait_for()
            assert page.get_by_text('This workspace section could not load', exact=False).count() == 0
            assert not writes, writes
            print(json.dumps({'lazy_section_failure': 'contained', 'navigation_recovery': 'pass', 'writes': 0}))
        finally:
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5175')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
