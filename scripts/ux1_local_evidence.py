"""Read-only Local Web/runtime evidence after the final deployment batch.

Does not build, restart, migrate, seed, sign in, infer a response, or deploy.
Reports old API/Worker images separately from Web acceptance.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]


def command(arguments):
    return subprocess.run(arguments, cwd=ROOT, capture_output=True, text=True, timeout=30, check=True).stdout.strip()


def run(args):
    if not re.fullmatch(r'[a-f0-9]{40}', args.expected_web_revision):
        raise ValueError('Supply the exact 40-character Web source revision.')
    source = command(['git', 'rev-parse', 'HEAD'])
    dirty = bool(command(['git', 'status', '--porcelain']))
    containers, errors = [], []
    names = command(['docker', 'ps', '-a', '--filter', 'name=agentic-company-local-', '--format', '{{.Names}}']).splitlines()
    for name in names:
        if not re.fullmatch(r'agentic-company-local-[a-z0-9-]+-1', name):
            continue
        try:
            value = command(['docker', 'inspect', '--format',
                '{{json .Image}}|{{json .State.Status}}|{{json (index .Config.Labels "org.opencontainers.image.revision")}}', name])
            image, state, revision = [json.loads(part) for part in value.split('|')]
            containers.append({'name': name, 'image': image, 'state': state, 'revision': revision})
        except (subprocess.SubprocessError, ValueError):
            errors.append('Container evidence unavailable: ' + name)
    schema = None
    try:
        schema = command(['docker', 'exec', 'agentic-company-local-db-1', 'psql', '-U', 'agentic_company', '-d', 'agentic_company', '-Atc',
                          'BEGIN READ ONLY; SELECT version_num FROM alembic_version ORDER BY version_num; COMMIT;']).splitlines()
        schema = [item for item in schema if item not in ('BEGIN', 'COMMIT')]
    except subprocess.SubprocessError:
        errors.append('Database schema read unavailable; no migration attempted')
    http = {}
    for name, url in [('web', 'http://127.0.0.1:5173/'), ('api', 'http://127.0.0.1:8000/health')]:
        try:
            with urlopen(url, timeout=10) as response:
                http[name] = response.status
        except Exception:
            http[name] = None
    web = next((item for item in containers if item['name'] == 'agentic-company-local-web-1'), None)
    web_matches = bool(web and web['revision'] == args.expected_web_revision and web['state'] == 'running')
    app = [item for item in containers if item['name'] not in ('agentic-company-local-db-1', 'agentic-company-local-web-1')]
    all_services_match = bool(app) and all(item['revision'] == args.expected_web_revision for item in app)
    report = {'timestamp': datetime.now(timezone.utc).isoformat(), 'source_head': source, 'source_dirty': dirty,
              'expected_web_revision': args.expected_web_revision, 'web_matches_expected': web_matches,
              'api_worker_images_match_web': all_services_match, 'containers': containers,
              'database_revisions': schema, 'http': http, 'errors': errors,
              'web_evidence': 'PASS' if web_matches and http['web'] == 200 else 'INCOMPLETE',
              'integrated_runtime_acceptance': 'NOT_ACCEPTED', 'provider_acceptance': 'NOT_RUN',
              'human_uat': 'NOT_RUN', 'production_release_ready': False}
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2))
    print(json.dumps({'web_evidence': report['web_evidence'], 'integrated_runtime_acceptance': 'NOT_ACCEPTED',
                      'api_worker_images_match_web': all_services_match, 'errors': errors}))
    return 0 if report['web_evidence'] == 'PASS' else 1


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--expected-web-revision', required=True)
    parser.add_argument('--report', default='.local/ux-audit/ux1-34/runtime.json')
    raise SystemExit(run(parser.parse_args()))
