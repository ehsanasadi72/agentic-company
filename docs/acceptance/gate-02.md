# GATE-02 — Native request, output review and recovery

**Status:** Not accepted. Production implementation is in progress; no exact-head acceptance evidence is recorded.

## Implemented source slice

- Mission contract revisions preserve the original request, approved-plan digest, stable requirement/decision/criterion/check IDs, assumptions, source pins and output contract.
- Contract changes form an explicit parent-revision chain. Drafts cannot replace the approved contract until a reviewer approves the exact digest.
- Mandatory requirement, decision and criterion coverage must map to same-Mission Tasks and stable check IDs under the current approved plan.
- Criterion evidence is append-only and binds an exact contract revision. Reports and available bytes do not become PASS; independently accepted QA and exact document review are distinguished.
- DEL-02 materializes a durable Markdown/text revision from a completed, settled native Run response with exact turn hash and persisted per-call context/tool receipt manifests.
- API-03 records immutable document decisions against an exact revision/hash and uses optimistic review-version fencing. OIDC authors cannot accept their own output.
- Document source context, Project membership, current Mission plan, source owner, Run settlement, tool receipts and artifact bytes are reauthorized on reads and direct content download.

## Required Codex evidence

1. **Migration 0107:** empty and populated SQLite upgrade/downgrade; PostgreSQL upgrade; guarded downgrade with recorded contract, evidence, output and review rows; verify all composite foreign keys, indexes, Task/dispatch contract-pin columns and API-only grants.
2. **Mission contract:** exact original-request preservation; stable IDs; duplicate/unknown ID rejection; stale approved-plan hash; stale parent revision; concurrent revision creation; draft cannot replace approved; approval requires every mandatory requirement/decision/criterion to map to current Tasks and checks; pending Tasks are rebound only before dispatch/attempt; started or dispatched Tasks block a changed contract; Task and advisory-dispatch records carry the exact contract revision/digest.
3. **Criterion evidence:** Task report, artifact, static QA, functional QA receipt/review, settled Run and document-review paths; verify only authoritative accepted evidence produces PASS; stale plan, revoked source, missing/failed/skipped/partial evidence blocks satisfaction.
4. **Document output:** completed/settled Run only; exact response hash; context-manifest integrity; sequential tool receipt ordering; duplicate request idempotency; revision ordering; task/mission binding; size/type/filename limits.
5. **Visibility and revocation:** private versus explicitly shared Workspace output; cross-Workspace and cross-Project denial; removed creator/member, revoked Project executor, changed source/Skill/grant, stale plan and artifact byte tampering suppress content and block direct artifact download.
6. **Document review:** exact revision/hash; author cannot self-approve in OIDC; stale review version and concurrent review conflict; append-only request-changes/reject/accept history; later revision does not rewrite earlier decision.
7. **Work outputs and browser:** document kind appears in scoped pagination; cursor remains bound to actor and full filter scope; detail/review/content routes use current source authority; inspect populated, empty, forbidden, stale and changed-source states.
8. **Run recovery:** retain existing unknown-effect, duplicate-send, interruption and reservation-ledger checks; no repeated ambiguous provider send and no automatic paid live-model calls in CI.

For every check, record exact source SHA/tree, command, environment, executed/pass/fail/skipped/not-run counts and artifact identity. Do not infer acceptance from the migration or a successful merge.

## Ownership boundary

The implementation owner wrote production code and docs only. Codex owns test-source changes, execution, builds, browser/PostgreSQL validation, CI/CD and typed evidence. User acceptance remains a separate human review.

## Codex integration follow-up — 2026-12-05

The [current integration record](m9-integration-evidence.md) covers the scoped browser journey and PostgreSQL role and migration checks. Full native request-to-delivery, independent rework, live model and exact integrated release evidence remain open.
