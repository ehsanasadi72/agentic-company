"""Install one clean Local Web revision using the standard deployment lock.

Run with Python3.12 after the entire source batch is committed. No DB migration,
Worker recreation, Provider probe, volume deletion or Production deployment.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

from deploy import Deployment, ROOT, local_build_revision, operation_lock


def docker(*arguments):
    return subprocess.run(['docker', *arguments], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def install(args):
    if sys.version_info < (3, 12):
        raise RuntimeError('Use Python3.12 for the standard Local deployment preflight.')
    deployment = Deployment('local', ROOT / '.local/local.env')
    report = {'timestamp': datetime.now(timezone.utc).isoformat(), 'scope': 'Local Web only',
              'status': 'NOT_INSTALLED', 'provider_acceptance': 'NOT_RUN', 'runtime_acceptance': 'NOT_ACCEPTED'}
    output = Path(args.report)
    output.parent.mkdir(parents=True, exist_ok=True)
    try:
        with operation_lock(ROOT, deployment.project):
            deployment.basic_checks()
            deployment.require_local_context()
            revision = local_build_revision(ROOT)
            if revision == 'unreleased':
                raise RuntimeError('Commit the complete source batch before installation.')
            container = deployment.project + '-web-1'
            previous = docker('inspect', '--format', '{{.Image}}', container)
            if not re.fullmatch(r'sha256:[0-9a-f]{64}', previous):
                raise RuntimeError('The current Web rollback image could not be identified.')
            # Unique revision tag preserves earlier rollback tags instead of overwriting them.
            rollback = 'agentic-company-ux1-web-rollback:before-' + revision[:12]
            existing = subprocess.run(['docker','image','inspect',rollback],cwd=ROOT,capture_output=True)
            if existing.returncode != 0:
                docker('tag', previous, rollback)
            report.update(source_revision=revision, previous_image=previous, rollback_tag=rollback)
            output.write_text(json.dumps(report, indent=2))
            deployment.compose('build', '--build-arg', 'AGENTIC_COMPANY_REVISION=' + revision, 'web')
            deployment.compose('up', '-d', '--no-deps', '--no-build', 'web')
            actual = docker('inspect', '--format',
                            '{{.Image}} {{index .Config.Labels "org.opencontainers.image.revision"}} {{.State.Status}}', container)
            image, label, state = actual.split()
            report.update(image=image, image_revision=label, container_state=state)
            if label != revision or state != 'running':
                raise RuntimeError('Web revision/state verification failed; inspect the preserved rollback image.')
            report['status'] = 'WEB_INSTALLED'
    except Exception as error:
        report['status'] = 'FAILED'
        report['reason'] = str(error)
        output.write_text(json.dumps(report, indent=2))
        raise
    output.write_text(json.dumps(report, indent=2))
    print(json.dumps({'status': 'WEB_INSTALLED', 'revision': report['source_revision'],
                      'rollback_tag': report['rollback_tag'], 'runtime_acceptance': 'NOT_ACCEPTED'}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', default='.local/ux-audit/ux1-34/web-install.json')
    install(parser.parse_args())
