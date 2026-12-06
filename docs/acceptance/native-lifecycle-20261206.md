# Native lifecycle repair validation

Validation followed [PR #112](https://github.com/ehsanasadi72/agentic-company/pull/112), [PR #125](https://github.com/ehsanasadi72/agentic-company/pull/125) and [PR #126](https://github.com/ehsanasadi72/agentic-company/pull/126). The integration base for the final test-source work is [33213da](https://github.com/ehsanasadi72/agentic-company/commit/33213dae5ce253d6067730d6b6fe2159bf1d1196). The historic evidence from [PRs #110 and #111](parallel-20261206.md) and [PR #122](native-gates-20261206.md) is preserved. [PR #123](https://github.com/ehsanasadi72/agentic-company/pull/123) retains the original regression commits and adds the passing verification on the corrected source.

## Exact checkpoints

| Source and suite | File-backed SQLite | Restricted PostgreSQL |
| --- | ---: | ---: |
| `331e5c7`, PR #112 lineage suites with pinned PR #117 fixtures | 36 passed, one deselected | 36 passed, one deselected |
| `331e5c7`, earlier no-call and checkpoint reason regressions from PR #123 | Two failed | See the earlier preserved PostgreSQL record |
| `db4ee36`, original lifecycle cases on PR #125 | 40 passed | 40 passed |
| `da5ba4d`, PR #126 plus exact replay and Knowledge tests | 50 passed | 49 passed, one SQLite-only fixture deselected |
| `12bbb78`, direct request-key and reservation generation fences, original repository replay fixture | Five passed | Five passed after correcting the copied fixture's import path. The earlier attempt recorded one collection error. |
| `c4c490a`, replay cleanup, repository replay/history and additional admission fences | 11 passed | 11 passed |
| `e654590`, import lifecycle and current-context gates | 19 passed | Nine passed, one rate-limit failure, one fixture rate-limit setup error, two deselected |
| `e654590`, restricted Workspace queue limits repeated in a fresh database | See the same-source SQLite suite | Two passed, with all request guards enabled |
| `dcc9215`, exact-source KNW-02 acceptance | 19 passed | Nine passed and four deselected in the lifecycle suite. Both capacity checks passed separately. |
| `dcc9215`, unchanged PR #117 lineage fixtures | 17 passed, one failed, one deselected | 17 passed, one failed, one deselected |
| `dcc9215`, lineage fixture updated to assert durable checkpoint withholding | One passed | One passed |
| `dcc9215`, parser limit assertion outside the guarded call | One passed | Covered by the earlier parser lifecycle suite |
| `db4ee36`, missing contract input acceptance assertion | One failed as reported in #127 | One failed as reported in #127 |

The [case inventory](assets/lifecycle-20261206/test-inventory.json) contains the full SHAs and trees, exact case names, counts and JUnit SHA-256 digests. Counts from different checkpoints describe separate test runs. The test-source commits differ from the production merge commits because they include the regression fixtures. `331e5c7` uses the named external fixture blobs from the two reviewed PR branches as recorded in the inventory.

The clean PostgreSQL databases used the repository's pinned PostgreSQL 17 image, Alembic head `0139_task_document_returns` and the checked-in role-provisioning SQL. The API, interaction worker and model worker used their own restricted logins. Fault injection for stored checkpoint evidence used a disposable schema-owner connection only when needed. Signed browser sessions used signed synthetic identity and stubbed identity transport. Provider responses were deterministic fixtures; no real inference or production service was used.

## Repaired issue boundaries

| Issue and scope | Observed outcome |
| --- | --- |
| [#120](https://github.com/ehsanasadi72/agentic-company/issues/120), stale Task attachment | A stale Task version returns 409 and the Task document list stays empty. Exact current attachment replay and shared bytes continue to work. |
| [#121](https://github.com/ehsanasadi72/agentic-company/issues/121), contended admission | Two simultaneous matching requests converge on one linked Run and one reservation. An exact repeated request returns that Run. Replay with a different price or capacity revision returns 409. Priced and unpriced direct preparation also converge on one Run and one reservation. |
| [#121](https://github.com/ehsanasadi72/agentic-company/issues/121), paused initial Run and invalid committed continuation | A proven-unsent initial pause admits one replayable child. The parent stays paused and the child reaches transport once. The normal worker withholds an invalid checkpoint, sends nothing, settles the verified unused child reservation, and exposes `RESUME_REVIEW_REQUIRED`. A contradictory generation retains the reservation through generic cancellation and explicit withholding. The paired USD and Codex-credit continuation suites verify remaining allowance. |
| [#124](https://github.com/ehsanasadi72/agentic-company/issues/124), covered legacy contract | Real contract draft, coverage and approval calls succeed. The existing Task retains its identifier and acquires the exact reviewed contract revision and digest. |
| [#127](https://github.com/ehsanasadi72/agentic-company/issues/127), declared contract input | A synthetic nonexistent artifact was accepted as a declared input. Both databases returned 201 at draft creation, 200 at coverage, and 200 at approval with one bound Task. See the [retained failing fixture](assets/lifecycle-20261206/test_contract_reference_eligibility.py). The production owner owns reference resolution. |

The unchanged PR #117 checkpoint fixture expected an exception from dispatch. The repaired dispatcher returns the durable blocked result. The revised assertion verifies no transport or copied output, child cancellation, the exact review blocker, no repeat claim and zero remaining reserved amount. Both original results are retained. [Fixture adjustment](assets/lifecycle-20261206/checkpoint-fixture-contract.patch).

PR #109's signed browser lifecycle attached an exact current specialist response using a distinct author. Self-review and another Workspace's reviewer were denied. An independent reviewer recorded the exact typed return, and demotion restored the parent's outstanding-child projection. A second reviewer provided an entirely new review and return generation. The parent remained active. This extends the earlier Local lifecycle and intercepted browser evidence using actual API persistence under each database.

The restricted PostgreSQL migration rehearsal used a signed workflow that produced two return generations. The exact populated downgrade refused, both receipt digests and the installed schema version remained intact, and all thirteen restricted role logins matched their expected immutable-return table privileges. This covers the 0139 history guard within QA-06. [Migration and role receipt](assets/lifecycle-20261206/document-history-postgres.json).

The repository UTC test records a single branch movement, exact replay and history timestamps, exact Agent and Skill entry pins, and the dependency lock. E-VER-05 remains gated by E-VER-03 and its wider acceptance record.

RUN-02 still requires native delegated admission under an exact reviewed authority ceiling. RUN-03 depends on RUN-02. RUN-04 and RUN-05 require native Task-version binding and acceptance of their predecessors before RUN-06 can close. The typed Task document delivery cards require native Task admission and their corresponding reviewed consumption and UI gates. A-03 remains open for #127. Existing FND-05 acceptance remains scoped to the owner-reviewed Work layout.

## Accepted Knowledge import lifecycle

KNW-02 passed its scoped API, authority and restricted database gates. Ordinary API jobs covered queued, processing, completed, failed and cancelled states. File type and input limits, owner and Workspace job/byte limits, parser rejection, failed replacement and a concurrent newer revision were exercised. An independent worker exited after an index write and again after commit. Reclaiming the expired lease produced exactly one revision, and the pre-restart claim could no longer publish. Revoked or cancelled owners could not finalize their previous work. Revoked/replaced source material disappeared from search and later model context. Malformed and oversized parser output used benign PDF fixtures. Child memory failure and timeout used simulated failures, alongside the normal exit checks.

The first restricted run reached the normal HTTP mutation quota during the late capacity scenarios. Those two cases passed on the same source with a fresh isolated database and the unchanged request guard. The original failure and setup error remain in the inventory. All KNW-02 acceptance gates were then repeated on `dcc9215` with the capacity checks provisioned separately.

## Reproduction

Run these commands from the corresponding exact test-source checkout with the API development dependencies installed.

```bash
PYTHONPATH=apps/api:scripts python -m pytest -q \
  apps/api/tests/test_native_continuations.py \
  apps/api/tests/test_native_work_policy.py \
  apps/api/tests/test_mission_contract_approval.py \
  apps/api/tests/test_task_document_returns.py \
  apps/api/tests/test_native_stop_boundaries.py \
  apps/api/tests/test_run_capabilities.py \
  apps/api/tests/test_knowledge_import_jobs.py

PYTHONPATH=apps/api:scripts python -m pytest -q \
  apps/api/tests/test_run_admission_fences.py \
  apps/api/tests/test_config_repository_replay.py \
  apps/api/tests/test_native_work_policy.py
```

For PostgreSQL, provision a fresh local instance using the image and scripted role fixtures in `scripts/ci_postgres_roles.py`. Use the migrated disposable database and set `AGENTIC_COMPANY_TEST_DB_API_URL`, `AGENTIC_COMPANY_TEST_DB_MODEL_URL` and `AGENTIC_COMPANY_TEST_DB_INTERACTIONS_URL` to the corresponding restricted URLs. The disposable owner URL supports only the stated mutation fixtures. Disable metadata bootstrap and exclude the SQLite-only `test_import_queue_publishes_once_and_drops_a_cancelled_claim` from the PostgreSQL invocation. The earlier replay fixture import failure was a runner setup error, resolved by including `apps/api/tests` on the Python import path.

The canonical ledgers retain prior evidence. Individual repair verification and accepted cards are tracked separately.
