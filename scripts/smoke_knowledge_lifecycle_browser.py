"""Synthetic browser acceptance; every API read/write is intercepted, no model calls."""
import argparse
import hashlib
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from ux1_responsive_fixtures import SOURCE, install, records_for

WORKSPACE = '00000000-0000-4000-8000-000000009999'
OTHER = '00000000-0000-4000-8000-000000009998'


def run(web_url, chrome):
    results = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chrome, headless=True, args=['--no-sandbox'])
        try:
            for width in (390, 1440):
                for case in ('owner', 'viewer', 'late-export', 'cleared-export', 'late-citation'):
                    page = browser.new_page(viewport={'width': width, 'height': 900}, accept_downloads=True)
                    records = records_for(WORKSPACE)
                    key = f'knowledge/sources/{SOURCE}'
                    source = {**records[key], 'title': 'Inventory manual', 'version': 2, 'current_revision': 2,
                              'content_revision': 2, 'content': 'Current review 😀 SKU-88',
                              'owner_is_current_user': case != 'viewer'}
                    source['content_sha256'] = hashlib.sha256(source['content'].encode()).hexdigest()
                    other = {**source, 'id': OTHER, 'title': 'Other manual'}
                    records[key] = source
                    records[f'knowledge/sources/{OTHER}'] = other
                    records['knowledge/sources'] = {'items': [source, other], 'next_cursor': None}
                    records[key + '/revisions/2'] = source
                    records[key + '/revisions/1'] = {**source, 'content_revision': 1, 'content': 'Historical text'}
                    quote='SKU-88';start=source['content'].index(quote)
                    records['knowledge/search'] = {'items': [{'source_id': SOURCE, 'source_title': source['title'],
                        'revision': 2, 'content_sha256': source['content_sha256'], 'start': start,
                        'end': start+len(quote), 'quote': quote, 'snippet': source['content']}]}
                    records['capabilities']['edit'] = case != 'viewer'
                    records['capabilities']['operations'] = [] if case == 'viewer' else [{
                        'method': 'POST', 'route': '/api/workspaces/{workspace_id}/knowledge/sources/{source_id}/reindex'}]
                    records['capabilities']['operations'].append({'method': 'POST',
                        'route': '/api/workspaces/{workspace_id}/knowledge/citations/verify'})
                    unexpected = install(page, WORKSPACE, records=records,
                        http_errors={'knowledge/search': 503} if case=='cleared-export' else {})
                    errors, downloads, rebuilds, delayed = [], [], [], []
                    page.on('pageerror', lambda error: errors.append(str(error)))
                    page.on('download', lambda item: downloads.append(item))
                    exported = {'schema': 'agentic-company-knowledge-source-v1',
                                'source': {key: source[key] for key in ('id','workspace_id','title','format','visibility','version','current_revision')},
                                'revision': {'number': 2, 'content': source['content'],
                                             'content_sha256': source['content_sha256'], 'parser_version': None}}

                    def export(route):
                        assert route.request.method == 'GET'
                        assert 'expected_version=2&expected_revision=2' in route.request.url
                        if case in ('late-export','cleared-export'):
                            delayed.append(route)
                        elif rebuilds:
                            route.fulfill(status=409, json={'detail': 'Synthetic version drift'})
                        else:
                            route.fulfill(json=exported)

                    def rebuild(route):
                        assert route.request.method == 'POST'
                        assert route.request.post_data_json == {'expected_version': 2, 'expected_revision': 2}
                        rebuilds.append(1)
                        if len(rebuilds) > 1:
                            route.fulfill(status=409, json={'detail': 'Synthetic version drift'})
                        else:
                            route.fulfill(json={'source_id': SOURCE, 'source_version': 2, 'indexed_revision': 2,
                                                'content_sha256': source['content_sha256'], 'parser_version': 'plain-v1', 'chunk_count': 1})

                    root = f'**/api/workspaces/{WORKSPACE}/knowledge/sources/{SOURCE}'
                    page.route(root + '/export?*', export)
                    page.route(root + '/reindex', rebuild)
                    if case=='late-citation':
                        page.route(f'**/api/workspaces/{WORKSPACE}/knowledge/citations/verify', lambda route: delayed.append(route))
                    page.goto(f'{web_url}/workspaces/{WORKSPACE}/knowledge', wait_until='networkidle')
                    page.locator('.knowledge-layout aside button').first.click()
                    expect(page.get_by_role('heading', name='Inventory manual', exact=True)).to_be_visible()
                    if case=='late-citation':
                        page.locator('.knowledge-search input').fill('SKU-88')
                        page.locator('.knowledge-search button').click()
                        page.get_by_role('button', name='Inventory manual · revision 2', exact=True).click()
                        assert len(delayed)==1
                        page.locator('.knowledge-layout aside button').nth(1).click()
                        expect(page.get_by_role('heading', name='Other manual', exact=True)).to_be_visible()
                        delayed[0].fulfill(json={'verified': True})
                        page.wait_for_timeout(200)
                        expect(page.get_by_role('heading', name='Other manual', exact=True)).to_be_visible()
                        assert not downloads
                    elif case in ('late-export','cleared-export'):
                        page.get_by_role('button', name='Export JSON', exact=True).click()
                        page.wait_for_timeout(100)
                        assert len(delayed) == 1
                        if case=='late-export':
                            page.locator('.knowledge-layout aside button').nth(1).click()
                            expect(page.get_by_role('heading', name='Other manual', exact=True)).to_be_visible()
                        else:
                            page.locator('.knowledge-search input').fill('missing')
                            page.locator('.knowledge-search button').click()
                            expect(page.get_by_role('heading', name='Inventory manual', exact=True)).to_have_count(0)
                        delayed[0].fulfill(json=exported)
                        page.wait_for_timeout(200)
                        assert not downloads
                        assert 'Revision 2 exported' not in page.locator('.knowledge-panel').inner_text()
                    else:
                        with page.expect_download() as event:
                            page.get_by_role('button', name='Export JSON', exact=True).click()
                        item = event.value
                        assert item.suggested_filename == f'knowledge-{SOURCE}-r2.json'
                        assert json.loads(Path(item.path()).read_text()) == exported
                        if case == 'viewer':
                            expect(page.get_by_text('Source maintenance', exact=True)).to_have_count(0)
                        else:
                            draft = page.get_by_label('New revision')
                            draft.fill('Preserve the draft')
                            refresh = page.get_by_role('button', name='Refresh', exact=True)
                            with page.expect_response(lambda res: res.url.endswith('/revisions/2')):
                                refresh.click()
                            expect(draft).to_have_value('Preserve the draft')
                            failed_detail = root + '/revisions/2'
                            page.route(failed_detail, lambda route: route.fulfill(status=503, json={}))
                            refresh.click()
                            expect(page.get_by_text('The source could not be opened.')).to_be_visible()
                            expect(draft).to_have_count(0)
                            page.unroute(failed_detail)
                            refresh.click()
                            expect(draft).to_have_value('Preserve the draft')
                            page.get_by_text('Source maintenance', exact=True).click()
                            action = page.get_by_role('button', name='Rebuild search index', exact=True)
                            action.click()
                            expect(page.get_by_text('Search index rebuilt for revision 2. Your draft was kept.', exact=True)).to_be_visible()
                            assert draft.input_value() == 'Preserve the draft'
                            action.click()
                            expect(page.locator('.knowledge-error')).to_contain_text('The saved state changed.')
                            assert draft.input_value() == 'Preserve the draft' and len(rebuilds) == 2
                            page.get_by_role('button', name='Export JSON', exact=True).click()
                            expect(page.locator('.knowledge-error')).to_contain_text('The saved state changed.')
                            assert len(downloads) == 1
                            page.get_by_label('View revision').select_option('1')
                            expect(page.locator('.knowledge-source-text')).to_contain_text('Historical text')
                            expect(page.get_by_role('button', name='Export JSON', exact=True)).to_be_disabled()
                            page.get_by_text('Source maintenance', exact=True).click()
                            expect(page.get_by_role('button', name='Rebuild search index', exact=True)).to_be_disabled()
                    assert not page.evaluate('document.documentElement.scrollWidth > innerWidth')
                    assert not unexpected and not errors, (unexpected, errors)
                    results.append({'width': width, 'case': case, 'status': 'PASS', 'synthetic_reindex_posts': len(rebuilds)})
                    page.close()
        finally:
            browser.close()
    print(json.dumps({'execution_kind': 'synthetic_browser_fixture', 'cases': results,
                      'model_calls': 0, 'real_api_writes': 0}, sort_keys=True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--web-url', default='http://127.0.0.1:5175')
    parser.add_argument('--browser', default='/usr/bin/google-chrome')
    args = parser.parse_args()
    run(args.web_url.rstrip('/'), args.browser)
