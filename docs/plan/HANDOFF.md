# Execution guide for lower-cost models

## Final handoff

The owner has assigned remaining scoped product development, test-source changes, isolated execution/build/acceptance, and integration coordination to Codex. The current entry point is [CODEX_FINAL_HANDOFF.md](CODEX_FINAL_HANDOFF.md). The historical split below documents the development-only phase and is not a restriction on the newly assigned Codex work. No acceptance or release promotion is inferred from this handoff.

## Historical owner split

For the active Agentic Company M0/M1 completion workflow, responsibilities are deliberately separated:

- **Implementation owner:** inspect contracts, write and review production code, update documentation and ledgers, commit/push and merge the implementation.
- **Codex:** own test-source changes where needed, execute API/unit/scope/PostgreSQL/browser checks, build and CI/CD, capture exact results, and update typed evidence after the implementation commit.
- **Implementation owner does not run** tests, builds, CI/CD, browser suites, PostgreSQL validation or plan validators in this workflow. Do not mark a task accepted from static inspection or a successful merge. Keep acceptance gates open until Codex evidence exists.
- The current exact-head P0 validation packet is [CODEX_P0_HANDOFF.md](CODEX_P0_HANDOFF.md); it records the pre-fix CI failures, the PR #48/#50 corrections, the browser fixture mismatch and the Codex-owned next checks.

Implementation completion and acceptance completion are separate. A coding deliverable may be complete while its ledger status remains `in_progress` pending required evidence.

## Coordinator responsibilities

Keep one integration owner for the repository. That owner freezes C1–C9, selects dependency-ready tasks, reserves shared-file/schema ownership, reviews risky changes and maintains progress. Implementers receive one card and the relevant source, not the entire roadmap or every audit transcript. A cheaper model is appropriate for a bounded change with explicit contracts; it should not independently redesign the runtime, authorization or storage.

The canonical integration base is `develop`. Create each short-lived task branch from the exact current develop head, record its intended PR base and file/schema locks, and return reviewed work directly to develop. Do not stack implementation on the old recovery/native branch names. The historical design authority remains pinned at `a91815fffd0259341eccabc9c007e3706dfc2cb8`; first-work, recovery and native foundation are already integrated. The main release history is preserved in develop ancestry, while main remains the published release line.

The old branch refs are fast-forwarded aliases with no unique work; use develop only for new tasks. PR #24 and PR #28 are merged, and superseded PRs #25-#27 are closed. For branch ancestry and exact workflow evidence, read the [integration checkpoint](INTEGRATION.md). Always verify the live expected head before pushing.

## Selecting work

```bash
python scripts/implementation_plan.py validate
python scripts/implementation_plan.py next --limit 3
python scripts/implementation_plan.py show FND-01 --format prompt
```

`next` suggests unstarted tasks whose prerequisites are done, while avoiding active/conflicting locks. It does not start agents, reserve locks, edit progress, invoke a model or spend money. The coordinator records one owner/branch and changes status to `in_progress` before another assignment. `deferred` does not satisfy a dependency. A task with missing fixture access is `blocked`, not done.

Read the task's declared files and the functions they actually call. `read_paths` and `write_paths` name current baseline files; `new_paths` are proposed additions. Dependencies may have created additional required files since the baseline; inspect those diffs. A new filename is not a claim that an API already exists.

## Copyable implementation assignment

Replace every angle-bracket field with concrete values. Keep public repository text English.

```text
You are implementing <TASK-ID> in ehsanasadi72/agentic-company.
Execution base: <branch and full commit SHA>.
Task branch/worktree: <isolated path and branch>.
Expected PR base: <integration branch>.
Task specification: output of implementation_plan.py show <TASK-ID> --format prompt.
Dependency evidence: <completed task IDs, exact SHAs, relevant contract decisions>.
Available environment: <unit / PostgreSQL roles / disposable Docker / browser / model>.
Allocated scope: <task paths and locks>. Authoritative contracts: <C IDs>.

Read AGENTS.md, README.md and docs/ARCHITECTURE.md, then
this card, docs/plan/HANDOFF.md and the relevant sections of
CONTRACTS.md. For UI, also read DESIGN.md and the relevant
redesign journey/skill and docs/design/RECOVERY.md. The supplied reference governs composition; do not introduce a new design direction. Inspect current implementations before editing.

Implement this card completely using existing services and conventions.
The product owns its native agents/runtime. Do not add a mandatory external
agent platform, a parallel UI stack or a second budget/permission system.
Preserve scope, exact revisions, recorded outcomes and effect-specific review.
Follow the card's implementation, acceptance and failure cases. Do not add or run tests in this workflow; leave test-source and execution work to Codex. Do not fabricate capabilities or test results.

Work autonomously on reversible in-scope changes. If a contract must change,
produce the smallest concrete proposed change and explain the blocker;
continue independent safe work. Do not widen scope, reset data, replace
credentials, merge or deploy production without existing authorization.

Return the completion packet below. Update progress only with actual evidence.
A passing build or fixture cannot substitute for the required live/visual gate.
```

## Implementation loop

1. **Inspect.** Confirm the base SHA, clean/isolated worktree, applicable instructions, dependency commits and actual current paths. Summarize the card's invariant in a few lines.
2. **Bound the patch.** Identify current reuse points, exact changed behavior and the meaningful failure cases. Add no unrelated formatting, framework migration or cleanup.
3. **Implement.** Keep server authority, typed client boundaries and version checks. Serialize shared migrations/route registry updates. A backend contract lands before UI code relying on it.
4. **Prepare validation handoff.** Do not run tests, builds, browser checks, CI/CD, PostgreSQL validation or plan validators in this workflow. Map every acceptance/failure criterion to the exact Codex gate and command, and leave evidence pending.
5. **Review.** Inspect the source diff, scope/version/idempotency boundaries and code-level invariants. Do not infer acceptance from source inspection. Codex supplies the executed evidence; UI acceptance additionally needs rendered inspection and visual review.
6. **Hand off.** Record exact source/result SHA, changed files, evidence, limitations and next dependencies. Create a focused draft PR if authorized in the assignment. Never state pushed/merged/deployed without verifying it.

If two substantive implementation attempts fail on the same invariant, stop repeating broad patches. Produce a narrow reproduction and ask the coordinator for a targeted review. This is an escalation of a concrete technical blocker, not a request to reapprove ordinary work.

## Cost discipline

Use an economy model for local presentation, straightforward typed adapters, fixtures, documentation and focused tests after the contract is fixed. Use a stronger implementer or independent review for transaction boundaries, migrations, authorization, money accounting, sandbox/egress and unknown-effect reconciliation. `executor` in a card is a routing recommendation; `senior-review` means the patch needs expert review, not that every token must come from the largest model.

Give the implementer the selected card, related contract sections, current files and predecessor diff. Do not paste the whole repository, all task pages or the full chat. Reuse cached contracts and a concise session checkpoint. Let separate reviewers read the patch and evidence rather than replay the entire implementation transcript. Track actual input/output usage, retries and accepted tasks; choose cheaper models by correct accepted work, not token price alone.

## Definition of done

A task is accepted only when its behavior exists on an identified commit, dependencies are satisfied, required checks actually ran, independent review is recorded where required, and documentation/evidence match the resulting behavior. In the current owner split, implementation may be code-complete while its acceptance status remains in progress until Codex records the required receipts. A local-only implementation may use `local_reason` instead of a PR reference, but must state why and cannot claim remote integration. Missing environment evidence keeps the task in review/blocked until the required gate is obtained or an explicit scoped release decision removes that requirement.

`progress.json` is not a marketing dashboard. Each entry stores status, branch, PR or local reason, commit, evidence records and notes. Its task/status/card API remains unchanged. Evidence objects follow the [version 1 evidence schema](evidence-schema.json) and the [machine-checked receipt rules](VALIDATION.md#machine-checked-completion-receipts). The existing `gate`, `status`, `commit`, `command` or `artifact`, `executed`, `failed` and `skipped` fields remain; source binding, class, environment, selected checks and `not_run` make their meaning explicit. `status` is the verdict, not a field named `verdict`.

Every required gate needs passing executed evidence from its qualifying class on the completed task's exact commit. A source inspection does not satisfy unit execution; fixtures do not satisfy real PostgreSQL/Docker or live-provider work; browser capture is distinct from human review. A later required FAIL/PARTIAL/NOT_RUN/BLOCKED result cannot be hidden by an earlier pass or an unrelated test. Do not reuse a receipt ID for a new execution.

For a partial source mirror, identify the verified target commit/tree, use `source_binding.kind: applicable_source` with matching per-file source/tested hashes, and leave `tested_commit`/`tested_tree` null. Do not claim a nonexistent checkout. A different tested PR merge SHA needs verified identical trees or an explicit reviewed applicability binding. The coordinator migrates existing receipts only from actual historical commands, check identities and source verification; missing proof remains missing.

Browser evidence records the normal entry route, capture route, fixture, role, theme and viewport. Its screenshot/report hashes and source identities must match that context. Keep public references sanitized and immutable where possible; private reports, credentials, signed artifact URLs and installation-specific payloads stay outside the repository. The validator checks the receipt's consistency; independent review still verifies that the named checks and artifacts actually support the claim.

## Completion packet

```text
Task ID and objective:
Base SHA / result SHA / branch / PR:
Evidence class / environment / target tree / tested source binding:
Implemented behavior:
Preserved contracts and any reviewed additive change:
Changed files:
Acceptance criteria -> evidence mapping:
Commands, selected check IDs and actual executed/fail/skip/unrun counts:
Browser route, role, fixture, viewport and screenshot references if relevant:
Provider/DB/Docker/IdP checks: executed versus NOT_RUN:
Migration, compatibility and recovery notes:
Independent review result:
Remaining limitations or blockers:
Next dependency-ready task:
```

## Review assignment

Review the implemented commit against the card, not against its author's confidence. Reproduce the highest-risk failure case; inspect scope/version/idempotency boundaries and new dependencies. For UI, follow the ordinary starting route through action, result and return using the same fixture. Report concrete defects with impact, location, reproduction and expected behavior. Do not approve a missing gate, or invent a new product requirement unrelated to the assigned card.
