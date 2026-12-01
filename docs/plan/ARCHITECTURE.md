# Target architecture and ownership

## Preserve the foundation

Keep the existing deployable API, web app, PostgreSQL schema, explicit worker roles and local/server installation modes. LangGraph remains a supporting library where already used. Begin with cohesive modules in the current deployment; extract a separate service only after measured isolation, scaling or operating needs justify it. Do not introduce a new queue/database/vector store/framework solely to make the architecture look larger.

## Product ownership

| Layer | Agentic Company owns | Permitted supporting dependency |
| --- | --- | --- |
| Experience | Request, work, team, output, review and operations journeys | Current React/Vite stack, icons and graph rendering |
| Domain | Work identity, scope, version, decision, accountable owner and history | PostgreSQL and existing ORM/migrations |
| Agent harness | Admission, context, bounded planning/tool loop, stop policy, checkpoints, output validation and cost settlement | Model inference APIs or an explicitly supported local inference endpoint |
| Coordination | Task DAG, assignment, delegation, handoff, cancellation and recovery | Current DB-backed workers and LangGraph checkpoints |
| Tools | Registry, schemas, permissions, budgets, execution receipts, egress and reconciliation | Container/browser engines, ordinary APIs and optional MCP protocol |
| Knowledge | Import, revisions, retrieval policy, citations, memory and forgetting | Existing index first; another index only with measured evidence |
| Improvement | Versioned skills/process proposals, evaluation, controlled activation and rollback | Test/evaluation libraries |
| Operations | Auth/session policy, role boundaries, health, auditing, budgets, backup/restore and release evidence | Docker Compose, IdP in network mode, metrics/trace sinks |

Model providers return inference. They do not own the company's task state, permission policy, memory source of truth or review decisions. External tools perform explicitly authorized capabilities; they do not become a hidden substitute for the native agent lifecycle.

## Runtime relationships

```mermaid
flowchart TD
  UI[Workspace UI] --> API[Authorized domain API]
  API --> DB[(Durable work and decisions)]
  API --> Admission[Native run admission]
  Admission --> Workers[Native worker roles]
  Workers --> Context[Scoped context assembly]
  Workers --> Model[Model inference]
  Workers --> Tools[Permissioned tool broker]
  Workers --> DB
  Tools --> Sandbox[Bounded execution environment]
  Tools --> Effects[Authorized external operations]
  Workers --> Delivery[Versioned deliverables]
  Delivery --> Review[Exact target review]
  Review --> DB
```

This diagram is a target responsibility map. It does not require one process per box or imply that generic versioned deliverables already exist. Existing worker identities and PostgreSQL permissions are preserved unless a reviewed migration changes them.

## Current execution paths

[ACTION_PATHS.md](ACTION_PATHS.md) is a pinned historical source inventory at `0979e820eb7c64723a76a2dd3a3608054b3e7c1b`, not a claim that the current develop tree is identical. Subsequent native additions include RUN-01 run inspection, API-01 action readiness and the scoped Work summary slice. Before adding abstractions, inspect the current develop implementation and tests alongside that historical authority map.

- Manual tasks, draft missions and saved Assistant intake remain useful without a model. Native reply has a separate exact start/preflight path.
- Registry-backed chat, confirmed planning and production advisory reuse `ModelRunRow`, reservations, per-call receipts and current Project bindings. Retained no-confirmation planning and environment-configured patch generation bypass that admission chain today; their timeout/attempt bounds are not workspace spend enforcement. OPS-01 must close or explicitly constrain those exceptions without a second ledger.
- Native advisory dispatch, bounded code proposal/application and functional QA are distinct execution families. Shared inspection must identify the actual family and supported controls. It must not turn advisory dispatch into a universal executor.
- Research-brief Markdown export, managed artifact bytes and typed task reports already exist. Generic immutable document revisions and exact document decisions are additive work. Existing effect-specific review routes remain authoritative.

The current policy response's `enforcement_available: false` is not evidence that priced chat/advisory reservations are absent. Conversely, those reservations do not establish coverage for the direct planner/patch paths or verify provider invoices.

## Native run lifecycle

Use one shared **inspection envelope** around the existing run families before attempting a shared executor. A chat response, mission plan, code job and QA job may retain different engines and tables. Their projection identifies the underlying kind and ID, supported controls, status, reason, pinned inputs, output references and settlement. Only the owner of a concrete run kind may mutate that run.

The target contract for each inference-capable family is: at admission, resolve the actor and scope, authorize all referenced records, pin applicable agent/model/skill/context versions, check per-call and aggregate limits, reserve capacity and record a request identity. At dispatch, revalidate mutable authorization and configuration revisions. Within the bounded loop, checkpoint before/after material steps and record tool receipts and model-call usage. At a decision boundary, persist a proposal and wait for the matching authorized action. At completion, validate actual outputs and settle known usage. An uncertain external or provider outcome enters explicit inspection/reconciliation; it is not a retry hint. The current-path inventory identifies which portions already exist and which direct paths still require convergence.

Default policy changes are versioned and do not retroactively expand a running grant. The current chat limit and delegation limit are measured baseline facts, not a mandate to raise them. Any new configurable limit has a server-enforced maximum, tested exhaustion behavior and an evaluated reason to increase it.

## Domain model extensions

Reuse Workspace, Project, Goal, Agent profile, Conversation, Mission, Task, model run, tool grant, source revision, memory record, work report, managed artifact and existing review entities.

Proposed additions should be small and additive:

- A **delivery record** groups an actual output with immutable revisions and scoped provenance. It references existing managed storage and supported media instead of duplicating files.
- An **action-readiness projection** composes existing authority for one action and scope. It is not a new permission engine or authorization token.
- A **run projection/event cursor** normalizes inspectable facts across known run families without rewriting their state machines.
- A **routine definition/version** pins a reviewed process and trigger policy; each occurrence materializes ordinary native work with a deterministic identity.
- A **collaboration message/reference** belongs to authorized work; visibility does not make a comment an instruction with execution authority.
- An **evaluation case/result** pins scenario, skill/process/model/configuration and evidence, so candidates can be compared honestly.

Resolve concrete schema/API additions in the contract checkpoint, then implement one migration per bounded change. Never introduce an all-purpose JSON table that bypasses existing scope constraints. Never infer tenant isolation from separate filesystem directories.

Delivery scope and byte access must agree. Current managed artifacts distinguish private owner access from explicit workspace sharing. A new delivery linked to a Project must not acquire implicit workspace sharing, and a delivery-only Project check cannot protect bytes still available through a broader artifact route. First-slice document contracts must reuse supported visibility or deliberately extend the underlying authorization with the same scope tests.

## Context and retrieval

Compose explicit request, relevant authorized source revisions, selected memory, recent conversation and bounded summaries under a deterministic token budget. Keep origin, revision and truncation/compaction decisions inspectable. Do not send a whole workspace by default. Revoked or deleted source access invalidates future retrieval and stale caches; historic evidence follows its explicit retention/access policy. Memory writes are accountable versioned operations; generated text cannot silently make itself trusted instruction.

Retrieval quality is evaluated with pinned synthetic questions, expected references and forbidden distractors. Add semantic/vector search only if the baseline misses documented retrieval needs and the chosen implementation passes isolation and lifecycle tests. This is a decision checkpoint, not an invitation for each small task to choose a different retrieval stack.

## Effectful tools and recovery

Extend the existing registry. Every tool declares input/output schema, access scope, effect class, budget/timeout/result bounds, credential purpose, idempotency or reconciliation contract, and version. Read tools can retry only within their policy. Staged writes create reviewable proposals. Protected writes require exact target/action-bound authority; previously granted valid authority should not cause repeated generic approval prompts.

Cancellation means preventing later supported steps and recording the confirmed state. It cannot retract a request already delivered to another system. A checkpoint does not prove an external action did or did not happen. No plan claims exactly-once execution across arbitrary external systems; use durable intent, deduplication and outcome reconciliation.

## UX integration

The same authoritative records power UI controls and Assistant actions. Mission detail presents real deliverables when available, otherwise the plan/current step and actionable blocker. Home organizes attention by the next useful action. Team presents a specialist's role and supported readiness rather than a decorative live avatar. Diagnostics open from the same task/run/output identity.

Public English UI remains the default. User-authored mixed-direction content is preserved. Full Persian localization is a separate product decision; the current user's language does not by itself authorize replacing all public product copy.

## Extensibility boundary

The base system supports the native execution path without Hermes, OpenClaw, Agent Zero, a separate AgentOS, Hatchet or a hosted agent-control product. Optional external business tools can be added through the native registry. Runtime adapters and importing third-party executable skills are out of this roadmap's required scope. If later requested, evaluate them independently for capability, maintenance and licensing rather than weakening native ownership.
