"""Check clipboard attachments and the Home handoff without submitting a message."""

import argparse

from playwright.sync_api import expect, sync_playwright


def check(base: str, workspace_id: str, chrome: str):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chrome, headless=True)
        for width in (1440, 390):
            context = browser.new_context(viewport={"width": width, "height": 900},
                                          permissions=["clipboard-read", "clipboard-write"])
            page = context.new_page()
            writes = []
            page.route('**/api/**', lambda route: route.continue_() if route.request.method in {"GET", "HEAD", "OPTIONS"}
                       else (writes.append(route.request.method), route.abort()))
            home = f"{base.rstrip('/')}/workspaces/{workspace_id}/overview"
            page.goto(home, wait_until="networkidle")
            composer = page.get_by_role("textbox", name="Ask the Assistant")
            project = page.get_by_role("combobox", name="Project context", exact=True)
            expect(project).to_have_value("")
            option = project.locator('option[value]:not([value=""])').first
            if option.count():
                project_id = option.get_attribute('value')
                project.select_option(value=project_id)
            else:
                project_id = ""
            expect(composer).to_be_enabled()
            composer.focus()
            page.evaluate("navigator.clipboard.writeText('Check the pasted storefront screenshot.')")
            page.keyboard.press('Control+v')
            expect(composer).to_have_value('Check the pasted storefront screenshot.')

            page.evaluate("""async () => {
              const canvas = document.createElement('canvas');
              canvas.width = canvas.height = 10;
              const drawing = canvas.getContext('2d');
              drawing.fillStyle = '#67e2e7';
              drawing.fillRect(0, 0, 10, 10);
              const png = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
              await navigator.clipboard.write([new ClipboardItem({'image/png': png})]);
            }""")
            page.keyboard.press('Control+v')
            drafts = page.get_by_role('list', name='Draft attachments')
            expect(drafts.locator('img')).to_be_visible()
            page.wait_for_function("document.querySelector('.conversation-attachment-preview')?.naturalWidth === 10")

            composer.evaluate("""element => {
              const clipboard = new DataTransfer();
              clipboard.items.add(new File(['sku,qty\\nDEMO-1,2'], 'sample.csv', {type: 'text/csv'}));
              element.dispatchEvent(new ClipboardEvent('paste', {bubbles: true, cancelable: true, clipboardData: clipboard}));
            }""")
            expect(drafts.get_by_text('sample.csv')).to_be_visible()
            expect(composer).to_have_value('Check the pasted storefront screenshot.')
            drafts.get_by_role('button', name='Remove sample.csv').click()
            expect(drafts.get_by_text('sample.csv')).to_have_count(0)
            page.get_by_role('button', name='Continue in Assistant').click()
            expect(page.get_by_role("textbox", name="Message the Assistant")).to_have_value(
                'Check the pasted storefront screenshot.')
            expect(project).to_have_value(project_id)
            expect(drafts.locator('img')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.go_back()
            expect(composer).to_have_value('Check the pasted storefront screenshot.')
            expect(project).to_have_value(project_id)
            expect(drafts.locator('img')).to_be_visible()
            assert not writes
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            print(f'{width}px: Ctrl+V, preview and removal, Home handoff and Back PASS; zero writes')
            context.close()
        browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5173')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    args = parser.parse_args()
    check(args.base_url, args.workspace_id, args.chrome)
