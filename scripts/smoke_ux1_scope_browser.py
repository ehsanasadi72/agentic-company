"""Synthetic delayed Workspace reads, account replacement and private thread ACL.

All API requests are intercepted, including logout. No real account is signed out.
"""

import argparse
from copy import deepcopy
import json
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from ux1_responsive_fixtures import AGENT, THREAD, MESSAGE, STAMP, records_for


A = '00000000-0000-4000-8000-000000008101'
B = '00000000-0000-4000-8000-000000008102'
B_THREAD = '00000000-0000-4000-8000-000000008103'


def run(args):
    if urlparse(args.base_url).hostname not in ('localhost', '127.0.0.1', '::1'):
        raise ValueError('Scope fixtures must use a Local Web URL.')
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=args.chrome)
        try:
            page = browser.new_page(viewport={'width': 1440, 'height': 900})
            principal, delay = ['alpha'], [True]
            held, reads, mutations, errors, unexpected = [], [], [], [], []
            page.on('pageerror', lambda error: errors.append(str(error)))
            records = {wid: records_for(wid) for wid in (A, B)}
            for wid, prefix in ((A, 'ALPHA'), (B, 'BETA')):
                data = records[wid]
                data['capabilities'].update(mode='oidc', role='editor')
                data['organization/agents'][0]['name'] = prefix + '_AGENT'
                data['missions'][0]['objective'] = prefix + '_MISSION'
                data['work-inbox']['items'][0]['title'] = prefix + '_TASK'
                data['conversations']['items'][0]['title'] = 'ALPHA_PRIVATE_THREAD'
                data[f'conversations/{THREAD}/messages']['items'][0]['content'] = 'ALPHA_SECRET_NEVER_B'

            def respond(route):
                path, method = urlparse(route.request.url).path, route.request.method
                if method != 'GET':
                    mutations.append((method, path))
                    if method == 'POST' and path == '/api/auth/logout':
                        principal[0] = 'beta'
                        route.fulfill(status=204)
                    else:
                        unexpected.append((method, path))
                        route.fulfill(status=405, json={'detail': 'Unexpected fixture mutation'})
                    return
                reads.append(path)
                if path == '/api/auth/session':
                    route.fulfill(json={'mode': 'oidc', 'authenticated': True, 'platform_admin': False,
                        'identity_id': 'synthetic-' + principal[0], 'display_name': 'Synthetic ' + principal[0]})
                    return
                if path == '/api/workspaces':
                    route.fulfill(json=[{'id': wid, 'name': name, 'description': 'Synthetic scope fixture',
                        'blueprint_id': 'fixture-company', 'created_at': STAMP}
                        for wid, name in ((A, 'Synthetic Alpha workspace'), (B, 'Synthetic Beta workspace'))])
                    return
                if path == '/api/blueprints':
                    route.fulfill(json=[{'id': 'fixture-company', 'name': 'Synthetic company',
                        'operating_model': 'company', 'description': 'Synthetic', 'starter_roles': []}])
                    return
                for wid in (A, B):
                    prefix = f'/api/workspaces/{wid}/'
                    if not path.startswith(prefix):
                        continue
                    key = path[len(prefix):]
                    if wid == A and key == 'organization/agents' and delay[0]:
                        held.append((route,deepcopy(records[wid]['organization/agents'])))
                        return
                    data = records[wid]
                    if principal[0] == 'beta' and key.startswith('conversations'):
                        thread = {'id': B_THREAD, 'workspace_id': wid, 'title': 'BETA_PRIVATE_THREAD',
                            'agent_id': AGENT, 'visibility': 'private', 'response_available': False, 'created_at': STAMP}
                        private = {'conversations': {'items': [thread], 'next_cursor': None},
                                   f'conversations/{B_THREAD}': thread,
                                   f'conversations/{B_THREAD}/messages': {'items': [{'id': MESSAGE,
                                       'conversation_id': B_THREAD, 'sequence': 1, 'role': 'user',
                                       'content': 'BETA_OWN_MESSAGE', 'created_at': STAMP}], 'next_cursor': None},
                                   f'conversations/{B_THREAD}/turns': {'items': [], 'next_cursor': None}}
                        if key not in private:
                            route.fulfill(status=404, json={'detail': 'Not found'})
                        else:
                            route.fulfill(json=private[key])
                    elif key in data:
                        route.fulfill(content_type='application/json', body=json.dumps(data[key]))
                    else:
                        unexpected.append(('GET', path))
                        route.fulfill(status=503, json={'detail': 'Unconfigured fixture read'})
                    return
                unexpected.append(('GET', path))
                route.fulfill(status=404, json={'detail': 'Outside fixture scope'})

            page.route('**/api/**', respond)
            page.goto(f'{args.base_url.rstrip("/")}/workspaces/{A}/overview', wait_until='domcontentloaded')
            page.get_by_role('heading', name='Synthetic Alpha workspace', exact=True).wait_for()
            page.locator('.workspace-switcher-button').click()
            modal = page.get_by_role('dialog', name='Switch workspace')
            modal.get_by_role('link', name='Synthetic Beta workspace', exact=True).last.click()
            page.wait_for_url(f'**/workspaces/{B}/overview')
            page.get_by_text('BETA_TASK', exact=True).wait_for()
            delay[0] = False
            assert held, 'The delayed A read was not exercised.'
            body = page.locator('.content').inner_text()
            assert not any(value in body for value in ('ALPHA_TASK', 'ALPHA_AGENT', 'ALPHA_SECRET_NEVER_B'))
            assert not any('/conversations' in path for path in reads), 'Overview enumerated private conversations'
            records[A]['organization/agents'][0]['name']='ALPHA_FRESH_AGENT'
            page.locator('.workspace-switcher-button').click()
            page.get_by_role('dialog',name='Switch workspace').get_by_role('link',name='Synthetic Alpha workspace',exact=True).last.click()
            page.wait_for_url(f'**/workspaces/{A}/overview')
            page.get_by_role('button',name='Structure',exact=True).click()
            page.get_by_role('button',name='List',exact=True).click()
            page.get_by_text('ALPHA_FRESH_AGENT',exact=True).first.wait_for()
            for route,payload in held:
                route.fulfill(json=payload)
            page.wait_for_load_state('networkidle')
            assert 'ALPHA_AGENT' not in page.locator('.content').inner_text()
            assert page.get_by_text('ALPHA_FRESH_AGENT',exact=True).first.is_visible()

            page.goto(f'{args.base_url.rstrip("/")}/workspaces/{A}/conversations/{THREAD}', wait_until='networkidle')
            page.get_by_text('ALPHA_SECRET_NEVER_B', exact=True).wait_for()
            page.locator('.account-menu summary').click()
            page.get_by_role('button', name='Sign out · Synthetic alpha', exact=True).click()
            page.wait_for_url(args.base_url.rstrip('/') + '/')
            page.get_by_text('Your workspaces', exact=True).wait_for()
            page.goto(f'{args.base_url.rstrip("/")}/workspaces/{A}/conversations/{THREAD}', wait_until='networkidle')
            page.get_by_role('heading', name='Conversation unavailable', exact=True).wait_for()
            assert 'ALPHA_SECRET_NEVER_B' not in page.locator('body').inner_text()
            page.goto(f'{args.base_url.rstrip("/")}/workspaces/{A}/conversations/{B_THREAD}', wait_until='networkidle')
            page.get_by_text('BETA_OWN_MESSAGE', exact=True).wait_for()
            assert 'ALPHA_SECRET_NEVER_B' not in page.locator('body').inner_text()
            assert mutations == [('POST', '/api/auth/logout')] and not errors and not unexpected, (mutations, errors, unexpected)
            report = {'delayed_workspace_read_discarded': True, 'private_thread_acl': 'PASS',
                      'account_replaced': True, 'workspace_return_requires_fresh_read': True, 'logout_posts': 1, 'real_mutations': 0, 'pageerrors': 0}
            output = Path(args.report)
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(json.dumps(report, indent=2))
            print(json.dumps(report))
        finally:
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5173')
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    parser.add_argument('--report', default='.local/ux-audit/ux1-33/scope.json')
    run(parser.parse_args())
