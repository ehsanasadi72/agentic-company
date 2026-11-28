"""Operator-run offline pytest sandbox, using only selected, hash-verified files.

Not a daemon, not a release gate, and not a replacement for authenticated
Mission execution. Docker invocation is only from a trusted host/operator.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import stat
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import time
import uuid
from pathlib import Path

MAX_FILES = 20
MAX_SINGLE_FILE = 256 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024
MAX_SANDBOX_FILE_BYTES = 32 * 1024 * 1024
ALLOWED_EXTENSIONS = {'.py'}
FORBIDDEN_SEGMENTS = {'.git', '.env', '.github', 'secrets', 'credentials', '.venv', 'venv', 'node_modules', '__pycache__'}
SHA_RE = re.compile(r'^[0-9a-f]{64}$')
IDENTITY_RE = re.compile(r'^[a-zA-Z0-9_-]{4,120}$')
GVISOR_SECCOMP = Path(__file__).with_name('qa_gvisor_seccomp.json').resolve()
# Run the trusted check in isolated Python before loading pytest or selected source.
GVISOR_PRECHECK = '''
import os
import sys

if not os.uname().release.endswith("-gvisor"):
    raise SystemExit(125)
try:
    child = os.fork()
except PermissionError:
    os.execv(sys.executable, [sys.executable, *sys.argv[1:]])
if child == 0:
    os._exit(125)
os.waitpid(child, 0)
raise SystemExit(125)
'''


class SandboxInputError(ValueError):
    pass


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def checked_relative(relative: str, *, extensions=ALLOWED_EXTENSIONS) -> list[str]:
    if not isinstance(relative, str) or not relative or len(relative) > 250 or relative.startswith('/') or '\\' in relative:
        raise SandboxInputError('UNSAFE_PATH')
    parts = relative.split('/')
    if any(not p or p in {'.', '..'} or p.lower() in FORBIDDEN_SEGMENTS or p.lower().startswith('.env')
           or p.startswith('.') or any(ord(ch) < 32 for ch in p) for p in parts):
        raise SandboxInputError('UNSAFE_PATH')
    if Path(relative).suffix.lower() not in extensions:
        raise SandboxInputError('UNSUPPORTED_FILE')
    return parts


def read_exact(root: Path, relative: str, *, extensions=ALLOWED_EXTENSIONS) -> bytes:
    parts = checked_relative(relative, extensions=extensions)
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    directory = os.open(root, flags)
    try:
        for part in parts[:-1]:
            next_fd = os.open(part, flags, dir_fd=directory)
            os.close(directory)
            directory = next_fd
        # Reject nonregular files after opening without waiting on a FIFO.
        fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            meta = os.fstat(fd)
            if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or meta.st_size > MAX_SINGLE_FILE:
                raise SandboxInputError('INVALID_SOURCE_TYPE_OR_SIZE')
            result = bytearray()
            while len(result) <= MAX_SINGLE_FILE:
                piece = os.read(fd, min(32768, MAX_SINGLE_FILE + 1 - len(result)))
                if not piece:
                    break
                result.extend(piece)
            if len(result) > MAX_SINGLE_FILE or b'\x00' in result:
                raise SandboxInputError('INVALID_SOURCE_TYPE_OR_SIZE')
            return bytes(result)
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def snapshot(root: Path, manifest: dict, staging: Path) -> str:
    if not isinstance(manifest, dict) or set(manifest) != {'execution_id', 'mission_id', 'workspace_id', 'artifact', 'files', 'recipe'}:
        raise SandboxInputError('INVALID_MANIFEST')
    if any(not isinstance(manifest[key], str) or not IDENTITY_RE.fullmatch(manifest[key])
           for key in ('execution_id', 'mission_id', 'workspace_id')):
        raise SandboxInputError('INVALID_IDENTITY')
    if manifest['recipe'] != 'pytest' or not isinstance(manifest['files'], list) or not 2 <= len(manifest['files']) <= MAX_FILES:
        raise SandboxInputError('UNSUPPORTED_RECIPE')
    artifact = manifest['artifact']
    if not isinstance(artifact, str):
        raise SandboxInputError('INVALID_ARTIFACT')
    paths = set()
    total = 0
    hashes = {}
    for entry in manifest['files']:
        if not isinstance(entry, dict) or set(entry) != {'path', 'sha256'}:
            raise SandboxInputError('INVALID_FILE_ENTRY')
        relative, expected = entry['path'], entry['sha256']
        if not isinstance(relative, str) or not isinstance(expected, str) or not SHA_RE.fullmatch(expected):
            raise SandboxInputError('INVALID_FILE_DIGEST')
        checked_relative(relative)
        if relative in paths:
            raise SandboxInputError('DUPLICATE_SOURCE')
        paths.add(relative)
        data = read_exact(root, relative)
        if sha(data) != expected:
            raise SandboxInputError('SOURCE_CHANGED')
        total += len(data)
        if total > MAX_TOTAL_BYTES:
            raise SandboxInputError('SNAPSHOT_SIZE_LIMIT')
        target = staging / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o444)
        hashes[relative] = expected
    if artifact not in paths or not any(p != artifact and p.startswith('tests/test_') and p.endswith('.py') for p in paths):
        raise SandboxInputError('TEST_AND_ARTIFACT_REQUIRED')
    for directory, folders, files in os.walk(staging):
        os.chmod(directory, 0o555)
    return sha(json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode())


def docker_command(name: str, image_id: str, workspace: Path,
                   result_file: Path | None = None, *, require_gvisor: bool = False) -> list[str]:
    command = [
        'docker', 'run', '--rm', '--name', name, '--pull=never',
        '--network=none', '--ipc=none', '--read-only', '--cap-drop=ALL', '--log-driver=none',
        '--security-opt=no-new-privileges', '--pids-limit=64', '--memory=256m', '--memory-swap=256m', '--cpus=1',
        f'--ulimit=fsize={MAX_SANDBOX_FILE_BYTES}:{MAX_SANDBOX_FILE_BYTES}',
        '--user=65534:65534', '--workdir=/src', '--entrypoint=/usr/local/bin/python',
        '--tmpfs=/tmp:rw,noexec,nosuid,nodev,size=32m',
        '--tmpfs=/run:rw,noexec,nosuid,nodev,size=4m',
        '--env=PYTHONDONTWRITEBYTECODE=1', '--env=PYTHONPATH=/src',
        '--env=PYTEST_DISABLE_PLUGIN_AUTOLOAD=1',
        '--mount', f'type=bind,src={workspace},dst=/src,readonly',
        image_id, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', 'tests',
    ]
    if require_gvisor:
        command[2:2] = ['--runtime=runsc', f'--security-opt=seccomp={GVISOR_SECCOMP}']
        start = command.index(image_id) + 1
        command[start:start] = ['-I', '-S', '-c', GVISOR_PRECHECK]
    if result_file is not None:
        mount = f'type=bind,src={result_file},dst=/qa-results/results.xml'
        command[command.index(image_id):command.index(image_id)] = ['--mount', mount]
        command.append('--junitxml=/qa-results/results.xml')
    return command


def parse_junit_receipt(file: Path) -> dict | None:
    """Parse a bounded pytest XML report, not arbitrary test stdout."""
    try:
        fd = os.open(file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            meta = os.fstat(fd)
            if not stat.S_ISREG(meta.st_mode) or meta.st_nlink != 1 or not 0 < meta.st_size < 65536:
                return None
            with os.fdopen(fd, 'rb', closefd=False) as handle:
                raw = handle.read(65537)
        finally:
            os.close(fd)
        root = ET.fromstring(raw)
        suites = [root] if root.tag == 'testsuite' else list(root) if root.tag == 'testsuites' else []
        if not suites or any(s.tag != 'testsuite' for s in suites):
            return None
        tests = failures = errors = skipped = 0
        for suite in suites:
            counts = [int(suite.attrib[k]) for k in ('tests', 'failures', 'errors', 'skipped')]
            if any(n < 0 or n > 10000 for n in counts) or sum(counts[1:]) > counts[0]:
                return None
            tests += counts[0]
            failures += counts[1]
            errors += counts[2]
            skipped += counts[3]
        if not 0 < tests <= 10000:
            return None
        return {
            'tests_collected': tests,
            'tests_passed': tests - failures - errors - skipped,
            'tests_failed': failures + errors,
            'tests_skipped': skipped,
            'result_sha256': sha(raw),
        }
    except (OSError, ValueError, KeyError, ET.ParseError):
        return None


def run(manifest: dict, worktree: Path, *, image: str = 'agentic-company-qa-python:local',
        timeout: int = 40, capture_counts: bool = False, require_gvisor: bool = False) -> dict:
    start = time.monotonic()
    basic = {'schema_version': 1, 'execution_id': manifest.get('execution_id') if isinstance(manifest, dict) else None,
             'recipe': 'pytest', 'functional_tests': 'not_run', 'release_ready': False}
    with tempfile.TemporaryDirectory(prefix='agentic-company-qa-') as base:
        stage = Path(base) / 'source'
        stage.mkdir(mode=0o755)
        result_file = Path(base) / 'results.xml' if capture_counts else None
        if result_file is not None:
            # The temporary parent is private on the host. Only this file is
            # writable by the unprivileged process inside the container.
            result_file.touch(exist_ok=False)
            result_file.chmod(0o666)
        try:
            snapshot_hash = snapshot(worktree, manifest, stage)
        except (SandboxInputError, OSError, TypeError) as exc:
            return {**basic, 'status': 'blocked', 'error_code': str(exc) if isinstance(exc, SandboxInputError) else 'SNAPSHOT_UNAVAILABLE'}
        basic['snapshot_sha256'] = snapshot_hash
        image_id = None
        try:
            found = subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', image],
                                   stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=8, check=False)
            if found.returncode == 0 and found.stdout.strip().startswith('sha256:'):
                image_id = found.stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            pass
        if not image_id:
            return {**basic, 'status': 'blocked', 'error_code': 'SANDBOX_IMAGE_UNAVAILABLE'}
        basic['sandbox_image_id'] = image_id
        name = 'agentic-company-qa-' + uuid.uuid4().hex[:16]
        cmd = docker_command(name, image_id, stage, result_file, require_gvisor=require_gvisor)
        try:
            outcome = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, timeout=timeout, check=False)
            if require_gvisor and outcome.returncode == 125:
                return {**basic, 'status': 'blocked', 'error_code': 'GVISOR_ISOLATION_UNAVAILABLE'}
            if result_file is not None:
                counts = parse_junit_receipt(result_file)
                if counts is None:
                    return {**basic, 'status': 'blocked', 'error_code': 'QA_TEST_COUNTS_NOT_VERIFIED'}
                report = {**basic, **counts, 'exit_code': outcome.returncode,
                          'elapsed_ms': int((time.monotonic() - start) * 1000)}
                if (outcome.returncode == 0 and counts['tests_passed'] == counts['tests_collected']
                        and counts['tests_failed'] == 0 and counts['tests_skipped'] == 0):
                    return {**report, 'status': 'passed', 'functional_tests': 'passed'}
                if outcome.returncode == 1 and counts['tests_failed'] > 0:
                    return {**report, 'status': 'failed', 'functional_tests': 'failed'}
                return {**report, 'status': 'blocked', 'functional_tests': 'not_run',
                        'error_code': 'QA_TESTS_OR_HARNESS_INCOMPLETE'}
            if outcome.returncode == 0:
                return {**basic, 'functional_tests': 'passed', 'status': 'passed',
                        'exit_code': 0, 'elapsed_ms': int((time.monotonic() - start) * 1000)}
            return {**basic, 'functional_tests': 'failed' if outcome.returncode == 1 else 'not_run',
                    'status': 'failed' if outcome.returncode == 1 else 'blocked',
                    'error_code': 'TEST_FAILURE' if outcome.returncode == 1 else 'SANDBOX_OR_COLLECTION_FAILURE',
                    'exit_code': outcome.returncode}
        except (subprocess.TimeoutExpired, OSError):
            try:
                subprocess.run(['docker', 'rm', '-f', name], stdin=subprocess.DEVNULL,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10, check=False)
            except (subprocess.TimeoutExpired, OSError):
                pass
            return {**basic, 'status': 'blocked', 'error_code': 'SANDBOX_TIMEOUT_OR_UNAVAILABLE'}


def main():
    parser = argparse.ArgumentParser(description='Local operator-driven offline Python QA (no DB or model credentials)')
    parser.add_argument('--worktree', type=Path, required=True)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--image', default='agentic-company-qa-python:local')
    parser.add_argument('--require-gvisor', action='store_true', help='Require the operator-managed runsc runtime')
    args = parser.parse_args()
    if args.image != 'agentic-company-qa-python:local':
        parser.error('Only the administrator-approved local image is permitted')
    result = run(json.loads(args.manifest.read_text()), args.worktree, image=args.image,
                 require_gvisor=args.require_gvisor)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(f"Sandbox QA: {result['status']} ({result.get('error_code', 'test exit 0')})")
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
