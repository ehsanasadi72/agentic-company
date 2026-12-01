# Execution assurance: from request to verified delivery

Status: target contract and additional implementation cards, not a claim that runtime enforcement is complete. Program source checkpoint: `adc97082b846919f7d88b317b47c02d799e61336`. Preserve the existing [C1-C9 contracts](CONTRACTS.md), [native architecture](ARCHITECTURE.md) and [design recovery](../design/RECOVERY.md). The user-directed purpose of the platform is dependable execution of the intended work, not simply generating a plausible plan or result.

## Contract boundary

The detailed M0 contracts are [A-01 mission/evidence semantics](assurance/A-01.md) and [A-02 company constitution](assurance/A-02.md). A-01 freezes the vocabulary and precedence; A-03 onward owns persistence and enforcement beyond the current static v1 policy boundary.


A mission contract is an immutable approved revision with stable requirement and acceptance criterion IDs, objective, explicit non-goals, constraints, approved decisions, input revision references, requested output contract, work-policy references and accountable owner. Keep the original user request; identify assumptions as assumptions. The approved plan maps each required criterion and decision to tasks and check definitions. A missing, contradictory or unverifiable mandatory criterion blocks approval or admission. A new approved revision must never silently widen current permission. Reuse existing Mission, plan revision, task, delivery, scoped review and evidence services rather than adding a second execution state machine.

Authoritative lifecycle: draft contract -> exact approval -> coverage-checked plan -> bounded admission -> dependency-ready task execution -> exact output revision -> criterion-linked evidence -> independent review or rework -> accepted decision. A change to approved scope requires a typed proposal, diff, exact approval and revalidation. A plan or model report is not a test result. Current authorization, budget, retention, revocation and stop rules always apply.

## Evidence contract

A criterion identifies a method and required evidence class, not just free-form text. Bind evidence to mission contract revision, task/run/attempt, output revision/hash, check identity and result, source/environment identity, actor and observed time. Required cases must actually execute; unknown, stale, missing, skipped or failed required checks cannot produce a verified-complete state. Reported completion, verified evidence, human acceptance and external publication are different facts. Rework retains prior history; a changed output or contract invalidates the relevant decision. Use the existing typed evidence conventions where appropriate. Separate replay of recorded events, sandbox reproduction and a new forked execution; none repeats a real external effect automatically.

Use bounded context packets (approved decisions, relevant source and skill revisions, objective, criteria, dependency outputs, next safe boundary) and native claims/locks. A new worker can continue a verified boundary without relying on chat history. Harness profiles are versioned, bounded configurations within live native authorization. Model variability and missing historical inputs remain visible.

## Constitution and policy

Platform invariants and current denies are enforced in trusted code. Workspace, department, project and mission policies may narrow delegated authority. Agent instructions, external payloads and Skill text never grant authority. The precedence model must be explicit and tested; scope, live grants, budgets and effect-specific review intersect at dispatch. Configuration rollback cannot undo revocations, evidence, external effects or costs.

## Additional cards

These are scoped program requirements with implementation dependencies, owners, acceptance and failure checks. The canonical structured specifications are in [program.json](program.json). They extend existing work rather than duplicating it. Exact file write/lock manifests, migration allocation and validation selectors are required before execution.

### A-01 - Freeze mission contract and evidence semantics

Milestone: M0. Depends on: FND-02, FND-04, QA-01.

Owner: docs/plan/EXECUTION_ASSURANCE.md.

Scope: Specify stable requirement/criterion IDs, decision and constraint precedence, coverage, exact revisions, review and fail-closed completion. No second executor.

Acceptance: A contract revision identifies every requirement and measurable acceptance check; distinguish stated requirement, assumption, proposal, approved decision, executed evidence and final acceptance.

Failure cases: Unverifiable criteria; implicit scope change; policy overrides; invented execution evidence.

Minimum gates: plan, docs.

### A-02 - Define enforceable company constitution

Milestone: M0. Depends on: A-01, E-FND-03.

Owner: Existing work policy and native authorization.

Scope: Typed policy hierarchy and reviewed non-secret versions; effective authority intersects live grants, scope, limits and current denies. Do not equate instructions with permission.

Acceptance: Conflict precedence is deterministic; a lower-level instruction cannot widen authority or relax mandatory approval.

Failure cases: Contradictory policies; stale approval; rollback after revocation.

Minimum gates: api-unit, api-scope.

### A-03 - Persist immutable mission contract revisions

Milestone: M2. Depends on: A-01, A-02, FND-02.

Owner: Existing mission plan and review services.

Scope: Add stable requirement/criterion identities and immutable approved contract revisions alongside existing Mission/plan revision; link exact evidence and scoped input references.

Acceptance: Original request and approved changes survive rework; stale expected generation conflicts; no fictitious historical requirements.

Failure cases: Concurrent edit; inaccessible source; replaced contract; archived mission.

Minimum gates: api-unit, api-scope, postgres.

### A-04 - Validate plan coverage before admission

Milestone: M2. Depends on: A-03, RUN-02.

Owner: Existing planner and mission admission.

Scope: Map every mandatory requirement/decision to bounded tasks and acceptance checks, detect missing or invalid coverage and cycles, preserve explicit assumptions for review.

Acceptance: Uncovered mandatory criteria block admission; task references resolve within scope; contradictory requirements require clarification or change approval.

Failure cases: Fabricated requirement ID; duplicate/missing coverage; circular dependency; false success from prose.

Minimum gates: api-unit, api-scope.

### A-05 - Prevent unapproved execution drift

Milestone: M2. Depends on: A-04, RUN-05.

Owner: Existing native mission review and dispatch.

Scope: Use a revision-bound change proposal for changes to accepted scope, design, constraints, tools or budget. Revalidate contract at dispatch and on resume.

Acceptance: An approved exact change creates a new revision; existing work remains attributable; outdated actions cannot continue with expanded authority.

Failure cases: Stale request; agent proposes and self-approves; revoked grant; hidden scope expansion.

Minimum gates: api-unit, api-scope, postgres.

### A-06 - Create fresh task context and durable handoff

Milestone: M2. Depends on: CTX-01, RUN-06, A-03.

Owner: Existing context and checkpoint services.

Scope: Pin a bounded task packet with objective, requirements, dependencies, approved decisions, source refs, output contract and restart boundary. Carry evidence, not all chat history.

Acceptance: A second worker resumes the verified boundary from the packet; unauthorized sources and expired grants remain inaccessible.

Failure cases: Context rot; missing checkpoint; stale source; private conversation leakage.

Minimum gates: api-unit, api-scope.

### A-07 - Schedule dependency-ready execution waves

Milestone: M2. Depends on: A-04, DEL-04, RUN-05.

Owner: Existing DB-backed mission scheduler.

Scope: Reuse native task dependency predicates and durable claims; add bounded concurrency, exclusive resource locks and generation fencing for parallel execution.

Acceptance: Independent tasks may run together; dependencies and conflicting resource writes are serialized; worker loss releases/reconciles the claim safely.

Failure cases: Dependency failure; duplicate dispatch; deadlock; late completion; conflicting file writes.

Minimum gates: api-unit, postgres.

### A-08 - Require criterion-linked delivery evidence

Milestone: M2. Depends on: A-03, A-04, DEL-03, API-03.

Owner: Existing delivery and review service.

Scope: Distinguish agent report, artifact, check result, criterion verdict, independent review and acceptance; require exact revision/hash and authorized evidence for mandatory criteria.

Acceptance: Missing, failed, skipped or stale required evidence blocks verified completion; accepted output has complete requirement-to-evidence traceability.

Failure cases: Zero-exit without execution; old artifact; unsupported checker; changed contract; inaccessible evidence.

Minimum gates: api-unit, api-scope, postgres.

### A-09 - Add run flight recorder and safe recovery inspection

Milestone: M2. Depends on: RUN-01, RUN-06, A-06.

Owner: Existing run inspection and receipt services.

Scope: Project authorized ordered events, release/config pins, checkpoints, inputs, output and costs; separate replay of history from sandbox reproduction and fork.

Acceptance: Read-only replay never sends an effect; expired/withdrawn inputs and uncertain effects block reproduction; actual prior attempts remain inspectable.

Failure cases: Stale cursor; cross-scope event; hidden reasoning exposure; duplicate external effect.

Minimum gates: api-unit, api-scope, browser.

### A-10 - Add independent evidence review and rework

Milestone: M2. Depends on: A-08, DEL-05, DEL-06.

Owner: Existing exact review and QA services.

Scope: Reviewer sees requirements, candidate diff and scoped evidence; failed criteria create bounded rework linked to exact revision. Human protected approvals remain distinct from agent advice.

Acceptance: New revision does not inherit approval; rework has explicit unresolved criteria; reviewers cannot approve their own protected change where separation is required.

Failure cases: Rubric leakage; reviewer bias; stale approval; fabricated QA; bypassed human decision.

Minimum gates: api-unit, api-scope, browser.

### A-11 - Version bounded harness profiles

Milestone: M2. Depends on: RUN-02, RUN-07, CTX-01, A-02.

Owner: Existing native admission and model policy.

Scope: Define typed presets for fast, research, engineering and high-assurance execution with bounded steps, context, tools, review and budget. Pin configuration at admission.

Acceptance: Preset selection changes only permitted runtime behavior; profiles cannot bypass budget, grants or mandatory checks.

Failure cases: Unsupported model; prompt-based escalation; unlimited steps; incompatible profile change.

Minimum gates: api-unit, api-scope.

### A-12 - Capture scoped visual verification and browser snapshot identity

Milestone: M4. Depends on: CAP-03, QA-01, FND-05.

Owner: Existing browser Workbench and QA evidence.

Scope: Pin browser snapshot refs to page/context generation; invalidate stale elements, collect screenshots and actual viewport/result evidence; support authorized human handoff.

Acceptance: Changing document invalidates stale references; screenshot links exact test and source; no private data/credential export.

Failure cases: Navigation race; stale snapshot; untrusted page instruction; screenshot-only claim of functional correctness.

Minimum gates: api-unit, browser.

### A-13 - Add optional MCP Apps with sandboxed UI

Milestone: M6. Depends on: E-MCP-02, E-INT-05, E-IDN-04.

Owner: Native MCP server and safe UI boundary.

Scope: Negotiate supported interactive resource rendering; sandbox untrusted UI; validate message/action schema and recheck normal native authorization. No arbitrary HTML/JS in the main UI.

Acceptance: One reviewed read-only interactive resource and explicit action proposal work in a supported client; denied action cannot be smuggled through UI messages.

Failure cases: Unsupported extension; cross-origin leak; spoofed approval; unsafe content; stale session.

Minimum gates: api-unit, api-scope, browser.

### A-14 - Build Protocol Studio and conformance playground

Milestone: M6. Depends on: E-MCP-03, E-INT-02, E-INT-03, E-INT-04.

Owner: Existing registry, gateway, readiness and audit views.

Scope: Show supported transport/version matrix, catalog diff, endpoint publish status, redacted request/response and effective permissions. Test requests are bounded and non-effectful by default.

Acceptance: Actual interoperability evidence and explicit unsupported states; playground cannot bypass grants or leak tokens.

Failure cases: False supported badge; stale schema; write executed as probe; cross-tenant trace.

Minimum gates: api-unit, api-scope, browser.

### A-15 - Build scoped Memory Studio and knowledge relationships

Milestone: M7. Depends on: CTX-03, KNW-03, UX-20, E-VER-07.

Owner: Existing knowledge, memory and retrieval owners.

Scope: Expose provenance, timeline, diff, expiry, contradiction and approved consolidation; derive access-filtered relationship graph from existing records. No extra storage engine without measured need.

Acceptance: Revocation/forgetting invalidates retrieval and derived graph; a proposal does not automatically become trusted memory.

Failure cases: Private relationship leakage; stale index; conflicting memory; invented provenance.

Minimum gates: api-unit, api-scope, browser.

### A-16 - Build Agent Arena and company simulation

Milestone: M7. Depends on: E-CI-01, E-CI-03, CTX-04, A-11.

Owner: Existing evaluation suites and isolated preview environment.

Scope: Compare exact Agent/Skill/Prompt/Model/Harness releases on pinned cases and bounded synthetic mission scenarios; record quality, cost, latency and policy failures.

Acceptance: Matched evaluation conditions, independent criteria and required regression gates; simulation cannot call live effectful tools or self-promote.

Failure cases: Incomparable models; missing results; aggregate hides security regression; production data leak.

Minimum gates: api-unit, api-scope, browser, live-model.

### A-17 - Prove reliable mission delivery and English-only publication

Milestone: M9. Depends on: A-05, A-07, A-08, A-09, A-10, A-12, A-13, A-14, A-15, A-16, E-GATE-05, GATE-06.

Owner: Existing integrated release gates and repository checks.

Scope: Exercise user request through approved contract, parallel tasks, interruption, evidence, independent rework, final decision and release; check repository-authored text and reviewed image labels are English. User-authored runtime content is not repository copy.

Acceptance: Exact integrated candidate passes every required check with distinct real model, browser, service and human acceptance evidence; documented limits; no unreviewed locale changes.

Failure cases: Skipped checks; wrong revision; agent claims success without evidence; arbitrary design drift; non-English repository copy.

Minimum gates: plan, docs, api-unit, api-scope, postgres, browser, docker, live-model.

