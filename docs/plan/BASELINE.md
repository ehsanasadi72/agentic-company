# Baseline and gap inventory

## Current branch checkpoint (2026-12-01)

The inventory below is a historical source review, originally grounded in the design reference at a91815ff and the development head 880b5ca. It must not be read as a current checkout or as proof that every listed path has been retested. The native implementation and workspace recovery were subsequently integrated into develop; the tested application candidate is f78b146, and the consolidated branch checkpoint is e5321fc. The published main history is also preserved in the develop ancestry while main remains the release branch. New implementation work starts from the exact current develop head. Historical feature/design refs are fast-forwarded to the consolidated develop commit and are not active task bases.

The current task acceptance source remains docs/plan/progress.json plus docs/plan/program-progress.json. The 171-card M0-M9 mapping does not change merely because branches or documents were integrated.

## Provenance and confidence

The execution checkpoint is [FND-01: baseline delta](BASELINE_DELTA.md). It resolves the reviewed source, feature, recovery and development revisions separately and identifies the next implementation branch. The historical inventory below remains source evidence for its original revision; later checks do not silently replace it.

This package reviewed the source at `a91815fffd0259341eccabc9c007e3706dfc2cb8` on `design/workspace-experience-v2`. The observed `develop` head was `880b5ca27406ac1ea3d6b353f4c8e9d441aade87`. The design branch includes the existing documentation, project-local skills and synthetic reference. The historical recovery input is the later Codex feature head `55fdb1c4629b6f0fc5b1eb37fd926e4d67e6d10e` on `feat/workspace-first-work`. The feature and design branches diverged from `751d8cc1719d55b449da1f874969a9931533a3e7`: feature is five commits ahead and one behind the design branch. Its missing ecosystem document is the unmerged design-only commit, not evidence of deliberate deletion. Application changes must still be compared with the chosen integration branch before each assignment.

The inventory below is **source inspection**, supported by named implementation and test files. The supplied screenshots establish visible layout problems in their captured state. Neither source inspection nor screenshots prove that a particular private deployment passes its runtime, provider, IdP, recovery or usability checks. The planning pass does not rerun every existing acceptance suite.

Public source links: [pinned tree](https://github.com/ehsanasadi72/agentic-company/tree/a91815fffd0259341eccabc9c007e3706dfc2cb8), [architecture](https://github.com/ehsanasadi72/agentic-company/blob/a91815fffd0259341eccabc9c007e3706dfc2cb8/docs/ARCHITECTURE.md), [API dependencies](https://github.com/ehsanasadi72/agentic-company/blob/a91815fffd0259341eccabc9c007e3706dfc2cb8/apps/api/pyproject.toml), [web dependencies](https://github.com/ehsanasadi72/agentic-company/blob/a91815fffd0259341eccabc9c007e3706dfc2cb8/apps/web/package.json).

## Existing foundation versus target work

Paths below are repository-relative. They are entry points for code review, not a claim that one file contains the entire subsystem.

| Area | Source-backed baseline | Actual extension required | Entry points |
| --- | --- | --- | --- |
| Native chat execution | A bounded native model/read-tool loop exists; the reviewed chat limit is four model calls, with durable per-call accounting and repeated-call stopping | Unify inspectable run control, action-specific readiness and bounded policy across supported native paths; prove interruption behavior | `chat_dispatch.py`, `chat_admission.py`, `model_run_calls.py`, `model_tool_step.py` |
| Planning and orchestration | LangGraph and PostgreSQL checkpoint dependencies exist; the planning graph is a planner node plus database orchestration | Compose supported planning/execution contracts and durable step lifecycle; avoid replacing the stack for a graph editor | `mission_graph.py`, `mission_worker.py`, `checkpoint_schema.py` |
| Task execution | Native task, mission, advisory, delivery, interaction and code/QA workers already exist; `task_dispatcher` is explicitly advisory dispatch | Separate native capability families and route work to supported execution; general outputs need a delivery contract | `task_dispatcher.py`, `mission_task_worker.py`, `task_delivery_worker.py`, `task_interaction_worker.py` |
| Delegation | Durable bounded delegation, a reviewed hop limit of three, and checked child-return receipts already exist | Add understandable collaboration views, scoped task discussion and consistent failure/next-actor projections | `task_interactions.py`, `collaboration_worker.py`, `mission_coordination.py` |
| Models and spending | Profiles/bindings, capacity, price revisions, reservations and settlement exist | Better setup UX, compatibility evidence, per-mission limits and accountable optional model routing; no silent expensive fallback | `model_profiles.py`, `model_budget_policy.py`, `model_run_results.py` |
| Native tools | Typed schemas, grants, version checks and receipts exist; five native read tools and one staged write were found | Extend the registry with explicitly supported tools and effect semantics; do not expose a universal unbounded shell | `tool_registry.py`, `tool_grants.py`, `tool_invocation.py` |
| MCP | Operator-approved stateless HTTPS catalog discovery exists | Credential lifecycle, pinned-schema native read invocation and later effect-specific writes; discovery is not execution | `mcp_registry.py`, `external_operation_models.py`, `docs/MCP_READ_OPERATION.md` |
| Knowledge | Import/index/search, immutable revisions, provenance, citation checks, revocation and lifecycle code exist | Improve contextual selection, retrieval evaluation, incremental import and capacity/retention behavior | `knowledge_sources.py`, `knowledge_search.py`, `knowledge_citations.py`, `knowledge_import_jobs.py` |
| Memory and context | Owner-controlled versioned memory, search, summary, context preview and pinned references exist | Explicit context budgeting and robust compaction/retrieval guarantees; improve inspectability and forgetting semantics | `memory_records.py`, `memory_summary.py`, `context_preview.py`, `conversation_context.py` |
| Skills and improvement | Versioned skills, activation/restore, proposals and specialized process evaluations exist; ordinary Skill Builder only establishes schema/hash validity, not behavioral performance | Expand real behavioral evaluation beyond the reviewed two-scenario `visual-intake-v1` evaluator; compare candidate revisions before activation | `skills_api.py`, `skill_improvements.py`, `process_evaluations.py`, `runtime_prompt_skills.py` |
| Workspace and organization | Workspaces/projects/goals, agent profiles, relationships, templates and upgrades exist | Make agent setup normal and discoverable; improve team/accountability and membership lifecycle | `organization.py`, `organization_templates.py`, `team_template_upgrade.py`, `goals.py` |
| Automation | Goal schedules already create idempotent UTC check-in tasks | General reviewed routines, scoped triggers, concurrency/catch-up policies and per-run budgets; preserve existing schedule semantics | `goal_schedules.py`, `goal_schedule_worker.py` |
| Artifacts and QA | Managed artifacts, work reports, patch/evidence and independent functional QA exist | General immutable document/output revisions and authorized delivery projection; keep acceptance scopes separate | `managed_artifacts.py`, `task_work_reports.py`, `mission_delivery.py`, `qa_evidence.py` |
| Sandbox | Offline Docker workbench supports terminal inspection and static sanitized HTML browser screenshots; functional QA has separate receipts | Deliberately add controlled network/browser capabilities if required, with brokered credentials and effect policy | `worker.py`, `mission_executor.py`, `qa_worker.py`, workbench scripts |
| Frontend | React 19, TypeScript, Vite, shared tokens/primitives, custom scoped routes, graph libraries, keyboard/browser smoke tooling exist | Production recomposition and visual refinement, not a second app or token-only repaint | `App.tsx`, `WorkspaceView.tsx`, `ui/Primitives.tsx`, `routes.ts` |
| Home and Work | Independent request states, task projections, server filters/cursors, List/Board and return row/scroll restoration exist | Useful hierarchy, compact filtering, next-action composition and retained context | `WorkspaceDashboard.tsx`, `WorkInbox.tsx`, `workBoard.ts` |
| Assistant | Native private threads, attachments, typed actions, preflight hashes, history and unknown-run inspection exist | One understandable conversation/request flow, responsive context panels and actual output presentation | `ConversationsPanel.tsx`, `AssistantFlow.tsx`, `ConversationReadiness.tsx` |
| Authorization | OIDC, roles, CSRF, session revocation, audit and explicit route inventory exist, with substantial security tests | Invitations/directory, retention, role-specific CI evidence and real deployment acceptance | `security.py`, `authorized_routes.py`, `oidc.py`, `test_security.py`, `test_db_roles_postgres.py` |
| Operations | Compose modes, migration/upgrade, least-privilege roles, reports/watch alerts and quiesced backup/restore exist | Wire existing deep smoke into appropriate CI/release gates; add operational objectives, telemetry and rotation evidence | `scripts/deploy.py`, `scripts/smoke_private_server.py`, `docs/OPERATIONS.md` |
| Release | API/script/web CI, clean Local seed/idempotence, image SBOM and provenance already exist | Skip-aware evidence, scans/signature verification, broader fixture jobs and exact-revision release packet | `.github/workflows/ci.yml`, image workflows, `scripts/verify_candidate.sh` |

Unqualified Python implementation names above are under `apps/api/agentic_company/`; Python tests are under `apps/api/tests/`. Unqualified TS/TSX basenames are under `apps/web/src/`. Explicit paths keep their stated roots.

Budget nuance: transaction-bound reservations are implemented. This must not be generalized into every public budget-policy promise: the inspected policy includes an `enforcement_available: false` distinction. The execution-revision [action inventory](ACTION_PATHS.md) traces actual admission paths and the retained direct planner/patch exceptions. OPS-01 reconciles the policy projection and those paths without erasing enforced ledgers or claiming provider-invoice verification.

## Execution-revision action inventory

FND-04 inspected application source at `0979e820eb7c64723a76a2dd3a3608054b3e7c1b`, the recovery head recorded by FND-01. The later foundation documentation commits do not change these application paths. [ACTION_PATHS.md](ACTION_PATHS.md) is the authoritative route → authority → admission → worker → receipt mapping for implementation; it preserves the historical design inventory above rather than silently updating its provenance.

| Verified current fact | Implementation consequence |
| --- | --- |
| Manual task creation and saving an Assistant request are database operations; native reply is a separate exact start operation. | Model readiness must not disable saving manual work. Saved and dispatched states stay distinct. |
| Confirmed mission plans and production advisory use existing model reservations; no-confirmation legacy planning and patch drafting retain direct environment-model graphs exposed in Compose. | Keep per-path budget truth. Reuse the native ledger when closing the exceptions. |
| Production `collaboration_worker.main` explicitly uses the model-worker bridge even though its helper has a retained direct-call default. | Do not incorrectly classify default production advice as bypassing priced admission. |
| Owner-scoped research-brief export already creates real Markdown and a content hash after current citation/context and settlement checks. | Reuse that capability; add persisted immutable delivery grouping/revisions and exact document review where absent. |
| Generic managed artifacts support owner/private and explicit workspace visibility. A Project link does not create a Project-only artifact access policy. | Do not implicitly share private Assistant output or enforce a delivery-only restriction that the artifact download route would bypass. |
| Chat run state events and supported cancellation already exist. Review APIs distinguish plan, advisory, applied code and functional QA. | Shared run/delivery projections preserve concrete versions and supported controls; they cannot invent universal resume or generic approval. |

This update is source evidence. It does not claim that provider, browser, restricted-role database, recovery or live deployment acceptance executed during FND-04.

## Concrete gaps to address first

1. **Experience fragmentation.** The screenshots show repeated framing, nested cards, technical setup detail in the main path, multiple entry forms, and too little emphasis on actual work/output. Existing navigation expansion and useful controllers should be reused while the composition changes substantially.
2. **A general delivery surface.** Existing evidence is strong around code and task reports; a document-first mission needs actual authorized output records, immutable revisions and scoped review semantics. A static release-brief mockup cannot fill this gap.
3. **Cross-surface readiness.** Exact conversation preflight exists. Home and Agent Studio need a small redacted action-specific projection, not another independent policy engine or a global Ready badge.
4. **Consistent native lifecycle.** Several native paths already work differently. Shared inspection/control projections must preserve their distinctions and supported capabilities, and interruption/retry must not duplicate effects.
5. **Evidence quality.** The reviewed `scripts/evaluate_platform.py` accepts subprocess return code zero as fixture PASS, unlike the stricter passed-count check in `eval_harness.py`. An all-skipped pytest case can therefore be misreported. Fix this before treating a green report as a release gate.
6. **Existing deep gates are underused.** `smoke_private_server.py` already creates disposable stacks and exercises isolation, restart and restore. It is not invoked by the reviewed default CI. Role-specific PostgreSQL checks also need their explicit URL fixtures.

## Inventory update rule

FND-01 records changes since this baseline, the actual execution commit, and the chosen supported deployment. Each implementation card updates the relevant capability record with implementation status and evidence separately. Do not label a capability missing because it is hard to discover in the UI, and do not label it production-ready because a Python module exists.

## Recovery feature delta

The Codex feature adds the expanded workspace shell, green semantic palette, Home composition and private Assistant Project-context handoff. The backend validates active same-workspace context and fingerprints it for replay. This selection is background for the Assistant request, not a guarantee of Project task placement, execution scope, source grants or budget binding. Existing task creation retains its own contract.

The recovery batch restores the supplied Home composition, simplifies Work filters without replacing the controller, and exposes current-plan task advice and work reports through existing endpoints. The result surface is not the future immutable generic-delivery model. See [the recovery record](../design/RECOVERY.md) for implemented scope and evidence; none of the broader native-platform cards becomes done merely because this batch builds.
