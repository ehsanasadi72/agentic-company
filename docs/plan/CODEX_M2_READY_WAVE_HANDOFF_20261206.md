# M2 bounded ready-wave admission — PR #113

Source baseline: `c43fbe321d9cb126eba2954fce0b882a184301fa`. Source commits: `7824dae3dd1c43c8944bfe55d59f83ea57a59651` (API/dispatcher), `eb116a1a4617626a385a08966fd63991190ae338` (restricted metadata grants). [PR #113](https://github.com/ehsanasadi72/agentic-company/pull/113).

## Implementation and authority

DEL-04 / A-07 advance the existing advisory dispatcher, not a second scheduler or a replacement DAG. The API accepts an explicitly confirmed one- or two-Task wave, exact current approved Mission plan and contract, unique Task IDs, exact pending versions and bounded owner/specialist capabilities. All durable per-Task intents are inserted in one transaction or none are inserted. An entirely matching repeated request returns the existing intents without another attempt. Mixed existing/new intents or changed scopes fail closed. Wave admission counts queued and unsettled dispatched intents against the same two-slot Mission ceiling; unknown or missing linked Runs retain their slots. The original single-intent endpoint remains supported. The worker retains the actual active cap for all paths.

The current durable advisory dispatch intent has no OIDC actor lease. The new wave API therefore supports the Local operator only, with no Project links, and requires an approved contract. Typed document and functional QA prerequisites remain blocked on the actorless dispatcher. A new Project link or archived Workspace blocks the queued claim. No new provider spend authority, Task completion, functional QA, release or arbitrary execution is introduced. There is no automatic admission of successor Tasks and no UI change in this slice.

PostgreSQL retains the existing graph and dispatch row locks; SQLite obtains a writer lock before claim selection and fails closed on a busy snapshot. The API reuses the Workspace write fence. The dispatcher may SELECT only the three existing scope-identity columns from each Project link table; the startup role guard denies table-level SELECT, remaining columns and mutation. No schema migration is necessary. **Before running the matching restricted dispatcher, apply the current `scripts/db_role_grants.sql` through the established deployment provisioning procedure.** No database privileges were applied in this development pass.

## API contract

POST `/api/workspaces/{wid}/missions/{mid}/tasks/dispatch-wave`, Workspace edit policy and Local-only application check. Request fields:

- `confirm: true`
- `expected_plan_sha256`, `expected_contract_revision`, `expected_contract_sha256`
- `tasks`: one or two objects, each with `task_id`, `expected_version`, `owner_capabilities`, `specialist_capabilities`

Use current Task inventory values; do not infer missing contract pins. Response mode is advisory, with `replayed` and the existing per-Task dispatch views sorted by Task ID. No provider or Worker call occurs in this API transaction.

## Codex validation

Integrate the latest develop, including parallel changes; preserve existing evidence. Add focused regressions for atomic all-or-none admission, one and two independent Tasks, missing/stale plan/contract/version, duplicate Task IDs, changed payload, exact replay before and after claim, mixed replay, foreign workspace/mission, archived workspace, changed Project links, typed or unreviewed prerequisites, no capable Agent, concurrent admissions and claims, two-slot ceiling with unknown outcomes, rollback/restart and existing single-intent compatibility. Run file-backed SQLite with separate sessions and real restricted PostgreSQL, route registry and role assertions. Verify role startup after provisioning, denial of full Project table reads/writes and no document access; check API route permissions and OIDC denial. Verify actual provider-budget admission remains downstream and report any defects. No paid provider calls or production operations. Record exact source SHA, actual results and required gates in the canonical ledgers.

This is partial implementation of DEL-04/A-07, not a completed native ready-wave scheduler. Prerequisite acceptance, full actor-bound native admission, typed inputs, automatic successor admission, exclusive resource locks and recovery remain open. No tests, builds, deployments, new acceptance or changed coverage counts by the development owner.
