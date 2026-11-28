"""One final Local UX1 regression batch. Never deploys or calls a model itself.

Run only after the implementation batch is ready. Individual browser scripts
intercept their mutation fixtures; use an explicitly named Local test Workspace.
Partial runs and unexecuted cases are never reported as full acceptance.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlparse
from uuid import UUID


ROOT = Path(__file__).resolve().parents[1]
CASES = [
    ('catalog', 'smoke_ux1_fixture_catalog_browser.py', []),
    ('keyboard-and-semantics', 'smoke_ux1_accessibility_browser.py', []),
    ('overview-agent-chat-history', 'smoke_ux1_preview_browser.py', []),
    ('chat-consent-and-unknown', 'smoke_ux1_chat_browser.py', []),
    ('private-conversation-url', 'smoke_ux1_conversation_route_browser.py', []),
    ('session-and-draft', 'smoke_ux1_session_browser.py', []),
    ('task-review-conflict', 'smoke_ux1_task_review_browser.py', ['--scenario', 'conflict', '--width', '320']),
    ('task-request-changes', 'smoke_ux1_task_review_browser.py', ['--scenario', 'changes', '--width', '1440']),
    ('task-access-revoked', 'smoke_ux1_task_review_browser.py', ['--scenario', 'forbidden', '--width', '390']),
    ('execution-review', 'smoke_ux1_execution_review_browser.py', []),
    ('patch-review', 'smoke_ux1_patch_review_browser.py', []),
    ('collaboration-and-graph', 'smoke_ux1_graph_browser.py', []),
    ('references-and-memory', 'smoke_ux1_response_evidence_browser.py', ['--keyboard']),
    ('revoked-source', 'smoke_ux1_knowledge_citation_browser.py', []),
    ('stale-private-lists', 'smoke_ux1_scoped_lists_browser.py', []),
    ('review-queue-access', 'smoke_ux1_reviews_browser.py', []),
    ('lazy-section-recovery', 'smoke_ux1_lazy_section_browser.py', []),
    ('scope-and-account', 'smoke_ux1_scope_browser.py', []),
]


def run(args):
    parsed = urlparse(args.base_url)
    if parsed.hostname not in ('localhost', '127.0.0.1', '::1') or parsed.scheme not in ('http', 'https'):
        raise ValueError('This acceptance batch is restricted to a Local Web URL.')
    UUID(args.workspace_id)
    selected = set(args.only or [case[0] for case in CASES])
    report = {'started_at': datetime.now(timezone.utc).isoformat(), 'base_url': args.base_url,
              'mutation_mode': 'intercepted_fixtures', 'provider_acceptance': 'NOT_RUN',
              'human_visual_acceptance': 'NOT_RUN', 'cases': []}
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    commands = [(name, [sys.executable, str(ROOT / 'scripts' / file), '--base-url', args.base_url,
                      *([] if file == 'smoke_ux1_scope_browser.py' else ['--workspace-id', args.workspace_id]),
                      '--chrome', args.chrome, *extra])
                for name, file, extra in CASES if name in selected]
    if args.with_build:
        commands = [('frontend-unit', ['npm', '--prefix', 'apps/web', 'test']),
                    ('frontend-build', ['npm', '--prefix', 'apps/web', 'run', 'build']), *commands]
    if args.with_performance:
        commands.append(('performance', [sys.executable, 'scripts/smoke_ux1_performance_browser.py',
            '--base-url', args.base_url, '--workspace-id', args.workspace_id, '--chrome', args.chrome,
            '--server-mode', args.server_mode]))
    if args.capture_review:
        commands.append(('visual-review-packet', [sys.executable, 'scripts/capture_ux1_review.py',
            '--base-url', args.base_url, '--workspace-id', args.workspace_id, '--chrome', args.chrome]))
    if args.expected_web_revision:
        commands.append(('local-web-evidence', [sys.executable, 'scripts/ux1_local_evidence.py',
            '--expected-web-revision', args.expected_web_revision]))
    for name, command in commands:
        row = {'name': name, 'status': 'NOT_RUN'}
        report['cases'].append(row)
        output.write_text(json.dumps(report, indent=2))
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=args.timeout)
            row.update(status='PASS' if result.returncode == 0 else 'FAIL', exit_code=result.returncode,
                       stdout=result.stdout, stderr=result.stderr)
        except subprocess.TimeoutExpired:
            row.update(status='TIMEOUT', reason='Bounded execution timeout; no automatic retry')
        print(json.dumps({'case': name, 'status': row['status']}), flush=True)
        output.write_text(json.dumps(report, indent=2))
        if row['status'] != 'PASS' and args.fail_fast:
            report['status'] = 'FAIL'
            output.write_text(json.dumps(report, indent=2))
            return 1
    complete = selected == {case[0] for case in CASES} and args.with_build
    failed = any(row['status'] != 'PASS' for row in report['cases'])
    report.update(status='FAIL' if failed else 'PASS' if complete else 'PARTIAL', finished_at=datetime.now(timezone.utc).isoformat())
    output.write_text(json.dumps(report, indent=2))
    return 1 if failed else 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:5173')
    parser.add_argument('--workspace-id', required=True)
    parser.add_argument('--chrome', default='/usr/bin/google-chrome')
    parser.add_argument('--with-build', action='store_true')
    parser.add_argument('--only', nargs='+', choices=[case[0] for case in CASES])
    parser.add_argument('--timeout', type=int, default=240)
    parser.add_argument('--fail-fast', action='store_true')
    parser.add_argument('--with-performance', action='store_true')
    parser.add_argument('--server-mode', choices=['development', 'preview'], default='development')
    parser.add_argument('--capture-review', action='store_true')
    parser.add_argument('--expected-web-revision')
    parser.add_argument('--report', default='.local/ux-audit/ux1-32/regression.json')
    sys.exit(run(parser.parse_args()))
