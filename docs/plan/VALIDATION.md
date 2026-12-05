# Validation and evidence matrix

## Evidence classes

A **source inspection** proves what code declares. A **unit/integration fixture** proves behavior under controlled inputs. A **browser fixture** proves UI interaction against the specified intercepted/seeded records. A **real service check** proves the named deployment/worker/database boundary. A **live model/IdP check** proves the selected provider/configuration and workflow. A **human visual/usability review** assesses the interface and comprehension. Keep them separate in reports.

PASS requires the intended cases to execute. FAIL, PARTIAL, BLOCKED and NOT_RUN are distinct. Skips/xfails/deselection are reported with required-case identities; an all-skipped required test cannot pass. The QA-01 evaluators now consume a serial pytest receipt bound to one invocation, exact selectors and matching process/reported exit codes. Setup, call and teardown outcomes determine the result; missing, malformed or mismatched receipts cannot pass. `executed` counts selected tests that reached a call phase, while expected failures remain skipped evidence and collection skips are reported separately. An evaluator can exit zero after recording a truthful PARTIAL result, so consumers must inspect its structured verdict and required cases. Exact-source evaluators still require a clean committed checkout.

## Machine-checked completion receipts

`scripts/implementation_plan.py validate` validates evidence through its existing `validate_evidence` function. The [version 1 evidence schema](evidence-schema.json) is generated from the same structural contract in that script. The repository files `docs/fixtures/plan-evidence-valid-v1.json` and `docs/fixtures/plan-evidence-invalid-v1.json` are synthetic validator inputs, not project acceptance receipts. Do not copy their hashes, check results or identities into progress.

Each evidence record identifies `schema_version`, a unique `id`, `gate`, `status`, `evidence_class`, target `commit` and `source_tree`, tested source identity, source binding, environment, selected checks and outcome counts. Keep the existing `command` or `artifact` reference. The progress/task/card structure stays at schema version 1; this adds an explicit contract to the evidence objects inside each progress entry.

The classes that can complete each existing gate are:

| Gate | Qualifying class |
| --- | --- |
| `plan`, `docs`, `api-unit`, `web` | `unit_fixture` |
| `api-scope` | `unit_fixture` or `real_service` |
| `postgres`, `docker` | `real_service` |
| `browser` | `browser_fixture` |
| `live-model` | `live_model` |

`source` inspections and `human_review` observations remain separate supporting evidence where permitted. A source review cannot replace executed plan/documentation checks, and a human review cannot replace browser execution. A new human approval requirement is not introduced by this schema. When a human review is recorded, it must actually be human and identify the source/browser receipt reviewed. An agent's code review belongs in `source`; an automated image capture is not human acceptance.

For each required gate, the latest record in each qualifying class must pass on the completed task's exact `commit`. Appending a new failed or unrun required result prevents completion; earlier success cannot hide it. An explicitly failed source/human review for that gate also prevents completion until that review is superseded. Duplicate receipt IDs or contradictory check/artifact identities are rejected instead of being silently overwritten.

### Source identity and partial mirrors

| `source_binding.kind` | Required identity |
| --- | --- |
| `exact_commit` | A real checkout, with target and tested commit/tree equal. |
| `same_tree` | A real tested checkout whose tree equals the target tree. This accommodates a PR merge SHA distinct from the submitted head only when their trees really match. |
| `applicable_source` | An explicit reviewed reference and exact source/tested SHA-256 pairs for the files relevant to the selected checks. Every check's `source_paths` must be covered. This can document a partial mirror or the applicability of a check performed on a different source tree. |

For a partial mirror, set `environment.source_mode` to `partial_mirror` and both `tested_commit` and `tested_tree` to JSON `null`. The target `commit`/`source_tree` identify the verified repository revision; they do not claim that the local directory was a full Git checkout. Preserve exact commands and actual file-hash verification. A real checkout uses `source_mode: checkout` and actual tested commit/tree values, including when a scoped applicability review is needed.

The applicability reference must explain why the selected files cover the check's relevant implementation and configuration. Hashing only a test file does not establish that all code it exercised matched the target. The validator checks coverage of the declared paths and equal hashes; the independent reviewer must assess whether those declarations are complete. Historical receipts bind their historical source files, not the subsequently edited working copy.

### Check coverage and counts

`selected_checks` lists exact case IDs. `checks` contains one record per selected ID with `status`, boolean `executed`, and repository-relative `source_paths`. Parameterized tests use the actual parameter-case IDs. A command that ran 44 tests requires those observed case identities, not one invented case with a count of 44. Non-test commands such as a documentation build, catalog validation or a submitted-file whitespace scan each use a distinct named check.

Top-level `executed`, `failed`, `skipped` and `not_run` are nonnegative integer counts derived from those records. `executed` counts checks whose boolean is true; `failed` counts FAIL; `skipped` counts SKIPPED; `not_run` counts NOT_RUN/BLOCKED. A runtime skip may have executed part of a test and still remains SKIPPED. Setup/collection failures must not become successful body execution. Preserve their failure or unrun record rather than manufacturing a passed case.

PASS requires every selected check to be PASS and executed, with zero failures, skips and unrun checks. Mixed pass/skip or pass/unrun selections are PARTIAL. A selected check missing from the receipt, a duplicate ID with different outcomes, inconsistent counts or an all-skipped PASS is invalid. A zero exit code or a terminal summary is not a substitute for these outcomes.

For QA-01 pytest receipts, map each actual `execution.tests` item to its canonical node ID and phase-derived outcome; a call-phase report determines its `executed` boolean. Carry collection failures/skips and missing/deselected required selections as explicit failed/skipped/unrun checks. Do not discard them when building a progress receipt. Keep the original invocation-bound report available through a sanitized reference. This metadata conversion does not change fixture evidence into a real service or live model check.

### Browser, service and live context

A `browser_fixture` record includes its ordinary internal `route` and `entry_route`, synthetic `fixture_id`, current `role`, explicit `theme`, viewport width/height/device scale and `mode` (`intercepted` or `seeded`). Its fixture and role must match the environment. Record a separate receipt for a different capture context rather than relabelling an existing screenshot. The selected cases must be covered by attached screenshot/report references, with at least one screenshot.

Typed `artifacts` identify a safe public `reference`, content `sha256`, the target/tested source identities, `source_binding_sha256` and associated `check_ids`. Compute the binding digest with `implementation_plan.source_binding_hash(record['source_binding'])`. A screenshot also repeats the exact browser context. A screenshot from another commit, fixture, role, route, theme or viewport cannot satisfy this receipt. Prototype or generated design imagery is not production-route browser evidence.

A `real_service` record declares the actual service kind/instance, configuration hash, `transport: real_service`, role context and actual environment roles. PostgreSQL requires a schema revision and `restricted_database_roles`; Docker requires actual image digests. Real IdP evidence uses secured roles. A mocked subprocess or SQLite fixture cannot be relabelled as one of these service checks.

A `live_model` record declares `kind: native_inference`, `transport: live_provider`, actual provider/model configuration identity, native run IDs, receipt hash and actual role context. Selected cases still have to demonstrate the behavior claimed by the card; a connectivity probe is not an end-to-end native delivery journey. Synthetic scenario data is suitable for live checks, but a fake provider transport is not live evidence.

Public references are repository-relative sanitized artifacts or supported immutable GitHub source/run references. Absolute/private paths, hidden local evidence directories, mutable branch source links, credential-bearing URLs and signed query URLs are rejected. Keep private reports and secrets outside the public record; publish a sanitized report/hash or a suitable public run reference.

The validator checks structure and internal consistency. It does not fetch screenshots, authenticate a reviewer, verify remote bytes, execute the named command or establish that a claimed service was real. Retained receipts, verified source/artifact hashes and independent inspection remain necessary; valid JSON alone is not acceptance.

### Migrating existing completion records

Only the coordinator updates `progress.json`. For an existing truthful receipt, retain its historical commit, command, counts and limitations, then add the actual source binding, environment and observed check IDs. Use available historical source blobs and recorded outcomes; do not assign the current file hash to an old execution. Record local mirror provenance with null tested checkout identity. If the needed evidence cannot be recovered, keep the gate unverified and rerun it when the environment permits. Adding metadata must not invent a test, provider call, screenshot or human review.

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

The independent CI job starts a new loopback Docker database, applies the packaged migrations and all thirteen role grants, and runs the complete role suite. To repeat it locally, use a local Docker context and the project's Python environment.

```bash
.venv/bin/python scripts/ci_postgres_roles.py --report .local/postgres-roles.json
```

The runner removes its own container and anonymous volume on exit. Its sanitized report records the exact source, installed schema, role names and case outcomes. A skip or different case count fails the job.

To use a separately provisioned disposable database, run the underlying suite directly.

```bash
PYTHONPATH=apps/api .venv/bin/python -m pytest -q apps/api/tests/test_db_roles_postgres.py
```

Provision an isolated migrated PostgreSQL fixture using existing role tooling. The suite expects `AGENTIC_COMPANY_TEST_DB_<ROLE>_URL` for API, MODEL, EXECUTOR, GIT, QA, SNAPSHOT, DISPATCHER, TASK_COORDINATOR, TASK_DELIVERY, INTERACTIONS, PLANNER, ADVISORY and PATCH_MODEL. Supply distinct restricted credentials privately; do not print connection strings. Missing URLs cause conditional skips, not proof of role isolation. SQLite tests do not substitute for PostgreSQL grants, checkpoint schemas or lock behavior.

## PostgreSQL work-summary snapshot check

The API-02 summary uses one REPEATABLE READ snapshot for its filtered first page and derived counts. Codex can validate the PostgreSQL 17 behavior against a disposable database with:

```bash
AGENTIC_COMPANY_TEST_DB_URL='postgresql+psycopg://...' \
  python -m pytest -q apps/api/tests/test_workspace_work_summary_postgres.py
```

The test changes a task concurrently after the first read and proves the summary session continues to see the same state while a fresh session sees the committed transition. This PostgreSQL check is intentionally not wired into the CI workflow; the user delegates its execution to Codex. A SQLite pass is not evidence for PostgreSQL snapshot semantics.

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

`bash scripts/verify_candidate.sh --unit` now runs API tests, script tests, web tests and the production web build, stopping at the first command failure. Its completion message does not promote pytest skips into acceptance. `--compose` continues with the existing disposable stack checks. Run with the prepared Python environment and inspect actual selected outcomes before recording gate evidence.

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
