"""Read-only browser acceptance for the Workspace overview's primary paths.

Requires a running source Web UI and one accessible Workspace. Does not submit forms.
"""

import argparse
from urllib.parse import urlparse

from playwright.sync_api import expect, sync_playwright


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--web-url', default='http://127.0.0.1:5173')
    parser.add_argument('--browser', default='/snap/bin/chromium')
    args = parser.parse_args()
    web = args.web_url.rstrip('/')
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.browser, headless=True, args=['--no-sandbox'])
        for width in (1440, 960, 390):
            page = browser.new_page(viewport={'width': width, 'height': 900})
            errors: list[str] = []
            mutations: list[str] = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.on('request', lambda request: mutations.append(request.url)
                    if '/api/' in request.url and request.method not in ('GET', 'HEAD', 'OPTIONS') else None)
            page.goto(web, wait_until='networkidle')
            workspaces = page.locator('.workspace-directory-card')
            assert workspaces.count(), 'An accessible Workspace is required'
            if width == 390:
                page.goto(web + '/workspaces/new', wait_until='networkidle')
                expect(page.get_by_role('heading', name='New workspace')).to_be_in_viewport()
                assert page.evaluate('document.activeElement.id') != 'workspace-name'
                page.goto(web, wait_until='networkidle')
            workspaces.first.click()
            mobile = width == 390
            trigger = page.get_by_role('button', name='Open workspace navigation')
            sections = page.get_by_role('dialog', name='Workspace sections')
            navigation = sections if mobile else page.get_by_role('navigation', name='Workspace areas')

            def open_area(label):
                if mobile:
                    trigger.click()
                navigation.get_by_role('link', name=label, exact=True).click()

            if mobile:
                trigger.click()
                for section in ('Home', 'Assistant', 'Work', 'Inbox', 'Agent Chat', 'Knowledge',
                                'Projects', 'Missions', 'Goals', 'Team', 'Settings'):
                    expect(sections.get_by_role('link', name=section, exact=True)).to_be_visible()
                page.keyboard.press('Escape')
                expect(sections).to_be_hidden()
                expect(trigger).to_be_focused()
            else:
                for area in ('Home', 'Assistant', 'Work', 'Inbox', 'Team', 'Knowledge', 'Settings'):
                    expect(navigation.get_by_role('link', name=area, exact=True)).to_be_visible()
                expect(navigation.get_by_role('link', name='Home', exact=True)).to_have_attribute('aria-current', 'page')
                expanded_width = page.locator('.workspace-sidebar').bounding_box()['width']
                assert expanded_width == 218
                page.get_by_role('button', name='Compact workspace navigation').click()
                compact_width = page.locator('.workspace-sidebar').bounding_box()['width']
                assert compact_width < expanded_width
                page.reload(wait_until='networkidle')
                assert page.locator('.workspace-sidebar').bounding_box()['width'] == compact_width
                page.get_by_role('button', name='Expand workspace navigation').click()
                assert page.locator('.workspace-sidebar').bounding_box()['width'] == expanded_width

            page.get_by_role('link', name='Architecture', exact=True).click()
            assert urlparse(page.url).fragment == 'workspace-architecture'
            expect(page.locator('#workspace-architecture')).to_be_focused()
            expect(page.get_by_role('region', name='Current work')).to_be_visible()
            open_area('Team')
            page.wait_for_url('**/team')

            for tab, landing, section, related, destination in (
                    ('Work', 'tasks', 'Work sections', 'Projects', 'projects'),
                    ('Work', 'tasks', 'Work sections', 'Missions', 'missions'),
                    ('Work', 'tasks', 'Work sections', 'Goals', 'goals'),
                    ('Assistant', 'assistant', 'Assistant sections', 'Agent Chat', 'conversations')):
                open_area(tab)
                page.wait_for_url(f'**/{landing}')
                secondary = page.get_by_role('navigation', name=section).get_by_role('link', name=related, exact=True)
                secondary.click()
                page.wait_for_url(f'**/{destination}')
                if mobile:
                    trigger.click()
                expect(navigation.get_by_role('link', name=tab, exact=True)).to_have_attribute('aria-current', 'true')
                if mobile:
                    page.keyboard.press('Escape')
                expect(secondary).to_have_attribute('aria-current', 'page')

            open_area('Inbox')
            page.wait_for_url('**/reviews')
            if mobile:
                trigger.click()
            expect(navigation.get_by_role('link', name='Inbox', exact=True)).to_have_attribute('aria-current', 'page')
            if mobile:
                page.keyboard.press('Escape')
            expect(page.get_by_role('heading', name='Decisions', exact=True)).to_be_visible()
            open_area('Home')
            page.locator('.overview-other-starts > summary').click()
            shortcuts = page.get_by_role('navigation', name='Other ways to start')
            expect(page.get_by_role('region', name='Start work').get_by_role('button', name='Open Assistant')).to_be_visible()
            expect(shortcuts.get_by_role('link', name='Chat with an agent')).to_be_visible()
            create_task = page.get_by_role('link', name='Create a task manually')
            expect(create_task).to_be_visible()
            expect(shortcuts.get_by_role('link', name='Plan a mission')).to_be_visible()
            assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
            overview = page.url
            create_task.click()
            assert urlparse(page.url).path.endswith('/tasks/new')
            expect(page.get_by_label('Task title')).to_be_visible()
            expect(page.get_by_text('Priority and due date', exact=True)).to_be_visible()
            expect(page.get_by_label('Due date (optional)')).to_be_hidden()
            page.get_by_text('Priority and due date', exact=True).click()
            expect(page.get_by_label('Due date (optional)')).to_be_visible()
            page.reload(wait_until='networkidle')
            expect(page.get_by_label('Task title')).to_be_visible()
            page.get_by_role('link', name='All tasks').click()
            expect(page.get_by_role('heading', name='Tasks', exact=True)).to_be_visible()
            expect(page.get_by_role('button', name='New task')).to_be_visible()
            expect(page.get_by_label('Task title')).to_have_count(0)
            page.get_by_role('button', name='New task').click()
            expect(page.get_by_label('Task title')).to_be_visible()
            page.go_back(wait_until='networkidle')
            expect(page.get_by_role('button', name='New task')).to_be_visible()
            page.goto(overview, wait_until='networkidle')
            page.locator('.overview-other-starts > summary').click()
            page.get_by_role('navigation', name='Other ways to start').get_by_role('link', name='Chat with an agent').click()
            expect(page).to_have_url(overview.replace('/overview', '/conversations/new'))
            expect(page.get_by_label('Conversation title')).to_be_visible()
            expect(page.get_by_label('Agent (optional)')).to_be_visible()
            expect(page.get_by_role('textbox', name='Your message')).to_have_count(0)
            assert not errors, errors
            assert not mutations, mutations
            print(f'{width}px: primary and related tabs, overview actions, task URL/reload/history, conversation form, no mutation/error/overflow PASS')
            page.close()
        browser.close()


if __name__ == '__main__':
    main()
