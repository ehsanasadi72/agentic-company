"""Private, pinned response references; all records and verification are intercepted fixtures."""

import argparse
import hashlib
import json

from playwright.sync_api import sync_playwright


A, B, MESSAGE, TURN, SOURCE, MEMORY = [f'00000000-0000-4000-8000-{number:012d}' for number in range(4101, 4107)]
CONTENT = '🧵 The price of SKU-42 is 123.'
DIGEST = hashlib.sha256(CONTENT.encode()).hexdigest()


def run(base_url, workspace_id, chrome, keyboard=False):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=chrome)
        results = []
        try:
            for scenario, width in [('current', 390), ('current', 1440), ('revoked', 390), ('outdated', 390),
                                    ('bad-hash', 390), ('legacy', 390), ('memory', 390), ('memory-expired', 390),
                                    ('memory-revised', 390), ('foreign-payload', 390), ('delayed', 390)]:
                page = browser.new_page(viewport={'width': width, 'height': 900})
                errors, writes, reads = [], [], []
                def interact(target):
                    if keyboard:
                        from smoke_ux1_accessibility_browser import activate
                        activate(page, target)
                    else:
                        target.click()
                unavailable = [False]
                delayed, held = [scenario == 'delayed'], []
                page.on('pageerror', lambda error: errors.append(str(error)))
                page.on('request', lambda request: writes.append((request.url, request.post_data_json))
                        if request.method not in ('GET', 'HEAD', 'OPTIONS') else None)
                root = f'**/api/workspaces/{workspace_id}'
                def reply(route, data, status=200):
                    route.fulfill(status=status, content_type='application/json', body=json.dumps(data))

                threads = [{'id': id_, 'workspace_id': workspace_id, 'title': title, 'agent_id': None,
                            'visibility': 'private', 'response_available': id_ == A, 'created_at': '2026-01-01T00:00:00Z'}
                           for id_, title in [(A, 'Cited private thread'), (B, 'Another private thread')]]
                reference = {'kind': 'memory_note', 'record_id': MEMORY, 'revision': 1, 'confidence_basis': 'self_reported', 'content_sha256': DIGEST} if scenario.startswith('memory') else {
                    'kind': 'knowledge_quote', 'source_id': SOURCE, 'revision': 1, 'start': 2, 'end': 12,
                    **({} if scenario == 'legacy' else {'content_sha256': DIGEST})}
                page.route(root + '/capabilities', lambda route: reply(route, {
                    'mode': 'local', 'role': 'operator', 'edit': True, 'review': True, 'manage': True,
                    'operations': [{'method': 'POST', 'route': '/api/workspaces/{workspace_id}/knowledge/citations/verify'}]}))
                page.route(root + '/conversations', lambda route: reply(route, {'items': threads, 'next_cursor': None}))
                page.route(root + f'/conversations/{A}', lambda route: reply(route, threads[0]))
                page.route(root + f'/conversations/{B}', lambda route: reply(route, threads[1]))
                page.route(root + '/organization/agents', lambda route: reply(route, []))
                page.route(root + f'/conversations/{A}/messages*', lambda route: reply(route, {'items': [{
                    'id': MESSAGE, 'conversation_id': A, 'sequence': 1, 'role': 'user', 'content': 'Inspect the cited evidence', 'created_at': '2026-01-01T00:00:00Z'}], 'next_cursor': None}))
                page.route(root + f'/conversations/{A}/turns*', lambda route: reply(route, {'items': [{
                    'id': TURN, 'conversation_id': A, 'message_id': MESSAGE, 'state': 'completed', 'blocked_reason': '',
                    'run_id': None, 'response_available': True, 'response_text': 'Synthetic cited answer',
                    'grounding_state': 'cited', 'response_evidence': [reference], 'created_at': '2026-01-01T00:00:00Z'}], 'next_cursor': None}))
                for suffix in ('messages', 'turns'):
                    page.route(root + f'/conversations/{B}/{suffix}*', lambda route: reply(route, {'items': [], 'next_cursor': None}))

                def source(route):
                    reads.append(route.request.url)
                    if delayed[0]:
                        held.append(route)
                        return
                    if unavailable[0] or scenario == 'revoked':
                        reply(route, {'detail': 'Not found'}, 404)
                    else:
                        reply(route, {'id': SOURCE, 'workspace_id': 'foreign' if scenario == 'foreign-payload' else workspace_id,
                            'title': 'Pinned fixture source', 'format': 'text', 'visibility': 'private', 'status': 'active',
                            'version': 2 if scenario == 'outdated' else 1, 'current_revision': 2 if scenario == 'outdated' else 1,
                            'content_revision': 1, 'content': CONTENT, 'content_sha256': 'c' * 64 if scenario == 'bad-hash' else DIGEST,
                            'owner_is_current_user': True, 'created_at': '2026-01-01T00:00:00Z'})

                page.route(root + f'/knowledge/sources/{SOURCE}/revisions/1', source)
                page.route(root + '/knowledge/citations/verify', lambda route: reply(route, {
                    'verified': True, 'source_id': SOURCE, 'revision': 1, 'quote': CONTENT[2:12]}))
                page.route(root + f'/memory/{MEMORY}/revisions/1', lambda route: (reads.append(route.request.url), reply(route, {
                    'id': MEMORY, 'workspace_id': workspace_id, 'kind': 'fact', 'visibility': 'private', 'status': 'active',
                    'version': 1, 'current_revision': 2 if scenario == 'memory-revised' else 1, 'revision': 1, 'supersedes_revision': None,
                    'content': CONTENT, 'content_sha256': DIGEST, 'confidence_basis': 'self_reported', 'source_kind': 'user_note',
                    'expires_at': '2026-01-01T00:00:00Z' if scenario == 'memory-expired' else None, 'expired': scenario == 'memory-expired', 'owner_is_current_user': True, 'created_at': '2026-01-01T00:00:00Z'})))
                page.goto(f'{base_url.rstrip("/")}/workspaces/{workspace_id}/conversations/{A}', wait_until='networkidle')
                interact(page.get_by_text('Sources for this response (1)', exact=True))
                assert not reads and not writes, 'Opening the response must not fetch private sources automatically'
                interact(page.get_by_role('button', name='Check cited revision', exact=True))
                if scenario == 'delayed':
                    page.get_by_role('button', name='Checking reference…', exact=True).wait_for()
                    interact(page.get_by_role('button', name='Another private thread', exact=False))
                    assert held and page.locator('.response-evidence').count() == 0
                    delayed[0] = False
                    source(held.pop())
                    page.wait_for_load_state('networkidle')
                    assert page.locator('.response-reference blockquote').count() == 0 and not writes
                elif scenario == 'current':
                    page.get_by_text('Quote matches the currently accessible pinned source revision.', exact=False).wait_for()
                    assert page.locator('.response-reference blockquote').inner_text() == CONTENT[2:12]
                    assert writes[0][1]['quote'] == CONTENT[2:12] and writes[0][1]['content_sha256'] == DIGEST
                    unavailable[0] = True
                    interact(page.get_by_role('button', name='Recheck reference', exact=True))
                    page.get_by_text('This reference is unavailable.', exact=False).wait_for()
                    assert page.locator('.response-reference blockquote').count() == 0
                elif scenario == 'revoked':
                    page.get_by_text('It may have been revoked, deleted, or removed from your access.', exact=False).wait_for()
                elif scenario == 'outdated':
                    page.get_by_text('A newer source revision exists.', exact=False).wait_for()
                    assert reads and all(url.endswith('/revisions/1') for url in reads)
                elif scenario == 'legacy':
                    page.get_by_text('This older response has no pinned content hash.', exact=False).wait_for()
                    assert not reads
                elif scenario == 'memory':
                    page.get_by_text('self reported memory · readable revision, not independently verified.', exact=False).wait_for()
                    assert page.locator('.response-reference blockquote').inner_text() == CONTENT
                elif scenario == 'memory-expired':
                    page.get_by_text('This memory has expired.', exact=False).wait_for()
                elif scenario == 'memory-revised':
                    page.get_by_text('This memory has been revised.', exact=False).wait_for()
                else:
                    page.get_by_text('Could not check this reference.', exact=False).wait_for()
                if scenario not in ('current', 'memory'):
                    assert page.locator('.response-reference blockquote').count() == 0
                assert len(writes) == (1 if scenario == 'current' else 0), writes
                assert all(url.endswith('/knowledge/citations/verify') for url, _ in writes)
                interact(page.get_by_role('button', name='Another private thread', exact=False))
                assert page.locator('.response-evidence').count() == 0
                before_overview = len(reads)
                page.goto(f'{base_url.rstrip("/")}/workspaces/{workspace_id}/overview', wait_until='networkidle')
                assert len(reads) == before_overview, 'Shared Overview fetched a private reference'
                assert CONTENT not in page.locator('body').inner_text() and page.locator('.response-evidence').count() == 0
                assert not errors and not page.evaluate('document.documentElement.scrollWidth > innerWidth'), errors
                results.append({'scenario': scenario, 'width': width, 'pass': True, 'keyboard': keyboard, 'verification_posts': len(writes), 'model_requests': 0})
                page.close()
            print(json.dumps(results))
        finally:
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5175')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    parser.add_argument('--keyboard', action='store_true')
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome, args.keyboard)
