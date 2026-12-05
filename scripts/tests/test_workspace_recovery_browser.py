"""Browser-harness guard and receipt tests; no browser, API or provider is started."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from textwrap import dedent
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import MagicMock, Mock, patch


SCRIPTS = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('workspace_recovery_browser', SCRIPTS / 'smoke_workspace_recovery_browser.py')
browser_fixture = importlib.util.module_from_spec(SPEC)
sys.path.insert(0, str(SCRIPTS))
try:
    SPEC.loader.exec_module(browser_fixture)
finally:
    sys.path.pop(0)

BASE = 'http://127.0.0.1:5173'
PREFIX = BASE + '/api/workspaces/' + browser_fixture.WORKSPACE + '/'


class FixtureRequestTests(unittest.TestCase):
    def setUp(self):
        self.records = browser_fixture.recovery_records()

    def kind(self, path, method='GET'):
        return browser_fixture.request_kind(method, path, BASE, self.records)

    def test_only_plain_loopback_preview_origins_are_accepted(self):
        for value in (BASE, 'http://localhost:5173/', 'http://[::1]:5173'):
            self.assertIsNotNone(browser_fixture.preview_origin(value))
        for value in ('https://example.invalid', 'file:///tmp/index.html', BASE + '/workspaces',
                      BASE + '?session=anything', BASE + '#fragment', 'http://user@127.0.0.1:5173'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                browser_fixture.preview_origin(value)

    def test_known_reads_and_built_assets_keep_their_classification(self):
        self.assertEqual(self.kind(BASE + '/api/auth/session'), 'api')
        self.assertEqual(self.kind(PREFIX + 'missions'), 'api')
        self.assertEqual(self.kind(PREFIX + f'missions/{browser_fixture.MISSION}/documents'), 'api')
        self.assertEqual(self.kind(PREFIX + 'projects?include_archived=false'), 'api')
        self.assertEqual(self.kind(PREFIX + 'reviews?offset=0'), 'api')
        self.assertEqual(self.kind(PREFIX + 'conversations?assistant=true'), 'api')
        self.assertEqual(self.kind(PREFIX + 'work-inbox?owner=mine'), 'work-inbox')
        self.assertEqual(self.kind(PREFIX + 'work-inbox?include_summary=true'), 'work-inbox')
        self.assertEqual(self.kind(PREFIX + 'work-inbox?owner=mine&include_summary=true'), 'work-inbox')
        self.assertEqual(self.kind(BASE + '/assets/WorkspaceView-Ab12.js'), 'static')
        self.assertEqual(self.kind(BASE + '/assets/inter-latin-Ab12.woff2'), 'static')
        self.assertEqual(self.kind(BASE + f'/workspaces/{browser_fixture.WORKSPACE}/overview'), 'static')

    def test_approved_advisory_mission_reads_an_explicit_absent_patch(self):
        key = f'missions/{browser_fixture.MISSION}/patch-draft'
        self.assertIn(key, self.records)
        self.assertIsNone(self.records[key])
        self.assertIsNone(self.records[f'missions/{browser_fixture.MISSION}/execution'])
        self.assertEqual(self.records['checkouts'], [])
        self.assertEqual(self.kind(PREFIX + key), 'api')

        page = Mock()
        unexpected = browser_fixture.install(page, browser_fixture.WORKSPACE, records=self.records)
        responder = page.route.call_args.args[1]
        route = Mock(request=SimpleNamespace(method='GET', url=PREFIX + key))
        browser_fixture.guard_route(route, BASE, self.records, unexpected)
        route.fallback.assert_called_once_with()
        route.continue_.assert_not_called()
        route.abort.assert_not_called()
        responder(route)
        route.fulfill.assert_called_once_with(content_type='application/json', body='null')
        self.assertEqual(unexpected, [])

    def test_api_responder_sees_scenario_state_replaced_after_install(self):
        page = Mock()
        unexpected = browser_fixture.install(page, browser_fixture.WORKSPACE, records=self.records)
        responder = page.route.call_args.args[1]
        self.assertTrue(self.records['missions'])
        self.records['missions'] = []
        route = Mock(request=SimpleNamespace(method='GET', url=PREFIX + 'missions'))
        responder(route)
        route.fulfill.assert_called_once_with(content_type='application/json', body='[]')
        self.assertEqual(unexpected, [])

    def test_patch_read_does_not_allow_other_ids_methods_or_query_scope(self):
        path = PREFIX + f'missions/{browser_fixture.MISSION}/patch-draft'
        rejected = [('GET', path.replace(browser_fixture.MISSION, 'foreign-mission')),
                    ('GET', path.replace(browser_fixture.WORKSPACE, 'foreign-workspace')),
                    ('GET', path + '?mission_id=foreign'), ('GET', path + '/accept'),
                    ('GET', path + '/retry')]
        rejected.extend((method, path) for method in ('POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS', 'HEAD'))
        for method, url in rejected:
            with self.subTest(method=method, url=url):
                route = Mock(request=SimpleNamespace(method=method, url=url))
                unexpected = []
                browser_fixture.guard_route(route, BASE, self.records, unexpected)
                route.abort.assert_called_once_with('blockedbyclient')
                route.fallback.assert_not_called()
                route.continue_.assert_not_called()
                route.fulfill.assert_not_called()
                self.assertEqual(len(unexpected), 1)
                self.assertEqual(unexpected[0]['method'], method)
                self.assertEqual(unexpected[0]['url'], url)

    def test_external_origins_other_ports_and_workspace_substitution_are_rejected(self):
        for url in (PREFIX.replace('127.0.0.1', 'example.invalid') + 'work-inbox?owner=mine',
                    PREFIX.replace(':5173', ':8000') + 'work-inbox?owner=mine',
                    PREFIX.replace('127.0.0.1', 'localhost') + 'missions',
                    PREFIX.replace(browser_fixture.WORKSPACE, 'other-workspace') + 'work-inbox?owner=mine',
                    BASE + '/api/private-records', BASE + '/api', BASE + '/assets/%2e%2e/api/private',
                    BASE.replace('http:', 'ws:') + '/socket'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.kind(url)

    def test_mutations_never_reach_a_fixture_or_the_preview(self):
        for method in ('POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS', 'HEAD'):
            for url in (PREFIX + 'work-inbox', PREFIX + 'conversations', BASE + '/assets/app.js'):
                with self.subTest(method=method, url=url), self.assertRaises(ValueError):
                    self.kind(url, method)

    def test_query_scope_cannot_be_dropped_duplicated_or_widened(self):
        for path in ('work-inbox?owner=mine&workspace_id=foreign', 'work-inbox?owner=mine&owner=agent',
                     'work-inbox?owner=', 'work-inbox?owner=agent', 'work-inbox?after=cursor',
                     'work-inbox?q=unconfigured', 'work-inbox?owner', 'work-inbox?include_summary=false',
                     'work-inbox?include_summary=true&after=cursor', 'projects?include_archived=true',
                     'reviews?offset=1', 'conversations?assistant=false', 'missions?project_id=foreign'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.kind(PREFIX + path)
        with self.assertRaises(ValueError):
            self.kind(BASE + '/api/auth/session?workspace=foreign')

    def test_forbidden_route_is_aborted_before_fallback_or_network(self):
        route = Mock(request=SimpleNamespace(method='POST', url=PREFIX + 'conversations'))
        unexpected = []
        browser_fixture.guard_route(route, BASE, self.records, unexpected)
        route.abort.assert_called_once_with('blockedbyclient')
        route.fallback.assert_not_called()
        route.continue_.assert_not_called()
        route.fulfill.assert_not_called()
        self.assertEqual(unexpected[0]['method'], 'POST')
        route.reset_mock()
        route.request = SimpleNamespace(method='GET', url=PREFIX + 'missions')
        browser_fixture.reject_route(route, unexpected, 'Unconfigured popup or worker')
        route.abort.assert_called_once_with('blockedbyclient')
        route.fallback.assert_not_called()
        route.continue_.assert_not_called()

    def test_mine_query_returns_only_current_human_work_and_cannot_mask_foreign_scope(self):
        route = Mock(request=SimpleNamespace(method='GET', url=PREFIX + 'work-inbox?owner=mine&include_summary=true'))
        unexpected = []
        browser_fixture.guard_route(route, BASE, self.records, unexpected)
        result = route.fulfill.call_args.kwargs['json']
        self.assertEqual([item['id'] for item in result['items']], [browser_fixture.MANUAL_TASK])
        self.assertEqual(result['summary']['total'], 1)
        self.assertEqual(result['summary']['board_counts']['todo'], 1)
        self.assertEqual(result['summary']['assigned_agent_profiles'], [])
        self.assertEqual(unexpected, [])
        route.request.url = PREFIX.replace(browser_fixture.WORKSPACE, 'foreign') + 'work-inbox?owner=mine'
        route.reset_mock()
        browser_fixture.guard_route(route, BASE, self.records, unexpected)
        route.abort.assert_called_once()
        route.fulfill.assert_not_called()


class ProvenanceTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.git('init', '--quiet')
        (self.root / 'fixture.txt').write_text('Synthetic source.\n', encoding='utf-8')
        self.commit('Initial synthetic source')
        self.head = self.git('rev-parse', 'HEAD')

    def git(self, *arguments):
        return subprocess.check_output(['git', '-C', str(self.root), '-c', 'user.name=Fixture',
            '-c', 'user.email=fixture@example.invalid', '-c', 'commit.gpgsign=false', *arguments],
            text=True, stderr=subprocess.PIPE).strip()

    def commit(self, message):
        self.git('add', '.')
        self.git('commit', '--quiet', '-m', message)

    def test_clean_checkout_records_actual_commit_tree_and_event_identity(self):
        result = browser_fixture.source_provenance(self.root, {'GITHUB_SHA': self.head,
            'UX_SUBMITTED_SHA': self.head, 'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '2'})
        self.assertEqual(result['tested_sha'], self.head)
        self.assertEqual(result['submitted_sha'], self.head)
        self.assertEqual(result['tested_tree_sha'], self.git('rev-parse', 'HEAD^{tree}'))
        self.assertTrue(result['tracked_source_clean'])
        self.assertEqual(result['run_attempt'], '2')

    def test_wrong_expected_commit_or_unrelated_submitted_commit_fails_closed(self):
        for environment in ({'GITHUB_SHA': 'a' * 40}, {'UX_SUBMITTED_SHA': 'b' * 40}, {'GITHUB_SHA': 'short'}):
            with self.subTest(environment=environment), self.assertRaises(ValueError):
                browser_fixture.source_provenance(self.root, environment)

    def test_changed_tracked_source_cannot_claim_clean_commit_evidence(self):
        (self.root / 'fixture.txt').write_text('Changed source.\n', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Tracked source files changed'):
            browser_fixture.source_provenance(self.root, {})

    def test_untracked_evidence_does_not_change_the_tested_source_identity(self):
        (self.root / 'synthetic-report.json').write_text('{}\n', encoding='utf-8')
        self.assertEqual(browser_fixture.source_provenance(self.root, {})['tested_sha'], self.head)

    def test_a_linear_parent_is_not_misreported_as_a_tested_pr_merge(self):
        (self.root / 'second.txt').write_text('Second source.\n', encoding='utf-8')
        self.commit('Second synthetic source')
        with self.assertRaisesRegex(ValueError, 'submitted SHA'):
            browser_fixture.source_provenance(self.root, {'UX_SUBMITTED_SHA': self.head})

    def test_submitted_head_and_shallow_tested_merge_are_recorded_separately(self):
        self.git('checkout', '--quiet', '-b', 'submitted')
        (self.root / 'submitted.txt').write_text('Submitted source.\n', encoding='utf-8')
        self.commit('Submitted fixture change')
        submitted = self.git('rev-parse', 'HEAD')
        self.git('checkout', '--quiet', '--detach', self.head)
        (self.root / 'base.txt').write_text('Base source.\n', encoding='utf-8')
        self.commit('Base fixture change')
        self.git('merge', '--quiet', '--no-ff', 'submitted', '-m', 'Synthetic tested merge')
        tested = self.git('rev-parse', 'HEAD')
        (self.root / '.git' / 'shallow').write_text(tested + '\n', encoding='utf-8')
        self.assertEqual(self.git('rev-parse', '--is-shallow-repository'), 'true')
        result = browser_fixture.source_provenance(self.root, {'GITHUB_SHA': tested, 'UX_SUBMITTED_SHA': submitted})
        self.assertNotEqual(submitted, tested)
        self.assertEqual(result['submitted_sha'], submitted)
        self.assertEqual(result['tested_sha'], tested)
        self.assertIn(submitted, result['parents'])


class PromptLayoutTests(unittest.TestCase):
    def test_mobile_prompt_field_stays_full_width_and_does_not_overlap_submit(self):
        page = Mock()
        page.locator.return_value.evaluate.return_value = {
            'field_bottom': 162, 'button_top': 163, 'field_width': 260, 'field_height': 62, 'field_min_height': '62px', 'inline_min_height': '62px', 'root_width': 270,
        }
        browser_fixture.assert_mobile_prompt_layout(page, 320)
        page.locator.return_value.evaluate.return_value = {
            'field_bottom': 162, 'button_top': 80, 'field_width': 260, 'field_height': 62, 'root_width': 270,
        }
        with self.assertRaisesRegex(AssertionError, 'overlaps'):
            browser_fixture.assert_mobile_prompt_layout(page, 320)
        page.locator.return_value.evaluate.return_value = {
            'field_bottom': 100, 'button_top': 101, 'field_width': 260, 'field_height': 48, 'field_min_height': '62px', 'inline_min_height': '62px', 'root_width': 270,
        }
        with self.assertRaisesRegex(AssertionError, 'placeholder is clipped'):
            browser_fixture.assert_mobile_prompt_layout(page, 320)

    def test_desktop_prompt_layout_does_not_apply_mobile_stacking_rule(self):
        page = Mock()
        browser_fixture.assert_mobile_prompt_layout(page, 390)
        page.locator.assert_not_called()


class CaptureReportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.args = SimpleNamespace(output=str(self.root), base_url=BASE, initialize_only=False, chrome=None)

    def read(self):
        return json.loads((self.root / 'report.json').read_text(encoding='utf-8'))

    def test_initial_manifest_is_not_run_with_every_named_check_unexecuted(self):
        browser_fixture.CaptureReport(self.root, BASE)
        result = self.read()
        expected = len(browser_fixture.VIEWPORTS) * len(browser_fixture.APPEARANCES) * len(browser_fixture.CHECKS)
        self.assertEqual((result['status'], result['executed'], result['failed'], result['skipped']), ('NOT_RUN', 0, 0, expected))
        self.assertIn('Configured native conversation', result['not_run'])
        self.assertIn('Human visual comparison', result['not_run'])
        self.assertIn('work-board', browser_fixture.CHECKS)
        self.assertIn('command-menu', browser_fixture.CHECKS)
        self.assertIn('component-sheet', browser_fixture.CHECKS)
        self.assertIn('navigation', browser_fixture.CHECKS)
        self.assertIn('home-partial-failure', browser_fixture.CHECKS)
        self.assertIn('home-empty', browser_fixture.CHECKS)

    def test_partial_failure_retains_passed_checks_and_never_becomes_pass(self):
        report = browser_fixture.CaptureReport(self.root, BASE)
        report.value['status'] = 'RUNNING'
        report.begin(1366, 768, 'dark', 'home')
        report.passed()
        report.begin(1366, 768, 'dark', 'handoff')
        report.fail(AssertionError('Draft changed'))
        result = self.read()
        expected = len(browser_fixture.VIEWPORTS) * len(browser_fixture.APPEARANCES) * len(browser_fixture.CHECKS)
        self.assertEqual((result['status'], result['passed'], result['failed'], result['executed'], result['skipped']),
            ('FAIL', 1, 1, 2, expected - 2))
        with self.assertRaises(ValueError):
            report.complete()

    def test_incomplete_capture_cannot_be_silently_completed_or_repeated(self):
        report = browser_fixture.CaptureReport(self.root, BASE)
        with self.assertRaises(ValueError):
            report.complete()
        report.begin(1366, 768, 'dark', 'home')
        report.passed()
        with self.assertRaises(ValueError):
            report.begin(1366, 768, 'dark', 'home')

    def test_predependency_initialization_does_not_import_or_launch_playwright(self):
        self.args.initialize_only = True
        with patch.object(browser_fixture, 'source_provenance', return_value={'tested_sha': 'a' * 40}), \
                patch.object(browser_fixture.subprocess, 'check_output', return_value='v24.0.0\n'), \
                patch.dict(sys.modules, {'playwright': None, 'playwright.sync_api': None}), redirect_stdout(io.StringIO()):
            browser_fixture.run(self.args)
        self.assertEqual(self.read()['status'], 'NOT_RUN')
        self.assertEqual(self.read()['source']['tested_sha'], 'a' * 40)

    def test_source_preflight_failure_writes_not_run_and_reraises(self):
        with patch.object(browser_fixture, 'source_provenance', side_effect=ValueError('Checkout mismatch')), \
                redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'Checkout mismatch'):
            browser_fixture.run(self.args)
        result = self.read()
        self.assertEqual((result['status'], result['executed']), ('NOT_RUN', 0))
        self.assertEqual(result['error']['message'], 'Checkout mismatch')

    def test_driver_failure_writes_failed_named_check_and_reraises(self):
        browser = Mock(version='synthetic-driver')
        browser.new_context.side_effect = RuntimeError('Context unavailable')
        driver = SimpleNamespace(chromium=SimpleNamespace(launch=Mock(return_value=browser), executable_path='fixture'))
        manager = MagicMock()
        manager.__enter__.return_value = driver
        sync_module = ModuleType('playwright.sync_api')
        sync_module.expect = Mock()
        sync_module.sync_playwright = Mock(return_value=manager)
        with patch.object(browser_fixture, 'source_provenance', return_value={'tested_sha': 'a' * 40}), \
                patch.object(browser_fixture.subprocess, 'check_output', return_value='v24.0.0\n'), \
                patch.object(browser_fixture.importlib.metadata, 'version', return_value='1.62.0'), \
                patch.dict(sys.modules, {'playwright.sync_api': sync_module}), \
                redirect_stdout(io.StringIO()), self.assertRaisesRegex(RuntimeError, 'Context unavailable'):
            browser_fixture.run(self.args)
        result = self.read()
        expected = len(browser_fixture.VIEWPORTS) * len(browser_fixture.APPEARANCES) * len(browser_fixture.CHECKS)
        self.assertEqual((result['status'], result['executed'], result['failed'], result['skipped']), ('FAIL', 1, 1, expected - 1))
        browser.close.assert_called_once()


class WorkflowAvailabilityTests(unittest.TestCase):
    def test_runner_temp_is_resolved_in_a_step_before_capture_and_matches_artifact_path(self):
        workflow = (SCRIPTS.parent / '.github/workflows/ci.yml').read_text(encoding='utf-8')
        # GitHub does not expose the runner context in jobs.<job_id>.env.
        job_environment_blocks = re.findall(r'^    env:\n((?:^      .*\n)*)', workflow, re.MULTILINE)
        self.assertTrue(job_environment_blocks)
        for block in job_environment_blocks:
            self.assertNotRegex(block, r'\$\{\{[^}]*\brunner\.')
        job = workflow.split('\n  browser-fixture:', 1)[1].split('\n  quickstart:', 1)[0]
        commands = re.findall(r'^        run: \|\n((?:^          .*\n)*)', job, re.MULTILINE)
        initialization = next(command for command in commands if 'GITHUB_ENV' in command)
        self.assertLess(job.index(initialization), job.index('--initialize-only'))
        self.assertIn('path: ${{ runner.temp }}/workspace-recovery/', job)
        with tempfile.TemporaryDirectory(prefix='fixture runner ') as temporary:
            environment_file = Path(temporary) / 'github-env'
            subprocess.run(['bash', '-eu', '-c', dedent(initialization)], check=True,
                env={**os.environ, 'RUNNER_TEMP': temporary, 'GITHUB_ENV': str(environment_file)})
            self.assertEqual(environment_file.read_text(encoding='utf-8'),
                f'BROWSER_EVIDENCE_DIR={temporary}/workspace-recovery\n')


if __name__ == '__main__':
    unittest.main()
