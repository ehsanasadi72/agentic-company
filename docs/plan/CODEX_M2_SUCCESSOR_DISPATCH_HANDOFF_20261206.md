# M2 — Reviewed successor dispatch and withdrawal

Source baseline: `a221f2e8b33d71bd89ed8f66eada140bcf5b3ac9`. Source commits: `a9d33085f9f2f37f917de36d9b64aee011cdaef9` and `61b3bbc8d7c0af18ffe433ebfdbcfe17164880a4`. This extends the explicit advisory wave from PR #113 (DEL-04 / A-07).

## Changelog and scope

- Add explicit, atomic Local-only admission of one to eight selected, exact materialized advisory Tasks from the current approved plan and contract. The existing per-Task durable dispatch record is reused with state `planned`. An unreviewed valid prerequisite waits without starting its successor or occupying an active slot.
- The worker selects claimable intents without head-of-line blocking by unfinished predecessors. SQL selection is only a prefilter: current approved plan, materialized edge set, version, contract, Workspace/Project scope, capabilities and exact advisory evidence are rechecked under the existing claim/graph locks. Cancelled or changed prerequisites and unsupported evidence are not treated as ready.
- Preserve the existing two-active-dispatch-per-Mission ceiling, unknown outcomes retaining slots, deterministic consultation request keys, atomic Task/consultation/intent transition and existing immediate dispatch/ready wave endpoints. The deferred admission cap counts queued/planned plus active work. No unselected Tasks are spawned, no arbitrary retries or new authority.
- Add a scoped, exact-generation Local cancellation endpoint for an unclaimed planned intent. It records a terminal cancelled intent without changing Task completion or sending/cancelling a provider request. Exact cancellation replay returns the same row; stale identity or claimed intent conflicts.
- Explicitly pass the security profile to the dispatcher in supported Compose configurations. A planned Local intent is blocked in OIDC mode. Missing mode defaults conservatively to OIDC for planned execution; legacy queued dispatch behavior remains separate.

This is an advisory scheduling slice, not native execution or typed document/functional-QA dispatch. No UI change, migration, new database privilege or automatic provider budget consent. The plan gate remains restricted to explicit typed DAG entries with advisory edges, not legacy free-form steps. A waiting intent may need human reconciliation if its plan becomes obsolete; cancellation remains explicit. The new state is stored in the existing string column. The existing source and role metadata boundaries from PR #113 apply.

## API

- POST `/api/workspaces/{wid}/missions/{mid}/tasks/dispatch-plan`: same exact plan/contract and Task payload as `dispatch-wave`, with one to eight unique explicitly selected Tasks.
- POST `/api/workspaces/{wid}/missions/{mid}/tasks/{tid}/dispatch/cancel`: `confirm: true`, `expected_version` (the dispatch intent version), `expected_contract_revision` and `expected_contract_sha256`.
- GET the existing per-Task `dispatch` endpoint for current status. Exact per-Task scope replay, including cancelled/settled intents, never creates a new intent. Mixed old and new intents conflict. No batch ID or new attempt after cancellation.

## Codex validation

Use the actual integrated develop revision, preserving parallel evidence from PRs #112/#116/#117. Validate this slice and PR #113 together, with actual SQLite file-backed independent sessions and restricted PostgreSQL. Cases:
1. Admit a three-node DAG with two independent Tasks and a dependent synthesis; persist exactly the selected intents; run two independent claims, wait until each required advisory proof is independently reviewed, then admit exactly one successor. A waiting older intent must not block other ready work. A lost/restarted worker cannot create another consultation or attempt.
2. Reject a changed/missing/extra edge, stale plan/contract/Task version, changed materialized Task, wrong Workspace/Mission, Project link on either Task, revoked or changed advisory proof, cancelled prerequisite, typed evidence, disabled owner/specialist, archived Workspace and disallowed Mission state. No automatic dispatch when proof is invalid or unknown.
3. Exercise all-or-none admission, duplicate and concurrent request, exact replay, cap eight planned/two active, unknown active slot retention, existing single dispatch and ready-wave compatibility, cancellation vs claim race, exact cancellation replay, and denial of cancellation of an active run.
4. Check the real route authorization matrix; Local-only API and planned worker execution; verify effective Compose Local/OIDC/server settings and restricted role startup. Exercise profile change before claim. No new permission to read document contents or issue a provider call is inferred.
5. Execute applicable api-unit, api-scope, postgres, migration/role and integration gates. Record actual cases, source SHA/tree, results, commands and artifacts. Do not equate this implementation with full DEL-04/A-07 acceptance.

No tests, builds, deployment, provider requests or acceptance were performed by the source owner. Canonical coverage and accepted counts do not change. PR #116 and PR #117 own parallel canonical ledger/README/CHANGELOG updates; reconcile this source change in the shared records without overwriting their evidence. Remaining full native Task admission, typed/OIDC dispatch, resource leases and recovery are open.
