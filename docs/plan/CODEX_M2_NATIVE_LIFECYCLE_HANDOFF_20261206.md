# M2 native lifecycle and contract blocker repairs

Integration baseline: `331e5c7e9429df7e018af5bdd6eafafa86c9e314` (includes PR #122 and the source-only lineage verification from PR #112). Production commits:

- `65d58d2dca3a83009bbcffaa8dcec2b6579b8b6d`: stale document attachment and Mission contract approval.
- `d4f01f33222d576c0ea680406295941b2b5f8f1c`: first-start and continuation admission serialization.
- `13f39dfb7071b48f259dbea3ab031fb0c9e6f86b`: verified unclaimed pause and invalid continuation settlement.
- `d16bfc9057c878e672804da2684c35e804106c77`: apply the same proof guard to generic child cancellation and pre-send recovery.

## Source changes

| Issue / cards | Production repair |
| --- | --- |
| [#120](https://github.com/ehsanasadi72/agentic-company/issues/120), DEL-02 | Remove the local shadowing import of ProjectScopeError from the create-document handler. Preserve the intended HTTP 409 for stale Task versions and existing Project scope checks. No change to native attachment/review receipt authority. |
| [#124](https://github.com/ehsanasadi72/agentic-company/issues/124), A-03 | Retain the actual approved Mission returned by the plan validator. Approval acquires the current Workspace/reviewer, graph and Mission fences. Bind unstarted Tasks to the exact approved contract in the same transaction. Typed DAGs retain exact materialization. A legacy steps-only Mission may bind its existing bounded manual DAG when every current Task is explicitly mapped by reviewed contract coverage; validate scoped plan pins and acyclicity, do not silently replace human Task IDs. Reject started/dispatched, stale, invalid or incompletely covered non-materialized graphs. |
| [#121](https://github.com/ehsanasadi72/agentic-company/issues/121), RUN-02–RUN-06 | Serialize all initial and resumed native admission using the same Workspace budget fence as settlement. Re-read the scoped Turn after the lock, preserve exact replay, handle known request-key collisions and SQLite busy conflicts. Claim uses the same budget fence. |
| #121, RUN-06 | Accept the exact queued-to-paused generation with no dispatch protocol only if its matching reservation settled at zero, no usage or call fence exists, and no tool receipt exists. Revalidate exact lineage, current authority and existing checkpoint/capability digest rules. Preserve historical checkpoint format and the previously bounded continuation policy. |
| #121, RUN-05 / RUN-06 | Verify the continuation boundary before committing a worker claim. On a changed checkpoint or invalid continuation policy, roll back the claim. Only a still-queued child with matching linked Turn, unused call/receipt history and exact reserved budget can be withheld. Atomically settle zero, record cancelled Run state and the actual Turn blocker `RESUME_REVIEW_REQUIRED`, not a generic user cancellation. Apply the same proof fence to generic child cancellation. Unknown or contradictory histories are not released. |

The legacy steps-only binding is an explicit compatibility decision: the reviewed contract coverage is the human-selected inventory, not inferred plan expansion. No typed graph validation, authorization, independent review or budget guard is removed. No migration or additional restricted role privileges. Existing UI reads the persisted blocker. No redesign or release.

## Codex validation — execute against combined current develop

Preserve the draft test-source PR [#123](https://github.com/ehsanasadi72/agentic-company/pull/123) and its intentionally failing reproductions; update its base and rerun without weakening assertions. Use the actual merged tree and the existing file-backed SQLite and restricted PostgreSQL fixtures.

1. DEL-02: stale Task version returns 409 and no new output or artifact. Re-run the exact valid attach, read, independently reviewed return, concurrency, replay and Project/reviewer revocation cases.
2. A-03: approve a covered legacy manual Task contract and assert the unchanged Task ID, exact plan/contract pin and version/event. Exercise typed materialization, partial or foreign coverage, changed hash, cycles, started/dispatched tasks, replacement of an earlier approved contract, rollback, and independent reviewer authority. Validate real SQLite and PostgreSQL transactions.
3. RUN-02: repeat the simultaneous exact first-start requests on independent DB connections. Both responses must identify one Run or a controlled 409 must support exact replay. Verify one reservation and one linked Run; mismatched quote and scope conflict; no double provider call.
4. RUN-06: pause a queued Run before the first claim, verify no call/receipt and zero settlement, refresh the exact quote, admit one child and replay it, dispatch the child once. Deny a contradictory unclaimed history, unknown effects, another Turn/Workspace/Agent, changed Project/authority, expired grant or changed source. Cover USD and Codex-credit ledgers and preserve previously validated reduced-allowance behavior.
5. Invalid committed checkpoint: corrupt parent-call manifest, child digest or parent lineage in a disposable owner fixture. Real worker must not reach transport, must release only the verified child's untouched reservation, keep parent paused, return blocked with `RESUME_REVIEW_REQUIRED`, and persist the same reason for inspection. Repeated dispatch is not_claimed. A contradictory own reservation or evidence must fail closed instead of generic cancellation or provider retry.
6. Re-run the PR #119 shared-grant settlement race, existing pause/stop/cancel/concurrency checks and exact source evidence requirements. Record actual commands, SHA/tree, cases, passed/failed/skipped counts and restricted database role identity. Preserve the predecessor acceptance requirements.

The production owner performed source edits and static review only. No test execution, build, migration, CI trigger, deployment or new acceptance is claimed. Shared roadmap, README, CHANGELOG and evidence ledgers must be reconciled by Codex with the parallel acceptance PRs. Keep #120, #121 and #124 open until reproduced gates pass; do not mark RUN-02–RUN-06, DEL-02 or A-03 accepted solely because these defects have source fixes. Native delegated execution, full Task binding and remaining gates are separate implementation work.

## Lifecycle validation follow-up

The originally reported failure cases for #120, #121 and #124 passed on both databases. Native delegated admission and stale Task input binding still gate the RUN cards. Missing input-reference eligibility is a separate defect in issue #127. [Current test and acceptance evidence](../acceptance/native-lifecycle-20261206.md).
