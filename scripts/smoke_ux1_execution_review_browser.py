"""Synthetic execution review: exact evidence, explicit decision and conflict recovery."""

import argparse
import json

from playwright.sync_api import sync_playwright


MISSION = '00000000-0000-4000-8000-000000000991'


def run(base_url, workspace_id, chrome):
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=chrome)
        try:
            results = []
            for scenario in ('conflict', 'changes', 'accepted', 'forbidden', 'mismatch'):
                page = browser.new_page(viewport={'width': 390, 'height': 844})
                errors, posts = [], []
                changed = [False]
                page.on('pageerror', lambda error: errors.append(str(error)))
                root = f'**/api/workspaces/{workspace_id}'

                def reply(route, data, status=200):
                    route.fulfill(status=status, content_type='application/json', body=json.dumps(data))

                def execution():
                    return {'id': 'fixture-execution-1', 'mission_id': MISSION, 'workspace_id': workspace_id,
                            'worktree_id': 'fixture-tree-1', 'file_path': 'src/example.py',
                            'expected_sha256': 'a' * 64, 'replacement_sha256': 'b' * 64,
                            'state': ('reviewed' if scenario == 'accepted' else 'changes_required') if changed[0] and scenario in ('changes', 'accepted') else 'review_ready',
                            'error_code': None, 'attempts': 1,
                            'evidence': {'before_sha256': 'a' * 64, 'after_sha256': ('c' if scenario == 'mismatch' else 'b') * 64,
                                         'file_path': 'src/example.py', 'recovered_prior_write': False,
                                         **({'human_review': posts[0]} if changed[0] and scenario in ('changes', 'accepted') else {})}}

                page.route(root + '/capabilities', lambda route: reply(route, {
                    'mode': 'local', 'role': 'operator', 'edit': True, 'review': True, 'manage': True,
                    'operations': [{'method': 'POST', 'route': '/api/workspaces/{workspace_id}/missions/{mission_id}/execution/review'}]}))
                page.route(root + '/missions', lambda route: reply(route, [{
                    'id': MISSION, 'workspace_id': workspace_id, 'objective': 'Review synthetic execution',
                    'state': ('reviewed' if scenario == 'accepted' else 'changes_required') if changed[0] and scenario in ('changes', 'accepted') else 'review_ready',
                    'attempts': 1, 'error_code': None, 'proposal': None}]))
                page.route(root + f'/missions/{MISSION}/execution', lambda route: reply(route, {'detail': 'Forbidden'} if changed[0] and scenario == 'forbidden' else execution(), 403 if changed[0] and scenario == 'forbidden' else 200))
                page.route(root + f'/missions/{MISSION}/qa', lambda route: reply(route, None))
                page.route(root + f'/missions/{MISSION}/tasks', lambda route: reply(route, []))
                page.route(root + '/organization/agents', lambda route: reply(route, []))
                page.route(root + '/organization/collaborations', lambda route: reply(route, []))

                def review(route):
                    posts.append(route.request.post_data_json)
                    changed[0] = True
                    reply(route, {'detail': 'Execution evidence changed'} if scenario == 'conflict' else {'detail': 'Forbidden'} if scenario == 'forbidden' else execution(),
                          409 if scenario == 'conflict' else 403 if scenario == 'forbidden' else 200)

                page.route(root + f'/missions/{MISSION}/execution/review', review)
                page.goto(f'{base_url.rstrip("/")}/workspaces/{workspace_id}/missions/{MISSION}', wait_until='networkidle')
                choice = page.get_by_label('Decision for this execution', exact=True)
                choice.select_option('changes_required' if scenario == 'changes' else 'accepted')
                note = page.get_by_label('Review note (required)', exact=True)
                note.fill('Reviewing this exact recorded change; functional tests are not run.')
                page.get_by_text('Exact reviewed change', exact=True).click()
                assert page.get_by_text('b' * 64, exact=True).count() >= 1
                action = page.get_by_role('button', name='Request changes to this execution' if scenario == 'changes' else 'Accept this execution evidence', exact=True)
                if scenario == 'mismatch':
                    assert action.is_disabled() and not posts
                    page.get_by_text('The recorded content hash does not match', exact=False).wait_for()
                else:
                    action.click()
                    if scenario == 'conflict':
                        page.get_by_text('Execution evidence changed', exact=False).wait_for()
                        assert choice.input_value() == ''
                        assert note.input_value().startswith('Reviewing this exact')
                        choice.select_option('accepted')
                        assert page.get_by_role('button', name='Accept this execution evidence', exact=True).is_disabled()
                        page.get_by_role('button', name='Refresh evidence', exact=True).click()
                        choice.wait_for()
                        assert choice.input_value() == '' and note.input_value().startswith('Reviewing this exact')
                    elif scenario == 'forbidden':
                        page.get_by_text('Permission denied.', exact=False).first.wait_for()
                        choice.wait_for(state='hidden')
                        assert page.get_by_text('b' * 64, exact=True).count() == 0
                    else:
                        choice.wait_for(state='hidden')
                        assert posts[0]['decision'] == ('accepted' if scenario == 'accepted' else 'changes_required')
                        page.get_by_role('region', name='Recorded execution review').wait_for()
                        assert page.get_by_text('Reviewing this exact recorded change; functional tests are not run.', exact=True).count() == 1
                        if scenario == 'accepted':
                            assert page.get_by_text('Evidence accepted; no release authorization.', exact=True).count() == 1
                    assert len(posts) == 1
                assert not errors and not page.evaluate('document.documentElement.scrollWidth > innerWidth'), errors
                results.append({'scenario': scenario, 'pass': True, 'intercepted_posts': len(posts), 'pageerrors': 0})
                page.close()
            print(json.dumps(results))
        finally:
            browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5175')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
