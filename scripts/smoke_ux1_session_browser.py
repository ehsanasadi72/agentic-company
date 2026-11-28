"""Read-only expired-session recovery keeps a draft and refuses another identity."""

import argparse
import json

from playwright.sync_api import sync_playwright


def run(base_url, workspace_id, chrome):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={'width': 390, 'height': 844})
            errors, writes = [], []
            expired, other_account = [False], [False]
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('request', lambda request: writes.append(request.url)
                    if request.method not in ('GET', 'HEAD', 'OPTIONS') else None)

            def session(route):
                route.fulfill(json={'mode': 'local', 'authenticated': True, 'platform_admin': True,
                                    'identity_id': 'fixture-human-b' if other_account[0] else 'fixture-human-a',
                                    'display_name': 'Synthetic operator'})

            def access(route):
                route.fulfill(status=401 if expired[0] else 200, content_type='application/json', body=json.dumps(
                    {'detail': 'Session expired'} if expired[0] else {
                        'mode': 'local', 'role': 'operator', 'edit': True, 'review': True, 'manage': True, 'operations': []}))

            page.route('**/api/auth/session', session)
            page.route(f'**/api/workspaces/{workspace_id}/capabilities', access)
            page.goto(f'{base_url.rstrip("/")}/workspaces/{workspace_id}/tasks/new', wait_until='networkidle')
            draft = page.get_by_role('textbox', name='Task title', exact=True)
            draft.fill('پیش‌نویس خصوصی SKU-123')
            page.get_by_text('Local operator access', exact=True).click()
            expired[0] = True
            page.get_by_role('button', name='Refresh access', exact=True).click()
            modal = page.get_by_role('dialog', name='Sign in again to continue')
            modal.wait_for()
            page.keyboard.press('Escape')
            assert modal.is_visible()
            last = modal.get_by_role('button', name='Reload and discard unsaved forms')
            last.focus()
            page.keyboard.press('Tab')
            assert modal.get_by_role('link').evaluate('(node) => node === document.activeElement')
            other_account[0] = True
            modal.get_by_role('button', name='I signed in — check session').click()
            modal.get_by_text('The signed-in account changed.', exact=False).wait_for()
            assert modal.is_visible()
            other_account[0], expired[0] = False, False
            modal.get_by_role('button', name='I signed in — check session').click()
            modal.wait_for(state='hidden')
            assert draft.input_value() == 'پیش‌نویس خصوصی SKU-123'
            page.wait_for_function('document.activeElement.tagName === "H1"')
            assert not writes and not errors, (writes, errors)
            print(json.dumps({'expired_session': 'pass', 'different_identity_refused': True,
                              'draft_retained': True, 'keyboard_focus': 'pass', 'writes': 0, 'pageerrors': 0}))
        finally:
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5175')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
