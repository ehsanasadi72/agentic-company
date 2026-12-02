# P0 validation handoff for Codex

## Target revisions

- Integration head when this packet was authored: `develop` at `fc77b6e0701c723064ac575074f70ba7654934dd`.
- Product-code checkpoint: `a51dd48d1fe371361c3c6c5078c96f36bdf9cab4`.
- This handoff change is documentation-only. Run validation against the exact `develop` HEAD after this handoff PR is merged; its product-code tree is the same as the `a51dd48` checkpoint.
- `main` remains the published release line and was not changed.

Do not use the older CI revision below as current acceptance evidence.

## P0 ledger snapshot

The P0-priority subset contains 52 cards:

| Status | Count |
| --- | ---: |
| Accepted | 8 |
| In progress | 12 |
| Not started | 32 |

The 12 in-progress cards have implementation/source work recorded as complete or mapped in their notes; their required acceptance evidence is still pending. Of the 32 not-started cards, 31 are blocked by explicit dependencies. The only dependency-ready not-started P0 card is **QA-02**, which is Codex-owned PostgreSQL/process-role test work. Do not mark implementation cards accepted because source code is present or because unrelated checks pass.

## Existing CI evidence — not current acceptance

GitHub Actions run [46898613622](https://github.com/ehsanasadi72/agentic-company/actions/runs/46898613622) ran on `98e54e38a90e14b52aa7c98e1bb8c2493a6f3eed`, before PR #48 and PR #50. It is diagnostic evidence only and does not validate the current code checkpoint.

| Job | Result | Detail |
| --- | --- | --- |
| API and script tests | Failed | 994 passed, 61 failed, 177 skipped |
| Web tests and build | Failed | 138 passed, 1 failed; build step did not run after the test failure |
| Production React browser fixture | Failed | Production frontend build passed; read-only capture failed at one stale component-sheet count assertion |
| Clean Local installation | Passed | Install, synthetic seed, private DB role copy and cleanup passed |
| Documentation | Passed | Documentation workflow succeeded |

### Known failures and corresponding implementation fixes

1. **SQLite migration 0104 / API tests**

   Most API failures shared `sqlite3.OperationalError: error in view mission_plan_model_outcomes: no such table: main.model_runs` while Alembic renamed `_alembic_tmp_model_runs`. Migration 0080 creates the view; migration 0104 rebuilds its referenced table.

   PR #50 now captures the exact SQLite view SQL, drops the view before the `model_runs` batch rebuild, and restores it on both upgrade and downgrade. PostgreSQL keeps its direct ALTER path. The Company Constitution missing-root error also now includes the expected explicit parent allow-set wording.

   **Codex must verify:** empty and populated SQLite upgrade, downgrade with and without recorded policy data, view restoration and queryability, full API suite, and PostgreSQL migration/role behavior. Do not infer success from the source patch.

2. **Private Assistant draft invalidation / Web tests**

   The failing test was `apps/web/tests/assistant-thread-drafts.test.mjs:14`: changing Workspace, identity or session left one old private draft in the map.

   PR #48 includes the authenticated `readContextVersion()` in the draft scope. Session/read-context invalidation clears private draft text, attachments and pending request metadata; same-identity permission refreshes preserve drafts.

   **Codex must verify:** the draft lifecycle test, the complete Web suite and production build. Do not change the test expectation to hide a production failure.

3. **Component-sheet Browser fixture**

   `scripts/smoke_workspace_recovery_browser.py:404` expected `.ux-sheet-swatches > div` to contain 13 elements; the current component sheet rendered 30. The production frontend build passed, but browser capture failed on this assertion.

   This is a stale test-source expectation after the component sheet expanded to the full semantic token set. Update the fixture to assert the current token contract (prefer deriving the expected count from the declared token set rather than hard-coding a fragile count), then rerun the browser fixture and inspect the captured screen.

## Required Codex work

1. Run the existing API/unit/script checks on the exact current `develop` head.
2. Validate migration 0104 on SQLite upgrade and downgrade, including the preserved view and the data-loss guard; validate PostgreSQL behavior separately.
3. Run Web tests and the production build, including the PR #48 private-draft lifecycle.
4. Update the Browser fixture at `scripts/smoke_workspace_recovery_browser.py:404`, then run the production React browser capture and inspect the changed component-sheet screen.
5. Execute QA-02's PostgreSQL process-role gate according to its task specification.
6. Record exact source SHA/tree, command, executed/pass/fail/skip counts, environment, and artifacts in the existing typed evidence ledger. Update generated plan views after the canonical ledgers. A skipped or unrun required check is not PASS.

## Implementation-owner boundary

PR #48 and PR #50 are merged production-code corrections. The implementation owner did not modify test fixtures or run tests, builds, validators, browser checks, PostgreSQL checks or deployments. Codex owns those actions and evidence. The canonical statuses remain unchanged until qualifying evidence is recorded.
