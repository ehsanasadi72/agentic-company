#!/usr/bin/env python3
"""Read-only browser smoke against an explicitly selected seeded workspace."""
import argparse
from urllib.parse import quote, urlsplit
from uuid import UUID

from playwright.sync_api import sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5173')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--browser', default='/usr/bin/google-chrome')
    args = parser.parse_args()
    url = urlsplit(args.base_url)
    if (url.scheme != 'http' or url.hostname not in {'127.0.0.1', 'localhost', '::1'}
            or url.username or url.password or url.path not in {'', '/'} or url.query or url.fragment):
        parser.error('Only a local HTTP origin is supported')
    workspace_id = str(UUID(args.workspace_id))
    target = args.base_url.rstrip('/') + '/workspaces/' + quote(workspace_id) + '/team'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser, headless=True, args=['--no-sandbox'])
        try:
            for width in (390, 1360):
                page = browser.new_page(viewport={'width': width, 'height': 844})
                writes = []
                page.on('request', lambda req: writes.append(req.method) if req.method not in ('GET', 'HEAD', 'OPTIONS') else None)
                try:
                    page.goto(target, wait_until='networkidle')
                    directory = page.locator('section[aria-labelledby="agent-directory-heading"]')
                    directory.get_by_text('11 profiles', exact=True).wait_for()
                    assert directory.locator('details.organization-agent-card').count() == 11
                    card = directory.locator('details').filter(has_text='wordpress_developer')
                    assert card.get_by_text('Disabled', exact=True).count() == 1
                    card.locator('summary').click()
                    assert card.get_by_text('Not assigned to a team', exact=True).is_visible()
                    assert card.get_by_text('wordpress-change-review — inactive', exact=True).is_visible()
                    assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
                    assert not writes
                    print(f'{width}px: profile directory PASS; no writes or horizontal overflow')
                finally:
                    page.close()
        finally:
            browser.close()


if __name__ == '__main__':
    main()
