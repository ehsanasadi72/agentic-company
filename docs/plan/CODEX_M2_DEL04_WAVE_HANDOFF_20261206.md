# M2 DEL-04 — reviewed advisory wave source slice

Baseline: `c43fbe321d9cb126eba2954fce0b882a184301fa`. Production development is independent of PR #112; do not combine its unvalidated source with this slice when measuring a single candidate.

## Delivered source

- Add `POST /api/workspaces/{wid}/missions/{mid}/tasks/dispatch-wave` with explicit confirmation, exact approved plan SHA-256, paired contract revision/digest, and one or two distinct reviewed Task IDs, versions, and bounded owner/specialist capabilities.
- One database transaction under the existing Mission graph lock stages the selected wave using the existing per-Task dispatch rows. Any stale or blocked member rolls back the entire new admission. Stable Task-ID ordering and the existing primary key prevent duplicate durable intents. An exact repeated request reads the same rows; it does not reserve a second Run. No queue, DB migration, tool, or model authority is introduced.
- Share admission logic with the existing individual dispatch endpoint, preserving current-plan/contract and exact replay checks. Reject replacing a human owner and reject an archived Workspace before new dispatch or worker claim.
- Share the two-active-dispatch ceiling and allowed Mission states at admission/claim. The existing worker retains the unknown-or-missing Run slot accounting, capability routing and per-Task CAS. The route has explicit edit RBAC and a typed web API client. A Local Work Task list control exposes server-derived candidate hints, explicit selection and capability review, pinned version/plan/contract identity, stale-selection denial and queue receipts; no automatic UI submission.
- New batch admission is deliberately Local and non-Project. Actorless dispatcher cannot reauthorize a stored OIDC issuer; never use the new path for secured tenants or scoped Projects. Existing downstream Project checks and individual consultation path are unchanged. No general native execution, automatic approval, or paid model send is added.

## Codex execution (NOT RUN)

1. Read the canonical DEL-04 and DEL-03 cards. Run existing single-dispatch tests unchanged, then add wave API-unit/API-scope tests: two independent Tasks, one Task, duplicate IDs, more than two Tasks, invalid/changed plan or contract, stale expected version, missing prerequisites, actorless typed prerequisite, human owner, archived Workspace, foreign Mission/Workspace, OIDC denial and Project denial.
2. Assert a mixed valid/invalid wave creates zero new rows, exact repeats reuse both rows before/after dispatch, conflicting repeats fail without writing, concurrent exact requests never create duplicate rows. Run on SQLite and real restricted PostgreSQL as applicable; PostgreSQL is the supported dispatcher.
3. Exercise two active slots, third waiting, unknown or missing linked Run holds its slot, settled slot permits the next intent; restart, worker contention, concurrent plan/Task/contract change, archived Workspace or human-owner transition blocks new work. Confirm no task completion, provider call or model spend during wave admission.
4. Typecheck/build the web client and validate route registry, API documentation, policy and plan gates. Record actual SHA, command, case counts, failures, skips, role and environment. Do not mark DEL-04 accepted from a partial scope or a fixture pass.

## Remaining source

Durable issuer-bound policy for secured and Project dispatch, revocation at provider send, automatic native Task admission, reviewed typed dependency dispatch, budget-aware selection, full Mission pause/resume integration and native wave controls for the still-unsupported secured profiles. The new batch boundary is not a 100% DEL-04 completion. No source owner test/build/validator/deploy executed; no acceptance count changed.

## Work UI source follow-up

Only the Local editable Mission Task list displays the reviewed advisory wave form. Candidate hints are derived by the API from the exact current graph, plan/contract, scope, attempt and existing intent; they are not authorization. Selecting a Task captures its current identity rather than silently updating an approved version. Permission/session invalidation clears selections and fences late receipts. Codex must exercise one/two selections, stale polling updates, disabled OIDC/no candidate states, exact submitted JSON, rollback on server rejection, network-unknown retry/readback, keyboard and narrow layouts, and verify that the displayed receipt does not imply completion. Browser execution remains pending.
