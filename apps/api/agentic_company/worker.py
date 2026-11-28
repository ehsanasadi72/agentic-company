"""Single-worker durable checkout queue. Run separately from the API process.

Production replacement can use a distributed job queue; for Slice 1 a single
isolated worker with PostgreSQL-persisted jobs is sufficient and testable.
"""

import fcntl
import json
import logging
import os
from agentic_company.secrets import database_url as resolve_database_url
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select, update

from agentic_company.db import GitWorktreeRow, RepositoryCheckoutRow, RepositorySourceRow, make_session_factory
from agentic_company.git_workspace import WorkspaceGitError, prepare_checkout, prepare_worktree
from agentic_company.workspace_ops import MAX_MANUAL_ATTEMPTS

LOG = logging.getLogger("agentic_company.worker")


@contextmanager
def exclusive_worker_lock(root: Path):
    """Fail closed if another worker controls the same persistent workspaces.

    This local-development implementation has no distributed leader election;
    file locking prevents a second worker from reclaiming live jobs.
    """
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock_path = root / ".worker.lock"
    descriptor = os.open(lock_path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    acquired = False
    try:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            acquired = True
        except BlockingIOError as exc:
            raise RuntimeError("An Agentic Company Git worker already owns this workspace root") from exc
        yield
    finally:
        if acquired:
            fcntl.flock(descriptor, fcntl.LOCK_UN)
        os.close(descriptor)


def now():
    return datetime.now(timezone.utc)


class GitWorker:
    def __init__(self, database_url: str, workspace_root: Path):
        self.engine, self.factory = make_session_factory(database_url, expected_role=os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"))
        self.root = workspace_root

    def recover_interrupted(self):
        """A single worker is mandatory. Restarted jobs clean their generated paths."""
        with self.factory.begin() as session:
            for klass in (RepositoryCheckoutRow, GitWorktreeRow):
                session.execute(update(klass).where(klass.state == "running", klass.attempts >= MAX_MANUAL_ATTEMPTS)
                                .values(state="failed", error_code="RESTART_LIMIT", updated_at=now()))
                session.execute(update(klass).where(klass.state == "running", klass.attempts < MAX_MANUAL_ATTEMPTS)
                                .values(state="queued", updated_at=now()))

    def _claim(self, klass):
        with self.factory.begin() as session:
            id = session.scalar(select(klass.id).where(klass.state == "queued").order_by(klass.created_at).limit(1))
            if not id:
                return None
            result = session.execute(update(klass).where(klass.id == id, klass.state == "queued")
                                     .values(state="running", attempts=klass.attempts + 1, updated_at=now()))
            return id if result.rowcount == 1 else None

    def _finish(self, klass, id: str, *, state: str, error: str | None = None,
                revision: str | None = None, stack: dict | None = None, branch: str | None = None):
        with self.factory.begin() as session:
            row = session.get(klass, id)
            if row is None or row.state != "running":
                return
            row.state = state
            row.error_code = error
            row.updated_at = now()
            if revision:
                row.revision_sha = revision
            if stack is not None and hasattr(row, "stack_json"):
                row.stack_json = json.dumps(stack, sort_keys=True)
            if branch and hasattr(row, "branch"):
                row.branch = branch

    def _do_checkout(self, id: str):
        with self.factory() as session:
            row = session.get(RepositoryCheckoutRow, id)
            source = session.get(RepositorySourceRow, row.source_id) if row else None
            if not row or not source:
                self._finish(RepositoryCheckoutRow, id, state="failed", error="SOURCE_NOT_FOUND")
                return
            workspace_id, source_id, url, profile = row.workspace_id, row.source_id, source.url, row.credential_profile
        try:
            sha, stack = prepare_checkout(url, self.root, workspace_id, source_id, profile)
            self._finish(RepositoryCheckoutRow, id, state="ready", revision=sha, stack=stack)
        except WorkspaceGitError as exc:
            self._finish(RepositoryCheckoutRow, id, state="failed", error=exc.code)
        except Exception:
            LOG.error("Checkout worker failed for job %s (details withheld)", id)
            self._finish(RepositoryCheckoutRow, id, state="failed", error="INTERNAL_ERROR")

    def _do_worktree(self, id: str):
        with self.factory() as session:
            row = session.get(GitWorktreeRow, id)
            checkout = session.get(RepositoryCheckoutRow, row.checkout_id) if row else None
            if not row or not checkout or checkout.state != "ready":
                self._finish(GitWorktreeRow, id, state="failed", error="CHECKOUT_NOT_READY")
                return
            wid, sid, tid = row.workspace_id, checkout.source_id, row.id
        try:
            branch, sha = prepare_worktree(self.root, wid, sid, tid)
            self._finish(GitWorktreeRow, id, state="ready", revision=sha, branch=branch)
        except WorkspaceGitError as exc:
            self._finish(GitWorktreeRow, id, state="failed", error=exc.code)
        except Exception:
            LOG.error("Worktree worker failed for job %s (details withheld)", id)
            self._finish(GitWorktreeRow, id, state="failed", error="INTERNAL_ERROR")

    def run_once(self) -> bool:
        id = self._claim(RepositoryCheckoutRow)
        if id:
            self._do_checkout(id)
            return True
        id = self._claim(GitWorktreeRow)
        if id:
            self._do_worktree(id)
            return True
        return False

    def serve(self):
        with exclusive_worker_lock(self.root):
            self.recover_interrupted()
            LOG.info("Agentic Company Git worker started (single worker; no repository code execution)")
            while True:
                if not self.run_once():
                    time.sleep(1)


from agentic_company.worker_observation import observed_worker


@observed_worker('git', None)
def main():
    logging.basicConfig(level=logging.INFO)
    os.umask(0o077)
    db = resolve_database_url()
    root = Path(os.environ.get("AGENTIC_COMPANY_WORKSPACE_ROOT", "/var/lib/agentic_company"))
    GitWorker(db, root).serve()


if __name__ == "__main__":
    main()
