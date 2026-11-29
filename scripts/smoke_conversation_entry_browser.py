"""Read-only Local browser acceptance for reopening a saved conversation."""

import argparse

from playwright.sync_api import expect, sync_playwright


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--web-url', default='http://127.0.0.1:5173')
    parser.add_argument('--browser', default='/snap/bin/chromium')
    args = parser.parse_args()
    web = args.web_url.rstrip('/')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser, headless=True, args=['--no-sandbox'])
        context = browser.new_context()
        response = context.request.get(web + '/api/workspaces')
        assert response.ok, 'Workspace API unavailable'
        workspace_id = None
        for workspace in response.json():
            conversations = context.request.get(web + f'/api/workspaces/{workspace["id"]}/conversations')
            if conversations.ok and conversations.json()['items']:
                workspace_id = workspace['id']
                break
        assert workspace_id, 'A Workspace with a saved conversation is required'
        for width in (1440, 390):
            page = context.new_page()
            page.set_viewport_size({'width': width, 'height': 900})
            errors: list[str] = []
            mutations: list[str] = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('request', lambda request: mutations.append(request.url)
                    if '/api/' in request.url and request.method not in ('GET', 'HEAD', 'OPTIONS') else None)
            page.goto(web + f'/workspaces/{workspace_id}/conversations', wait_until='networkidle')
            selected = page.locator('.conversation-list button[aria-pressed="true"]')
            expect(page.locator('.conversation-thread-header h2')).to_have_text(selected.locator('strong').inner_text())
            expect(page.get_by_label('Conversation title')).to_have_count(0)
            if width == 390:
                expect(selected).to_be_hidden()
                page.get_by_role('button', name='New chat', exact=True).click()
            else:
                expect(selected).to_be_visible()
                page.get_by_role('button', name='New', exact=True).click()
            expect(page.get_by_label('Conversation title')).to_be_visible()
            expect(page.get_by_label('Conversation title')).to_be_focused()
            page.get_by_role('button', name='Cancel', exact=True).click()
            expect(page.get_by_label('Conversation title')).to_have_count(0)
            expect(selected).to_be_visible()
            if width == 390:
                toggle = page.get_by_role('button', name='Conversations', exact=True)
                expect(toggle).to_have_attribute('aria-expanded', 'true')
                selected.click()
                expect(selected).to_be_hidden()
                expect(toggle).to_have_attribute('aria-expanded', 'false')
                expect(page.locator('.conversation-thread-header h2')).to_be_focused()
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
            assert not errors, errors
            assert not mutations, mutations
            print(f'{width}px: saved conversation opens, new form toggles, no mutation/error/overflow PASS')
            page.close()
        browser.close()


if __name__ == '__main__':
    main()
