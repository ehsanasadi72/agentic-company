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
            if width == 390:
                navigation = page.get_by_role('navigation', name='Workspace navigation')
                assert navigation.evaluate('(node) => node.scrollWidth <= node.clientWidth'), 'Mobile tabs require horizontal scrolling'
                more = navigation.get_by_role('button', name='More workspace sections')
                more.click()
                sections = page.get_by_role('dialog', name='More workspace sections')
                for section in ('Agent Chat', 'Knowledge', 'Projects', 'Missions', 'Goals', 'Team', 'Settings'):
                    expect(sections.get_by_role('link', name=section, exact=True)).to_be_visible()
                page.keyboard.press('Escape')
                expect(sections).to_be_hidden()
                expect(more).to_be_focused()
                more.click()
                sections.get_by_role('link', name='Team', exact=True).click()
                page.wait_for_url('**/team')
                expect(more).to_have_attribute('aria-current', 'true')
            else:
                navigation = page.get_by_role('navigation', name='Workspace areas')
                for area in ('Home', 'Assistant', 'Work', 'Inbox', 'Team', 'Knowledge', 'Settings'):
                    expect(navigation.get_by_role('link', name=area, exact=True)).to_be_visible()
                expect(navigation.get_by_role('link', name='Home', exact=True)).to_have_attribute('aria-current', 'page')
                compact_width = navigation.bounding_box()['width']
                page.get_by_role('button', name='Expand workspace navigation').click()
                expect(page.get_by_role('button', name='Compact workspace navigation')).to_have_attribute('aria-expanded', 'true')
                assert navigation.bounding_box()['width'] > compact_width
                page.get_by_role('button', name='Compact workspace navigation').click()
                assert navigation.bounding_box()['width'] == compact_width
                overview_sections = page.get_by_role('navigation', name='Overview sections')
                activity = page.locator('.overview-activity')
                assert not activity.evaluate('(element) => element.open')
                for link, anchor in (('Architecture', '#workspace-architecture'), ('Recent work', '#workspace-activity')):
                    overview_sections.get_by_role('link', name=link).click()
                    assert urlparse(page.url).fragment == anchor[1:]
                    expect(page.locator(anchor)).to_be_focused()
                assert not activity.evaluate('(element) => element.open')
                expect(page.get_by_role('region', name='Current work')).to_be_visible()
                navigation.get_by_role('link', name='Team', exact=True).click()
                page.wait_for_url('**/team')

            for tab, landing, section, related, destination in (
                    ('Work', 'tasks', 'Work sections', 'Projects', 'projects'),
                    ('Work', 'tasks', 'Work sections', 'Missions', 'missions'),
                    ('Work', 'tasks', 'Work sections', 'Goals', 'goals'),
                    ('Assistant', 'assistant', 'Assistant sections', 'Agent Chat', 'conversations')):
                primary = navigation.get_by_role('link', name=tab, exact=True)
                primary.click()
                page.wait_for_url(f'**/{landing}')
                secondary = page.get_by_role('navigation', name=section).get_by_role('link', name=related, exact=True)
                secondary.click()
                page.wait_for_url(f'**/{destination}')
                expect(primary).to_have_attribute('aria-current', 'true')
                expect(secondary).to_have_attribute('aria-current', 'page')

            inbox = navigation.get_by_role('link', name='Inbox', exact=True)
            inbox.click()
            page.wait_for_url('**/reviews')
            expect(inbox).to_have_attribute('aria-current', 'page')
            expect(page.get_by_role('heading', name='Decisions', exact=True)).to_be_visible()
            navigation.get_by_role('link', name='Home', exact=True).click()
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
