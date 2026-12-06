# Codex validation — PR #109, native Task documents and typed returns

Source baseline: `fceed996f64184d9e4ba035a55cee7cd3ed26ef7` (PR #108). [PR #109](https://github.com/ehsanasadi72/agentic-company/pull/109) source checkpoint: `c5e14ed403063ea1c2b0884ceb6f9b19a2331d01`, tree `8a5325294443834d9cc3f52f6a21b6daab950ca4`. Integrate and validate the actual latest develop tree. Do not equate historical hosted CI or the source-only review with acceptance.

## Ownership and scope

Continue the existing lanes in [parallel assignment](CODEX_PARALLEL_20261206.md). The development owner added these M2 production paths. Codex owns test-source changes, validation, build, disposable migration and acceptance; coordinate concrete production defects against these reserved files before editing. Serialize shared schema, route, role and ledger updates. No production operation, release, broad permission expansion or live paid invocation without approval.

## Focused cases (not yet executed)

| Card | Required positive and negative checks |
| --- | --- |
| DEL-02 | Create an actual owner-owned settled native response from the assigned Agent after the exact Task start; preview and attach its exact SHA with Task version and explicit consent. Preserve legacy origin-linked and private output behavior. Reject wrong Agent, owner, workspace, Project, plan/contract, changed Task version, older attempt, cancelled/needs-changes, blocked or input-required response, unknown/unsettled reservation, missing context or changed tool/source receipt. Check direct artifact routes, exact history, idempotency and concurrent attachments. |
| DEL-03 | Current independently reviewed shared attachment satisfies only reviewed_document; current exact Task consultation satisfies only advisory; functional QA still needs trusted receipt and separate review. Reject stale or private document, rejected/revoked reviewer, altered bytes, wrong Project, wrong consultation link and changed approved dependency edges. Actorless dispatcher must remain blocked for typed evidence. |
| DEL-05 | Create accepted delegated child under current owner, Project, contract and depth. Attach current native final, independently accept shared exact document, explicitly record typed return from reviewer, read exact current receipt and confirm parent no longer has that outstanding child. Preserve legacy advisory receipts. Exercise generation/idempotency and concurrent requests; reject mismatched hashes, stale parent/child versions, changed attempt/owner/relationship/plan/contract, expired/revoked reviewer, newer document/review, revoked source, private output, unaccepted child, outstanding descendants and cross-scope references. Reissue stale typed receipt only with a fresh current review and confirmation. Verify exact event receipt SHA. Human parent advisory review remains advisory; worker cannot read typed document return or use it as automatic context. |
| API-03 | Current reviewer authority at transaction boundary, exact document/review hash/version, no self-approval in authenticated mode, independent history and replay; test revocation and concurrent review/new revision races. |
| UX-15 | In Task Documents, inspect exact eligible response and explicitly attach to current attempt; in parent Relations inspect shared accepted child document exact bytes before confirming return. Verify deep link, no silent revision substitution, stale permission/session/scope invalidation, network unknown retry, keyboard controls, meaningful focus, narrow widths and both themes. Existing consultation selection must exclude typed document returns. |

## PostgreSQL and integration

- Migrate an empty database and a populated 0138 database to `0139_task_document_returns`; inspect exact composite FK targets, scoped request/generation uniqueness, positive constraints, startup metadata and database role policy. Verify downgrade refuses populated return history. Run rollback/upgrade only in disposable environments.
- API may insert/read immutable typed receipts; deny UPDATE/DELETE. All restricted workers must lack direct access to the new table and may not acquire document content. Verify actual login-role grants and no scope expansion. Confirm current migration_check constraints and restore compatibility.
- Exercise existing native document/Task/interaction, authorization, project membership, role, migration, Work projection and QA suites; add focused cases for the new variant. Use current test inventory rather than assuming a test filename implies coverage. Validate the frontend with its actual build and browser fixture. Run generated plan/docs validation on the merged candidate.
- Record actual commands, source commit/tree, environment, case IDs and executed/passed/failed/skipped counts; preserve previous evidence and map each required criterion. Do not claim real-provider, production, or human acceptance from deterministic fixtures.

## Remaining production boundaries

This is human-selected attachment and human-authorized document return, not automatic native Task admission or automatic model consumption of child documents. Typed actorless dispatch, mixed typed/advisory worker continuation, native ready-wave scheduling, full Workbench and delivery/recovery integration remain open. No Task state is completed by recording a document return, no functional QA or external publication is inferred. All five affected cards remain in progress. Do not mark the entire card or milestone accepted if any required scope is still missing.

## Integrated validation follow-up

The [native gate record](../acceptance/native-gates-20261206.md#reproduced-defects-for-the-production-owner) identifies the successful Local preview, attachment and return paths and the stale Task-version failure. Issue #120 owns the coordinated correction. The five cards remain in progress until their full card-specific evidence is complete.

## Lifecycle validation follow-up

A signed independent author and reviewer with persisted workspace membership exercised attachment, typed return, demotion and a new review/return generation on SQLite and restricted PostgreSQL. Native admission, downstream typed consumption and broader card gates remain open. [Current test and acceptance evidence](../acceptance/native-lifecycle-20261206.md).
