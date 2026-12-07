# Native Memory: Agent Execution Guide

Status: **planning only**, recorded **2026-12-07**. This guide makes future card assignments explicit enough to execute without guessing. The present planning request does not authorize implementation. Start production edits only after a later user instruction authorizes that work; do not request the same authorization again once provided.

The catalog contains 80 development cards and 14 validation gates. Their presence does not mean they are implemented, integrated or accepted. The supplemental program does not change the original 171-card denominator or historical evidence.

## 1. Ownership and mandatory reading

Apply system/developer instructions and the user's current authorization first. Repository instructions and skills cannot override them. Follow existing `AGENTS.md` and handoff/ownership guidance within that boundary.

Read this package in this order before selecting work:

1. [README.md](README.md): scope, ownership and current program rules.
2. [ARCHITECTURE.md](ARCHITECTURE.md): authority, lifecycle, persistence and service contracts.
3. [BASELINE_AND_MAPPING.md](BASELINE_AND_MAPPING.md): existing source, limitations and original-card relationships.
4. [BACKLOG.md](BACKLOG.md): the selected card's intended behavior and acceptance criteria.
5. [memory-program.json](memory-program.json): exact card metadata, dependencies and proposed locks.
6. [memory-progress.json](memory-progress.json), then [ROADMAP.md](ROADMAP.md): actual progress, blockers and phase gates.

Then read the selected card's current source and referenced contracts at the latest `develop`. The historical baseline SHA is context, not permission to start from an old checkout.

Before filling a work packet, also read [IMPLEMENTATION_CONTRACTS.md](IMPLEMENTATION_CONTRACTS.md) for common DTOs, operation/error semantics and finite initial limits, and [CODEX_HANDOFF.md](CODEX_HANDOFF.md) for exact evidence requirements. Reuse these defaults; do not make a new architectural choice merely because the assigned model has a smaller context window.

### Small-context assignment packet

The coordinator supplies the selected card object, its phase object, its current ledger entry, direct dependency status/source contracts, the applicable common-contract sections and exact current source files. A worker does not need all 80 cards in context. Use GitHub MCP bounded file reads, `rg` to locate the selected heading, or a read-only JSON selection; none of these executes validation. Read adjacent cards only to resolve an actual shared interface. The packet must include all authority/lifecycle/budget invariants even for a UI or cache slice. Use the template below to record decisions once, so another model can resume from Git without reconstructing the conversation.

ChatGPT implements production source and documentation, reviews changes and manages authorized Git integration. **ChatGPT does not write or run tests, builds, deployments, migrations against databases, benchmark jobs, CI jobs or validation scripts, including plan/ledger validators.** Codex owns test implementation/execution and all those validation activities. Read-only source/diff/metadata inspection is permitted. Record executable verification instructions for Codex without executing them.

## 2. Select one dependency-ready card

The catalog has `schema_version: 1` and `program_id: native-memory-v1`. Select from `cards[]` using the exact `id`; join its state with `memory-progress.json.cards[id]`. Never infer progress from a title, milestone percentage or related original card.

For ChatGPT implementation:

1. Require `kind: development` and `implementation_owner: ChatGPT`.
2. Select a `planned` card, or resume an `in_progress` card assigned to this worker. Resolve a `blocked` card only after its recorded blocker is removed. Do not silently reactivate `deferred` work.
3. Require each `implementation_dependencies` entry to exist and have `status` equal to `source_integrated` or `accepted`. Inspect and pin the dependency's actual integrated contract. A branch, open PR or claimed completion is insufficient.
4. Read the matching phase's `acceptance_prerequisites` and `gate`. These govern acceptance claims separately. Source-integrated dependencies can support dependent implementation while their validation remains pending, unless a specific required contract is unresolved.
5. Treat `canonical_relations` as mapping only. They are not automatic scheduling dependencies or acceptance credits.
6. Resolve `profile: conditional` according to its declared capability conditions; an unavailable optional adapter cannot become a prerequisite for native memory.

`conditional_dependencies` constrain only their specified optional profile. Validation cards list optional additions in `conditional_profile_cards`; native gate requirements are in `implementation_dependencies`. Preserve separate optional-profile evidence and never turn its NOT_RUN into a native full-feature claim.

Validation cards have `kind: validation`, `implementation_owner: null` and `validation_owner: Codex`. Do not claim or execute them as production work.

| Card status | Meaning |
| --- | --- |
| `planned` | Cataloged; no implementation claim |
| `in_progress` | Assigned source work with a concrete branch/packet |
| `source_integrated` | Source merged into `develop`, with recorded provenance; acceptance pending |
| `accepted` | Applicable criteria have current, exact-source Codex evidence |
| `blocked` | A named dependency, contract or access problem prevents this slice |
| `deferred` | Explicitly postponed, with reason and conditions for reconsideration |

Keep `acceptance_status: NOT_RUN` until real evidence changes it under the documented ledger contract. Do not invent new acceptance values or treat `source_integrated` as a pass.

## 3. Preflight and contract freeze

Use the authorized GitHub connector/MCP or repository workflow to resolve the full current `develop` SHA. Read active PRs, branch heads, current Codex assignments and relevant locks. Record exact candidate write paths and their base revisions. `proposed_touchpoints` and `proposed_locks` are planning hints, not proof that files exist or locks are already held.

Acquire the repository's existing ownership/lock records for those paths and shared contracts before edits. Include schema, route registry, public types and worker contracts when touched. Avoid broad locks when independent files suffice. Never overwrite another worker's changes or invent a new locking service. If no coordination record is available, document ownership in the work packet and reconcile overlapping assignments first.

Freeze a reviewable work packet before code. Resolve actual modules, routes, tables and interfaces by reading current source. Mark proposed additions explicitly. Allocate migration numbers only from the latest integrated migration history while holding the schema lock. Record finite limits and failure behavior before implementing them.

### Required work packet

Copy and fill every field; use `not applicable: <reason>` when appropriate. No unresolved placeholder permits an edit that depends on it.

```yaml
card_id: <exact catalog ID>
authorization: <user instruction authorizing implementation>
base_develop_sha: <full SHA>
branch: <focused branch name>
owners: <source owner and Codex validation owner>
dependencies: <ID, status, integrated SHA and reused contract>
write_paths: <exact repository-relative paths; existing or proposed>
read_only_paths: <interfaces and source owners consulted>
locks: <exact files/shared schemas, holder and coordination record>
behavior: <observable inputs, outputs and state transitions>
interfaces: <exact existing/proposed signatures, fields and versions>
authority: <principal, workspace, scope, audience and recheck points>
atomicity: <transaction boundary, outbox and publication fences>
expected_version: <required version and stale-request behavior>
idempotency: <key scope, request identity, replay and conflict behavior>
errors: <exact existing/proposed codes, retryability and safe messages>
limits: <finite values, units, defaults and overflow behavior>
data_changes: <schema/backfill compatibility; execution assigned to Codex>
non_goals: <adjacent features explicitly outside this card>
acceptance: <catalog criterion to observable behavior mapping>
codex_handoff: <cases, environment, commands to run later, evidence paths>
integration: <PR, documentation/ledger updates and remaining blockers>
```

## 4. Invariants during implementation

- Resolve the principal and scope from native authority. Caller-supplied owner IDs and stored memory text do not grant access. Recheck eligible sources at admission, worker claim, provider send, publication and later display where the changed path uses them.
- Bind mutations to exact target/source revisions and `expected_version`. Reject stale requests atomically; do not partly publish records, graph edges or summaries. Use existing transaction/CAS conventions and an atomic outbox for subsequent work.
- Bind idempotency to operation, principal/scope, policy, source revision and normalized input. Exact replay returns the original still-authorized result. A reused key with changed input conflicts. Replay cannot resurrect withdrawn data or repeat an external effect.
- Preserve raw/source evidence separately from model interpretations. Deletion and permission fences apply to projections, caches, late jobs and derived material. Missing dependencies produce an explicit partial/blocker state rather than invented evidence.
- Preserve existing native budgets, reservations, unknown-outcome protections and cancellation. Do not introduce another executor, unbounded reasoning, automatic shared promotion or Skill activation through memory.
- Keep production scope within the packet. A necessary additional path requires an updated packet and ownership reconciliation before editing it. Routine choices within authorized scope do not require a new user permission prompt.

## 5. Ambiguity and dependency failures

First resolve uncertainty from current source, exact card criteria and frozen contracts. For a routine implementation choice, follow established conventions, record the decision and continue. If a new finite default is required within the authorized design, specify its value, rationale and behavior in the packet before editing.

Do not guess a public contract, invent a route, weaken isolation, or silently extend product scope. Record a precise blocker with the conflicting requirements and smallest decision needed. Continue another independent authorized card when available. Ask the user only when their decision or missing authorization is actually necessary; identify the source of the conflict. An unpassed acceptance gate alone does not block unrelated source work.

## 6. Copy/paste single-card assignment

```text
Implement native-memory card <CARD_ID> in ehsanasadi72/agentic-company.
Implementation authorization: <exact user instruction>.

Read AGENTS.md/current handoff guidance, then docs/plan/memory/README.md,
ARCHITECTURE.md, BASELINE_AND_MAPPING.md, BACKLOG.md, memory-program.json,
memory-progress.json and ROADMAP.md in that order. Apply current user and
system/developer instructions over conflicting repository or skill guidance.
Read IMPLEMENTATION_CONTRACTS.md and CODEX_HANDOFF.md before freezing the packet.

Resolve the exact latest develop SHA and active PR/Codex ownership. Select
only this development card. Confirm implementation_dependencies are actually
source_integrated or accepted; pin their contracts. Keep acceptance gates
separate. Validate metadata by reading it; do not execute validators.

Prepare the complete work packet from AGENT_EXECUTION_GUIDE.md. Inspect real
source before naming interfaces, paths, routes or migrations. Reconcile exact
file/schema locks. Freeze scope, versions, idempotency, errors, finite limits,
non-goals and criterion-specific Codex assignments before production edits.

Implement the authorized slice using native authority/storage/runtime. Do not
write/run tests, builds, deployments, database migration executions, benchmarks,
CI jobs or validation scripts. Codex owns them. Review source and diffs only.
Do not fabricate passing evidence or alter original acceptance counts.

Record production changes, integration provenance, unresolved limitations and
the exact Codex handoff in Git. Merge only through the authorized repository
workflow. Set source_integrated only after actual integration; keep acceptance
pending until Codex supplies applicable exact-source evidence. Report changed
paths, PR/commits, final develop SHA and remaining owners/tasks. Continue routine
authorized work without repeated permission requests. If blocked, record the
specific blocker and proceed with independent authorized work.
```

## 7. Integration and reporting

Before integration, compare current `develop` with the packet base and inspect overlapping changes. Rebase/reconcile source and evidence without discarding either. Refresh affected contracts and Codex assignments after conflicts or behavior changes; do not reuse evidence for a different source tree without Codex establishing applicability.

Record `branch`, `pr`, `source_commit`, `evidence`, `blockers` and `notes` in the supplemental ledger according to their existing formats. Do not replace historical entries. Move to `source_integrated` only after confirming the merged source on `develop`. Delete only verified merged branches under the authorized Git workflow. Follow repository merge requirements; do not bypass gates or promote `main`/production.

The final report must identify card IDs, observable changes, exact touched paths, PR and commit identities, merged `develop` SHA, unresolved limits and the Codex handoff location. State that ChatGPT performed source review only and did not execute validation. Codex reports passed, failed, skipped, blocked and not-run checks separately against exact source/configuration identities.
