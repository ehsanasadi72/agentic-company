# Reproducing the execution receipts

Use a separate checkout for each source SHA in the report. The integration checkout and the PR merge preview have different trees. Preserve the existing acceptance ledgers when preparing a test workspace.

The native API fixtures use Python 3.12 and the development dependencies in `apps/api/pyproject.toml`. Copy the matching M2 test fixtures from this evidence directory into the candidate's `apps/api/tests/` to reproduce the case selectors in the JSON receipts. The milestone fixtures can instead be selected by absolute path with `-o 'pythonpath=apps/api apps/api/tests'` in the integrated checkout. SHA-256 digests in the receipt inventory bind any test file added to the checkout. All provider responses are deterministic fixture values.

For SQLite run the recorded pytest command with `PYTHONPATH=apps/api` and the test database URL variables unset. Pytest uses one worker. Tests exercising contention use their own two callers or a transaction hook. Each JSON group records the real pytest exit code independently of the collection harness.

For PostgreSQL use the disposable database lifecycle in `scripts/ci_postgres_roles.py`. Use the digest from `compose.yml`, publish only to an ephemeral loopback port and run Alembic upgrade to head. Run the existing checkpoint and role provisioners. Pass the distinct restricted role URLs through `AGENTIC_COMPANY_TEST_DB_<ROLE>_URL` to the corresponding pytest process. The model recovery group requires its own empty queue and `AGENTIC_COMPANY_TEST_NATIVE_RECOVERY_DB_API_URL` and `AGENTIC_COMPANY_TEST_NATIVE_RECOVERY_DB_MODEL_URL`. The 0118-to-0119 migration test uses a separate empty schema and a disposable owner for DDL. Keep connection strings, keys and raw provider payloads out of publication.

## Execution limits

The local invocations shared one exclusive lock, used one logical CPU and ran at nice 15 in a user service with a 50% CPU quota, 1100 MiB memory high-water mark, 1600 MiB hard memory limit and zero swap allowance. The wrapper suspended its test process group between 160 ms bursts and waited whenever host available memory fell below 5 GiB. Each separate PostgreSQL container had a 0.35 CPU limit, 256 MiB memory limit and zero extra swap. Hosted GitHub jobs used the repository workflow's own runner settings.

## Initial setup diagnostics

The initial offline dependency command hit the read-only uv cache lock. The scoped retry used the existing offline cache to prepare `/tmp/m2-112-venv`. The candidate used a read-only network fetch after the sandbox resolver denied GitHub lookup. A direct Docker image check initially lacked socket access. The scoped retry confirmed the pinned image and all subsequent test databases used newly generated credentials. These setup errors are separate from test failures.

