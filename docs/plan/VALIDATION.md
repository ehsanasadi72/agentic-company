# Validation and evidence matrix

## Evidence classes

A **source inspection** proves what code declares. A **unit/integration fixture** proves behavior under controlled inputs. A **browser fixture** proves UI interaction against the specified intercepted/seeded records. A **real service check** proves the named deployment/worker/database boundary. A **live model/IdP check** proves the selected provider/configuration and workflow. A **human visual/usability review** assesses the interface and comprehension. Keep them separate in reports.

PASS requires the intended cases to execute. FAIL, PARTIAL, BLOCKED and NOT_RUN are distinct. Skips/xfails/deselection are reported with required-case identities; an all-skipped required test cannot pass. The QA-01 evaluators now consume a serial pytest receipt bound to one invocation, exact selectors and matching process/reported exit codes. Setup, call and teardown outcomes determine the result; missing, malformed or mismatched receipts cannot pass. `executed` counts selected tests that reached a call phase, while expected failures remain skipped evidence and collection skips are reported separately. An evaluator can exit zero after recording a truthful PARTIAL result, so consumers must inspect its structured verdict and required cases. Exact-source evaluators still require a clean committed checkout.

## Gate catalog

| ID | Required when | Minimum evidence |
| --- | --- | --- |
| `plan` | Task catalog/tooling changes | Validator, task DAG/reference checks, deterministic generated views and focused tooling tests |
| `docs` | Public docs/contracts change | Strict documentation build, public-language check, valid links and diff whitespace |
| `api-unit` | Domain/API/worker/script behavior changes | Selected existing/new regression cases with exact executed/pass/fail/skip counts |
| `api-scope` | New read/write/resource/projection | Scope, role, revision, revocation, duplicate/conflict and redaction cases appropriate to the boundary |
| `postgres` | Migrations, role grants, locks, accounting or concurrent workers | Disposable real PostgreSQL with current schema and actual restricted roles; no unexpected required skips |
| `docker` | Installation, isolated execution or recovery | Disposable named stacks/images; actual resource/receipt/restart/cleanup outcomes |
| `web` | Frontend behavior or tokens change | Existing frontend tests and production build; focused new behavior coverage |
| `browser` | User journey/composition changes | Ordinary route interaction, role, viewport, fixture/source identity, relevant failure states and visual review |
| `live-model` | Claiming native model/provider end-to-end support | Bounded configured inference run, real usage/result/output/review, plus timeout/unknown behavior where feasible |

A card's gates are the minimum relevant categories. The completion packet names the exact checks selected; a category name is not proof. Release integration adds cross-feature journeys and real IdP/host evidence that no isolated card can replace.

## Complete-checkout preparation

Use Python 3.12+ and the repository-recommended Node 24. Do not run a full build against a partial source mirror and call it a complete checkout.

```bash
make setup
make test-api
make test-scripts
make test-web
make check
python scripts/check_public_language.py
```

`make test` combines API, script and web test/build targets. `make check` checks diff whitespace, Python compilation and shell syntax; it does not prove product behavior. `make setup` creates `.venv`, installs API dev dependencies and runs the web dependency install. Use focused targets for each card; full integrated checks belong at a milestone or when a concrete shared risk requires them.

Examples of existing focused checks:

```bash
PYTHONPATH=apps/api .venv/bin/python -m pytest -q apps/api/tests/test_security.py apps/api/tests/test_migrations.py
PYTHONPATH=apps/api .venv/bin/python -m pytest -q apps/api/tests/test_model_budgets.py apps/api/tests/test_provider_egress.py
PYTHONPATH=apps/api .venv/bin/python -m pytest -q scripts/tests/test_deployment.py scripts/tests/test_smoke_private_server.py
PYTHONPATH=apps/api .venv/bin/python -m pytest -q scripts/tests/test_evaluate_platform.py scripts/tests/test_eval_harness.py
npm --prefix apps/web test
npm --prefix apps/web run build
```

Choose the relevant files; this list is not an instruction to run every suite for every edit. Recheck scripts' CLI/help at the execution revision before using environment-sensitive flags.

## Real PostgreSQL role gate

```bash
PYTHONPATH=apps/api .venv/bin/python -m pytest -q apps/api/tests/test_db_roles_postgres.py
```

Provision an isolated migrated PostgreSQL fixture using existing role tooling. The suite expects `AGENTIC_COMPANY_TEST_DB_<ROLE>_URL` for API, MODEL, EXECUTOR, GIT, QA, SNAPSHOT, DISPATCHER, TASK_COORDINATOR, TASK_DELIVERY, INTERACTIONS, PLANNER, ADVISORY and PATCH_MODEL. Supply distinct restricted credentials privately; do not print connection strings. Missing URLs cause conditional skips, not proof of role isolation. SQLite tests do not substitute for PostgreSQL grants, checkpoint schemas or lock behavior.

## Local keyless and disposable recovery

```bash
make local-init
make local-doctor
make local-up
make local-smoke
python3 scripts/demo_workspace.py
python3 scripts/demo_workspace.py --scenario software
make local-report
```

Seed repeatability is already checked by CI. The explicit Docker role-copy test uses `AGENTIC_COMPANY_TEST_DOCKER=1`; without the required fixture it is skipped. Some topology/HTTPS tests need Docker Compose/OpenSSL. Record these facts.

On a disposable local Docker host:

```bash
python scripts/smoke_private_server.py --confirm DISPOSABLE_LOCAL --isolated-roles --capacity
```

CI uses `DISPOSABLE_CI`. This existing harness creates two disposable stacks, checks synthetic access boundaries, interrupted file write/readback, restart, backup/restore, restored session invalidation and artifact bytes; optional capacity checks exercise alerts/recovery. It does not establish real IdP login, public TLS or live model acceptance. Never point it at an active user stack. Inspect retained stopped failure resources instead of deleting unrelated volumes.

`bash scripts/verify_candidate.sh --unit` and `--compose` are existing entry points. At the inspected baseline, `--unit` omits web unit tests; QA-01 fixes that gap. Run with the prepared Python environment. Do not call the old command a complete unit gate until the fix is present.

## Browser and visual gate

Replace `WORKSPACE_UUID` with an explicitly created Local synthetic workspace. Read the current suite and selected script before execution.

```bash
python scripts/ux1_acceptance_suite.py --base-url http://127.0.0.1:5173 --workspace-id WORKSPACE_UUID --with-build --with-performance --capture-review
```

The default Chrome path is `/usr/bin/google-chrome`; override with `--chrome` as needed. The suite restricts the target to loopback and intercepts mutation fixtures. It records provider and human visual acceptance as NOT_RUN. Selected `--only` cases are partial acceptance. A passing fixture suite must be followed by actual inspection of changed populated/failure screens, and by real service checks for changed authority/dispatch behavior.

Use the viewports and ordinary journeys in [UX specification](UX_SPEC.md). Check both themes for shared styling, keyboard, focus return, 200% zoom, long/mixed-direction content, role denial, no-results, stale data and unknown outcomes. Keep screenshots tied to commit/role/fixture/viewport. Do not mix prototype screenshots with production screenshots in a completion claim.

## Failure matrix for the native vertical slice

| Injection point | Expected invariant |
| --- | --- |
| Same request submitted twice | One durable accepted operation; changed payload under same identity conflicts |
| Worker dies before claim or after claim | Work remains recoverable under current lease/generation policy |
| Provider request may have been sent | Outcome becomes unknown; no blind resend or automatic reservation release |
| Tool result arrives after cancellation | Fenced recording; no new unauthorized downstream step |
| Output written before DB finalize | Reconcile existing bytes/hash; no fake duplicate revision |
| Grant/source/project access revoked mid-run | Future use stops; no cached private content leaks |
| Price or context changed after preflight | Stale confirmation rejected with a useful refresh path |
| Reviewer opens old revision | Decision binds to old revision or conflicts according to explicit API; never approves latest silently |
| Parent resumes with stale child output | Dependency proof revalidated before continuation |
| Schedule restart or duplicate webhook | One intended occurrence under idempotency policy |
| Budget/step/time limit reached | Recorded bounded stop with available evidence; no hidden fallback spending |
| Restore from backup | Source/schema/keys match; old sessions invalidated; scope/artifacts preserved |

Extend current fault tests only where new behavior creates an untested boundary. Do not construct dozens of tests that merely restate a CSS value or mirror an implementation branch.

## Live provider and deployment acceptance

Use a synthetic work scenario with a stated cost limit and supported configured model. Record actual model identity, configuration/pricing revision, selected context, usage/reservation, tool receipts, output revision and review. Never log credentials. A connectivity probe is not end-to-end agent acceptance. Any local inference compatibility claim also needs the actual supported tool/structured-output/context behavior exercised.

Real IdP acceptance covers login, callback/CSRF/session handling, role change, revocation, logout and cross-workspace access through the browser on the selected host. The identity precheck and synthetic signed sessions cover useful prerequisites but are not this test.

## Documentation and public evidence

```bash
python -m pip install -r requirements-docs.txt
python -m mkdocs build --strict
python scripts/review_bundle.py
```

The review bundle and exact-source evaluators have their own clean-checkout requirements. Keep installation data, secrets, private corpora and real prompts outside public artifacts. Public reports should identify checks, hashes, counts and redacted findings. No release-level PASS while required evidence remains NOT_RUN.
