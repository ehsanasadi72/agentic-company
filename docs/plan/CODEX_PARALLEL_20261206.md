# Parallel development and Codex assignment — 2026-12-06

## Exact starting checkpoint

The previously verified integration is `110a687509a6271be9f99d95fca23fad0ebb54b9`, tree `41cd78a9a7155ee7d2f2199339236fe8132c6674`, with 16/171 accepted cards. Hosted CI run 47595615155 used the same tree. [PR #107](https://github.com/ehsanasadi72/agentic-company/pull/107) advances native tool and context provenance; its source commits are `3a7fd518f680bb32d3b0490ec0493712404f55b7` and `358953ef090a7a1d1ae7798be5e100ec470ee900`. Start from the current merged develop revision containing this assignment. Do not reapply the previous Codex integration or treat historical CI as evidence for newly changed files.

## Parallel ownership

ChatGPT: current M2 production development and source integration (CTX-01, TOOL-01, RUN-03, RUN-06), followed by dependency-ready native delivery work. Reserved production files for this checkpoint:

- apps/api/agentic_company/call_context.py
- apps/api/agentic_company/run_capabilities.py
- apps/api/agentic_company/tool_invocation.py
- apps/api/agentic_company/native_continuations.py
- apps/api/agentic_company/model_run_calls.py
- apps/api/agentic_company/chat_dispatch.py

Codex: test-source development, exact-revision validation, disposable build/installation and evidence. Also own the separate dependency-ready Foundation and Team/Identity cards below, including bounded source fixes for concrete defects. Do not change the reserved M2 production files without coordinating a concrete failing case and transferring ownership. Never use a broad rewrite to make a test pass. Shared route registry, schema/migrations, security policy and ledger files require one integration owner at a time; refresh develop and reconcile concurrent changes before merging.

## Codex lane A — M2 native regression and acceptance

Run actual current complete-checkout unit/scope and restricted PostgreSQL cases for CTX-01, TOOL-01, RUN-03 and RUN-06. Add missing focused tests in the existing test suite. Read the actual current source and [M2 handoff](CODEX_M2_HANDOFF.md). Required negative/positive matrix:

1. Exact legacy single-grant and distinct multi-grant conversation runs; deterministic bundle digest; finite Knowledge scope intersection; duplicate grant/tool, mismatched Workspace/Agent/Project, expired/revoked/changed pin and concurrent allowance. Current quote/admission/worker authority remains mandatory.
2. A recorded provider proposal is necessary for a new bundle read. Reject fabricated request key, wrong tool, changed normalized arguments, reused call ID, missing/mismatched linked receipt, stop intent and replay after grant/scope revocation. A valid exact replay returns one current result without consuming another allowance.
3. For each subsequent provider send, capture the actual deterministic transport payload, verify its exact manifest and message hashes, original prefix and ordered assistant/tool pairs. Reject swapped/repeated/missing/extra tool results, wrong function/arguments/call ID, altered original prefix, malformed manifest and cross-scope receipts. Historical manifest bytes are unchanged; missing exact old linkage is unavailable rather than reconstructed. Record no private payload in public evidence.
4. Resume a paused native bundle Run after a completed read and after a trailing proven-not-sent call. The original Turn moves to a single child, while historical parent identity remains readable only through current authorized scope. Verify parent/child same Workspace, conversation, Agent, actor, exact policy/grant/source/harness, non-increased allowance and exact checkpoint. Deny multiple children, changed actor/Project/Knowledge scope, revoked or expired grant, unknown effect, missing/mismatched checkpoint, forged continuation frame, and any old parent dispatch. Preserve reservation and usage semantics.
5. Exercise actual planning, exact Task consultation, multimodal, resumed and tool-fed payload manifest evidence required by CTX-01. Report any remaining production gap as a development task; do not mark the entire card accepted based only on native text chat evidence.

Use the current suites including `test_context_manifest.py`, `test_chat_dispatch.py`, `test_model_tool_step.py`, `test_tool_grants.py` and the relevant existing PostgreSQL/role tests. Add new tests as needed; names here are entry points, not previously executed cases. Use deterministic transport fixtures and real restricted PostgreSQL where required. No unapproved live-provider spend.

## Codex lane B — dependency-ready Foundation and Identity

Work in this order while the M2 production lane remains separate:

| Card | Required work |
|---|---|
| FND-05 | Validate the actual visual target mapping and plan/docs gates. Reuse existing browser evidence only with correct source applicability. Produce same-fixture visual/keyboard/zoom evidence and request actual human visual review; do not claim a human review as a model. |
| E-FND-02 | Verify frozen typed resource/revision/commit/ref/release schemas, canonical digest and scoped dependency/authorization contracts against current source and migration inventory. Complete plan/docs gates. |
| E-FND-03 | Verify current principal/authorization intersection, protected review/activation, non-versioned secrets/revocation and protocol ingress/egress contract. Complete plan/docs gates. |
| ORG-02 | Verify human scoped Work discussions, exact idempotent create/edit/tombstone, authorized output references and privacy, restricted API/worker roles and PostgreSQL concurrency. Close real defects within the work discussion scope. |
| ORG-04 | Verify subject/issuer-bound invitation lifecycle, concurrent atomic accept/revoke, expiry, CSRF, audit redaction, stale membership and OIDC role boundaries on real PostgreSQL. Close real defects within invitation scope. |

Read each canonical card and explicit dependencies/locks before taking it. E-FND-02/03 and FND-05 have satisfied predecessor cards at the starting checkpoint; do not manufacture acceptance or skip missing evidence. ORG-02/04 are separately ready from FND-02 and DEL-01 as applicable. Defer downstream dependent cards until actual required evidence is accepted. If a change requires shared route/schema/role files, coordinate the exact patch and migration allocation rather than overlapping another branch.

## Integration and reporting

- Fetch current develop before each branch and merge. Use short-lived scoped branches; never force-push, overwrite active source/evidence, or promote main. Keep all repository-authored text English.
- For each card record exact source SHA/tree, command, actual case IDs, executed/passed/failed/skipped/not-run counts, environment, role, migration and artifact identities using the existing evidence schema. Preserve historical receipts.
- Run the appropriate focused checks, full integration suite and generated plan/doc checks after the changes are combined. Do not use the historical successful CI run as acceptance for a changed tree.
- Commit source/test/documentation/evidence with clear card IDs, update progress ledgers and roadmap, merge reviewed changes into develop, and delete only verified merged topic refs. Record unresolved defects, not fictitious percentages.
- Do not publish a release or operate production without separate authorization. A card is done only when all required implementation and evidence are complete. No new acceptance is claimed by this assignment.

Development owner performed source changes and static review only; Codex performs actual validation. Remaining M2–M9 development is not acceptance-only work.

2026-12-06 source follow-up: [PR #108](https://github.com/ehsanasadi72/agentic-company/pull/108) adds bounded routine publication/withdrawal, historical configuration and memory provenance, signed archive metadata and restore authority fencing. See [all-milestone source audit](SOURCE_COMPLETION_AUDIT_20261206.md) and [Codex validation handoff](CODEX_PR108_HANDOFF.md). All canonical counts are unchanged; new implementation is unverified.

2026-12-06 M2 follow-up: 2026-12-06 source follow-up: [PR #109](https://github.com/ehsanasadi72/agentic-company/pull/109) extends M2 with explicit exact settled native response attachment to a current assigned Task attempt, immutable reviewed-document delegation returns, and the corresponding Task review/Relations UI. Migration 0139 adds API-only receipt history. See [M2 implementation status](M2_IMPLEMENTATION_STATUS.md) and [Codex validation handoff](CODEX_PR109_HANDOFF.md). Canonical counts are unchanged; no autonomous Task dispatch, automatic model-context injection, functional QA, release or new acceptance is claimed.

Codex may add focused test sources and execute the exact [PR #109 acceptance matrix](CODEX_PR109_HANDOFF.md), without overlapping active M2 production edits. Migration 0139 follows the already integrated 0138; coordinate the next migration allocation and shared role/route/ledger files. Existing Foundation/Identity lane remains unchanged.


## Acceptance checkpoint after PR #109

The [parallel validation record](../acceptance/parallel-20261206.md) binds the executed tests and states to the reviewed candidate. M2 production ownership remains unchanged. PR #111 repaired the SQLite tool-allowance race and the exhausted-grant continuation. The combined validation passed both regressions and accepted TOOL-01. RUN-03 and RUN-06 retain their predecessor gates. FND-05 now records the owner's acceptance of the current desktop and mobile Work layout.

## Native gate and dependency-ready checkpoint

Read the [scoped execution record](../acceptance/native-gates-20261206.md) for accepted evidence and open RUN/Task document defects. Production ownership remains with the implementation owner. Draft PR #123 retains the failing regression assertions and should only be integrated with the coordinated fixes.

## Lifecycle validation follow-up

PR #123 preserves its original regression history and adds verification on the combined PR #125/#126 production code. KNW-02 now has accepted lifecycle evidence. Existing source ownership and acceptance boundaries still apply. [Current test and acceptance evidence](../acceptance/native-lifecycle-20261206.md).

PR #128 adds an explicitly confirmed leaf profile with exact Task and attempt authority. RUN-02 and RUN-03 are accepted after dual-database verification. RUN-04 through RUN-06 retain their remaining Task and predecessor gates. [Exact acceptance](../acceptance/native-lifecycle-20261206.md).
