"""Guard/provenance regressions and a real disposable API/worker contract check.

The API integration uses a deterministic in-process provider response. These
tests never launch a browser and are not screenshot or live-provider acceptance.
"""
from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
try:
    import smoke_workspace_journeys_browser as journey
finally:
    sys.path.pop(0)

BASE = 'http://127.0.0.1:5174'
WORKSPACE, TASK, CONVERSATION, TURN, RUN = [str(uuid4()) for _ in range(5)]


class JourneyGuardTests(unittest.TestCase):
    def setUp(self):
        self.guard = journey.JourneyGuard(BASE)
        self.guard.workspace_id, self.guard.task_id = WORKSPACE, TASK
        self.guard.conversation_id, self.guard.turn_id = CONVERSATION, TURN
        self.prefix = BASE + '/api/workspaces/' + WORKSPACE

    def test_only_generated_scope_and_exact_read_queries_are_admitted(self):
        for path in ('/capabilities', '/manual-tasks/' + TASK, '/manual-tasks/' + TASK + '/relationships',
                     '/projects?include_archived=false', '/reviews?offset=0', '/conversations?assistant=true',
                     '/conversations/' + CONVERSATION + '/readiness?turn_id=' + TURN,
                     '/action-readiness?action=save_task', f'/tasks/{TASK}/discussion',
                     f'/action-readiness?action=assistant_reply&conversation_id={CONVERSATION}&turn_id={TURN}',
                     '/work-inbox?include_summary=true'):
            with self.subTest(path=path):
                self.assertEqual(self.guard.classify('GET', self.prefix + path), 'api')
        for url in (self.prefix.replace(WORKSPACE, str(uuid4())) + '/capabilities',
                    self.prefix + '/manual-tasks/' + str(uuid4()),
                    f'{self.prefix}/tasks/{uuid4()}/discussion',
                    self.prefix + '/action-readiness?action=save_task&task_id=' + str(uuid4()),
                    f'{self.prefix}/action-readiness?action=assistant_reply&conversation_id={CONVERSATION}&turn_id={uuid4()}',
                     self.prefix + '/work-inbox?include_summary=false',
                    self.prefix + '/projects?include_archived=true', self.prefix + '/work-inbox?project_id=foreign',
                    self.prefix + '/conversations/' + CONVERSATION + '/readiness?turn_id=' + str(uuid4()),
                    self.prefix + '/reviews?offset=0&offset=0',
                    self.prefix.replace('127.0.0.1', 'localhost') + '/capabilities',
                    self.prefix.replace(':5174', ':8000') + '/capabilities',
                    'https://example.invalid/api/workspaces'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.guard.classify('GET', url)

    def test_only_exact_reply_confirmation_can_start_once(self):
        path = self.prefix + f'/conversations/{CONVERSATION}/turns/{TURN}/start'
        body = {'expected_capacity_revision': 1, 'expected_price_revision': 1, 'output_tokens': 256,
                'expected_context_sha256': 'a' * 64, 'confirm_max_reservation_microusd': 8448}
        with self.assertRaises(ValueError):
            self.guard.classify('POST', path, body)
        self.guard.expected_start = body
        self.assertEqual(self.guard.classify('POST', path, body), 'start')
        for change in ({'prepare_repair_plan': True}, {'save_proposed_task': True},
                       {'confirm_max_reservation_microusd': 8449}, {'expected_context_sha256': 'b' * 64}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.guard.classify('POST', path, {**body, **change})
        self.guard.observe_write('start', {'id': TURN, 'conversation_id': CONVERSATION, 'state': 'queued', 'run_id': RUN})
        with self.assertRaises(ValueError):
            self.guard.classify('POST', path, body)

    def test_unexpected_effects_are_aborted_without_forwarding(self):
        for method, path in (('POST', '/artifacts'), ('POST', '/missions'), ('PUT', '/assistant/settings'),
                             ('POST', '/model-connections'), ('DELETE', '/manual-tasks/' + TASK)):
            with self.subTest(method=method, path=path):
                route = Mock(request=SimpleNamespace(method=method, url=self.prefix + path, post_data_json={}))
                self.guard.route(route)
                route.abort.assert_called_once_with('blockedbyclient')
                route.fetch.assert_not_called()
                route.continue_.assert_not_called()
                route.fulfill.assert_not_called()

    def test_workspace_scope_comes_from_the_unchanged_real_http_receipt(self):
        guard = journey.JourneyGuard(BASE)
        route = Mock(request=SimpleNamespace(method='POST', url=BASE + '/api/workspaces',
            post_data_json={'name': journey.WORKSPACE_NAME, 'description': '', 'blueprint_id': 'blank'}))
        response = Mock(status=201)
        response.json.return_value = {'id': WORKSPACE}
        route.fetch.return_value = response
        guard.route(route)
        route.fetch.assert_called_once_with(max_redirects=0, max_retries=0)
        route.fulfill.assert_called_once_with(response=response)
        self.assertEqual(guard.workspace_id, WORKSPACE)
        self.assertEqual(guard.violations, [])
        route.abort.assert_not_called()

    def test_other_scope_receipts_are_not_registered(self):
        with self.assertRaises(ValueError):
            self.guard.observe_write('task', {'id': TASK, 'workspace_id': str(uuid4())})
        with self.assertRaises(ValueError):
            self.guard.observe_write('assistant', {'conversation': {'id': CONVERSATION, 'workspace_id': WORKSPACE},
                'turn': {'id': TURN, 'conversation_id': str(uuid4())}})


class IsolationAndReceiptTests(unittest.TestCase):
    def test_runtime_environment_excludes_installation_credentials_and_proxies(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ, {
                'OPENAI_API_KEY': 'never-inherit', 'HTTPS_PROXY': 'https://proxy.invalid',
                'AGENTIC_COMPANY_PROVIDER_MASTER_KEY': 'never-inherit', 'DATABASE_URL': 'postgresql://private',
                'GITHUB_TOKEN': 'never-inherit'}):
            environment = journey.isolated_environment(temporary)
            for key in ('OPENAI_API_KEY', 'HTTPS_PROXY', 'AGENTIC_COMPANY_PROVIDER_MASTER_KEY', 'GITHUB_TOKEN'):
                self.assertNotIn(key, environment)
            self.assertEqual(environment['DATABASE_URL'], f'sqlite:///{Path(temporary) / "journey.db"}')
            self.assertEqual(environment['AGENTIC_COMPANY_SECURITY_MODE'], 'local')

    @unittest.skipUnless(shutil.which('npm'), 'npm is required to verify the isolated preview configuration.')
    def test_isolated_npm_configuration_loads_without_inheriting_user_config(self):
        with tempfile.TemporaryDirectory() as temporary:
            environment = journey.isolated_environment(temporary)
            self.assertNotEqual(environment['NPM_CONFIG_USERCONFIG'], environment['NPM_CONFIG_GLOBALCONFIG'])
            result = subprocess.run(['npm', 'config', 'get', 'userconfig'], env=environment,
                                    text=True, capture_output=True, timeout=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout.strip(), environment['NPM_CONFIG_USERCONFIG'])

    def test_preview_cleanup_targets_the_process_group_even_after_parent_exit(self):
        process = Mock(pid=12345)
        process.poll.return_value = 1
        with patch.object(journey.os, 'killpg') as kill:
            journey.stop_preview(process)
        kill.assert_called_once_with(12345, signal.SIGTERM)
        process.wait.assert_called_once_with(timeout=5)

    def test_python_external_dns_and_socket_connections_fail_before_network(self):
        violations = []
        with journey.loopback_sockets(violations):
            for host in ('provider.example', '192.0.2.10'):
                with self.subTest(host=host), self.assertRaises(RuntimeError):
                    socket.getaddrinfo(host, 443)
            with socket.socket() as connection, self.assertRaises(RuntimeError):
                connection.connect(('192.0.2.10', 443))
            with socket.socket() as connection, self.assertRaises(RuntimeError):
                connection.connect_ex(('192.0.2.10', 443))
            self.assertTrue(socket.getaddrinfo('127.0.0.1', 80))
        self.assertEqual(len(violations), 4)

    def test_provider_is_deterministic_bounded_and_never_allows_tools_or_repeat(self):
        provider = journey.DeterministicProvider()
        payload = {'model': journey.MODEL_ID, 'messages': [{'role': 'user', 'content': journey.PROMPT}]}
        with self.assertRaises(AssertionError):
            provider(journey.PROVIDER_URL, journey.SYNTHETIC_CREDENTIAL, {**payload, 'tools': [{}]}, timeout_seconds=30)
        self.assertEqual(provider.calls, 0)
        response = provider(journey.PROVIDER_URL, journey.SYNTHETIC_CREDENTIAL, payload, timeout_seconds=30)
        self.assertEqual(response['choices'][0]['message']['content'], journey.REPLY)
        with self.assertRaises(AssertionError):
            provider(journey.PROVIDER_URL, journey.SYNTHETIC_CREDENTIAL, payload, timeout_seconds=30)
        self.assertEqual(provider.calls, 1)

    def test_initial_manifest_and_partial_failure_do_not_claim_browser_acceptance(self):
        with tempfile.TemporaryDirectory() as temporary:
            report = journey.JourneyReport(temporary)
            self.assertEqual((report.value['status'], report.value['executed'], report.value['skipped']), ('NOT_RUN', 0, 14))
            self.assertIn('Live model provider', report.value['not_run'])
            report.begin(1366, 768, 'dark', 'directory')
            report.passed()
            report.begin(1366, 768, 'dark', 'workspace-home')
            report.fail(AssertionError('Workspace creation failed'))
            with self.assertRaises(ValueError):
                report.complete()
            stored = json.loads((Path(temporary) / 'report.json').read_text())
            self.assertEqual((stored['status'], stored['passed'], stored['failed'], stored['skipped']), ('FAIL', 1, 1, 12))

    def test_predependency_initialization_records_source_without_a_browser(self):
        with tempfile.TemporaryDirectory() as temporary, patch.object(journey, 'source_provenance', return_value={'tested_sha': 'a' * 40}):
            result = journey.run(SimpleNamespace(output=temporary, initialize_only=True))
            self.assertEqual(result['status'], 'NOT_RUN')
            self.assertEqual(result['source']['tested_sha'], 'a' * 40)


@unittest.skipUnless(importlib.util.find_spec('sqlalchemy') and importlib.util.find_spec('langgraph'),
                     'The API dependency environment is required for the real Local integration.')
class LocalAPIIntegrationTests(unittest.TestCase):
    def test_keyless_task_and_native_worker_reply_survive_real_api_restart(self):
        from cryptography.fernet import Fernet
        with tempfile.TemporaryDirectory() as temporary, ExitStack() as stack:
            root = Path(temporary)
            key = root / 'provider.key'
            key.write_bytes(Fernet.generate_key())
            key.chmod(0o600)
            stack.enter_context(patch.dict(os.environ, journey.isolated_environment(root), clear=True))
            violations = []
            stack.enter_context(journey.loopback_sockets(violations))
            api = journey.LocalAPI(root)
            stack.callback(api.stop)
            api.start()
            workspace = api.request('POST', '/api/workspaces', {'name': journey.WORKSPACE_NAME, 'blueprint_id': 'blank'})
            guard = journey.JourneyGuard(BASE)
            guard.workspace_id = workspace['id']
            base = '/api/workspaces/' + guard.workspace_id
            task = api.request('POST', base + '/manual-tasks', {'request_id': str(uuid4()), 'title': journey.TASK_TITLE,
                'expected_result': journey.TASK_RESULT, 'owner_agent_id': None, 'assign_to_self': True,
                'priority': 'normal', 'due_on': None})
            guard.task_id = task['id']
            journey.assert_task(api, guard)
            api.restart()
            journey.assert_task(api, guard)

            agent = journey.configure_native_agent(api, guard.workspace_id)
            intake = api.request('POST', base + '/assistant/requests', {'request_id': str(uuid4()),
                'content': journey.PROMPT, 'attachments': []})
            guard.observe_write('assistant', intake)
            self.assertEqual(intake['conversation']['agent_id'], agent)
            self.assertIsNone(intake['turn']['run_id'])
            conversation = base + '/conversations/' + guard.conversation_id
            quote = api.read(conversation + '/readiness?turn_id=' + guard.turn_id)
            started = api.request('POST', conversation + '/turns/' + guard.turn_id + '/start', journey.start_payload(quote))
            self.assertEqual(started['state'], 'queued')
            from agentic_company.chat_model_worker import ChatModelWorker
            from agentic_company.conversation_context import ConversationAuthoritySettings
            provider = journey.DeterministicProvider()
            worker = ChatModelWorker(api.url, ConversationAuthoritySettings('local'), send=provider)
            try:
                self.assertTrue(worker.run_once())
                self.assertEqual(provider.calls, 1)
                self.assertFalse(worker.run_once())
                turn = api.read(conversation + '/turns')['items'][0]
                self.assertEqual((turn['state'], turn['response_text']), ('completed', journey.REPLY))
            finally:
                worker.engine.dispose()
            api.restart()
            self.assertEqual(api.read(conversation + '/turns')['items'][0]['response_text'], journey.REPLY)
            self.assertEqual(api.read(base + '/manual-tasks/' + guard.task_id)['title'], journey.TASK_TITLE)
            self.assertEqual(api.read(base + '/missions'), [])
            self.assertEqual(api.starts, 3)
            self.assertEqual(violations, [])


if __name__ == '__main__':
    unittest.main()
