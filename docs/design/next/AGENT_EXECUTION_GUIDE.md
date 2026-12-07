# Execute one design card

## Contents

- [Ownership and minimum context](#ownership-and-minimum-context)
- [Preflight and work packet](#preflight-and-work-packet)
- [Implementation sequence](#implementation-sequence)
- [Evidence and completion](#evidence-and-completion)
- [Assignment prompt](#assignment-prompt)

## Ownership and minimum context

Use this guide for the supplemental `DSN` program. It is designed to let a smaller model implement one bounded slice without inventing product decisions. It does not install personal skills or create another frontend stack.

ChatGPT/source agents own design and production code/Git. Codex owns test-source changes, validators, browser inspection, builds and isolated deployment. An agent must obey its assigned role even if an old task or skill says to run everything. Never modify acceptance evidence to make a source card appear complete.

Read only the following initial packet:

1. `AGENTS.md`, `DESIGN.md`, this guide and the current authority summary.
2. The selected card and phase, its direct dependency source/decision receipts and current ledger record.
3. The selected screen IDs, journey IDs and relevant component contracts.
4. Relevant visual token and content/state sections, not every design document.
5. Exact current source files, domain client calls and evidence listed by the coordinator.

The remaining program is discoverable context. It is not a requirement to load 64 cards into every model prompt. If shared instructions conflict, identify the exact two rules and resolve at the shared contract; do not create a local alternative.

## Preflight and work packet

Start from exact current `develop`; the planning SHA is historical, not a permanent implementation base. Inspect open PR ownership and current source. Reserve exact paths and shared locks before mutation. The catalog paths are proposed scope and may have moved.

Complete the [packet template](templates/work-packet.json) with concrete values. Required fields:

- Card ID, current source SHA, source branch, owner role and bounded user outcome.
- Screen and journey IDs; starting route, role, data/capability profile and expected return state.
- Exact target/reference asset revision and decision status; source screenshots are not interchangeable with proposed references.
- Allowed read/write/new paths, serialized shared files and schema/API changes explicitly allowed (normally none).
- Backend owners/client functions, exact supported operations, capability blockers and state mappings.
- Before/after anatomy, component/token choices, responsive transforms and all reachable exception states.
- Acceptance cases, Codex obligations, source handoff and explicit out-of-scope work.

If the next source task needs an unavailable backend capability, split the supported presentation from the blocked action. Record `backend_blocked` with the exact canonical feature card. Do not enable a dummy button or use sample data in production. Other dependency-ready design work can continue.

Broad visual migration requires a concrete reviewed reference for the affected slice. The owner has authorized this redesign program; do not ask for blanket permission again. Record a focused decision only when it changes the chosen brand/navigation contract or when the owner must judge an actual visual candidate. Static blueprint preparation can proceed while implementation references are being refined.

## Implementation sequence

1. Read the normal route, renderer and current data/event handlers. Identify all authority-generation and request identity checks before moving markup.
2. Use shared primitives and semantic token roles. Keep backend contracts and client functions intact. A design-only card cannot rename server enums or weaken stale/forbidden handling.
3. Build the whole selected path: entry, action, pending state, result/exception, detail and return. Use current authorized data. Handle long and mixed-direction content structurally.
4. Keep changes small enough for meaningful review. Split a card into traceable suffix work packets if needed; preserve the original requirements and denominator. Do not invent extra progress by increasing card count.
5. Perform role-permitted source review: compare changed calls, visible wording, state branches, focus logic, tokens and exact source paths. Do not claim observed layout, accessibility or performance from this review.
6. Document actual source changes, remaining limitations and exact Codex commands/cases to run. The Codex owner chooses/updates the applicable repository checks from current source.
7. Integrate reviewed source into `develop` through focused commits/PR. Record exact head, tree, source receipt and any concurrent reconciliation. Never rewrite shared history or promote `main`.

### Shared path locks

Serialize changes to `ui/tokens.css`, `ui/Primitives.tsx`, `App.tsx`, `WorkspaceView.tsx`, `routes.ts`, `workspaceNavigation.ts`, `api.ts` and global CSS. Source agents in separate screen lanes may read shared contracts; they must not each patch a shared file concurrently. Backend migration/auth/role changes need a separately owned production card, not an unreviewed UI shortcut.

### Cheap-model stop conditions

Escalate a concrete patch/decision when a task requires a new API field, different state meaning, new permission, library replacement, route identity migration, global token direction change, destructive data operation or conflicting concurrent ownership. Continue independent in-scope work. Do not rewrite the whole component to avoid understanding an authorization check.

## Evidence and completion

`planned` → `in_progress` → `source_integrated` → `accepted`; `blocked` and `deferred` remain explicit. A source-integrated card can be reviewed and merged while its Codex evidence is still `NOT_RUN`; dependent source work may use its frozen interface. Its acceptance cannot advance until the appropriate gate and exact criteria pass.

Record source SHA/PR, reference decision, changed paths and unresolved issues. Codex records `PASS`, `FAIL`, `PARTIAL`, `BLOCKED`, `SKIPPED` or `NOT_RUN` per case with exact source/build/fixture identity. A green build does not provide brand acceptance. Owner acceptance names the screens and reference revision actually reviewed.

Preserve original M0–M9, Memory and historical design evidence. The supplemental JSON is not automatically supported by existing plan scripts. If tooling integration is later desired, specify and implement it separately; do not invoke an incompatible validator and reinterpret its result.

## Assignment prompt

```text
Repository: ehsanasadi72/agentic-company
Integration base: exact current develop
Program: docs/design/next/design-program.json
Assigned card: <DSN-xx-yy>
Owner role: ChatGPT production source / Codex validation
Frozen packet: <path or exact attached JSON>

Read AGENTS.md, DESIGN.md, the packet and only its relevant screen,
journey/component/state contracts. Use the corresponding repository skill.
Implement the complete bounded user path using current production data and
the exact reviewed reference. Preserve authorization, revision identities,
request replay, drafts, supported deep links and truthful execution states.
Do not invent backend support, redesign adjacent screens, install a new UI
stack or change shared tokens outside the assigned lock.

If the role is production source: no test-source edits, tests, validators,
builds, browser execution, deployments or provider calls. Write the precise
Codex handoff. If the role is Codex: execute the declared independent checks,
record exact evidence and report source defects to the production owner.

Record changes and limitations in Git, merge reviewed work to develop,
preserve historical evidence and distinguish source completion from acceptance.
No main promotion or production release.
```
