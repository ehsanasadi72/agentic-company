# Agentic Company

## Product design program — planned 2026-12-07

The owner has requested a comprehensive UI/UX and brand-quality redesign. The [detailed product design program](docs/design/next/README.md) records **12 phases, 64 future source-development cards and 12 Codex gates**, covering **32 screen contracts, 16 end-to-end journeys and 24 shared component contracts**. It includes a source/screenshot audit, information architecture, proposed tokens, content/state rules, four static visual blueprints and updated repository design skills with bounded implementation packets. [Start with the roadmap](docs/design/next/ROADMAP.md). All future implementation entries are planned / NOT_RUN; this package changes design guidance, not the production UI or existing acceptance. Historical FND-05 evidence and [issue #114](https://github.com/ehsanasadi72/agentic-company/issues/114) remain intact. The original 171-card denominator is unchanged.

## Native Memory expansion — planned 2026-12-07

The [complete Native Memory program](docs/plan/memory/README.md) records 14 phases, 80 development cards and 14 separate Codex acceptance gates, informed by Hindsight, Mem0, Zep/Graphiti, Letta, Cognee and GBrain. It includes architecture, exact implementation contracts, dependency-aware cards, a machine-readable catalog/ledger and an [agent execution guide](docs/plan/memory/AGENT_EXECUTION_GUIDE.md). All new cards are planned; no new implementation or acceptance is claimed. This supplemental work breakdown preserves the original 171-card denominator and historical evidence. Implementation is explicitly paused while the original M0–M9 program continues; do not activate any MEM card without a new owner assignment.

## Execution snapshot — 2026-12-06

Derived from program.json and both progress ledgers. **Done** means accepted evidence. *Development coverage is the share of accepted or in-progress cards; it is not the percentage of finished implementation.*

| Milestone | Total | Done | In progress | Not started | Untracked | Development coverage* | Accepted |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 — Foundation | 14 | 12 | 2 | 0 | 0 | 100.0% | 85.7% |
| M1 — Workspace UX | 11 | 3 | 7 | 1 | 0 | 90.9% | 27.3% |
| M2 — Verified Execution | 36 | 12 | 23 | 1 | 0 | 97.2% | 33.3% |
| M3 — Team & Identity | 19 | 7 | 10 | 2 | 0 | 89.5% | 36.8% |
| M4 — Automation | 15 | 0 | 13 | 2 | 0 | 86.7% | 0.0% |
| M5 — Workspace GitOps | 18 | 4 | 12 | 0 | 2 | 88.9% | 22.2% |
| M6 — Protocols & Ecosystem | 18 | 0 | 17 | 0 | 1 | 94.4% | 0.0% |
| M7 — Evaluation & Memory | 12 | 0 | 11 | 0 | 1 | 91.7% | 0.0% |
| M8 — Production Readiness | 23 | 4 | 16 | 3 | 0 | 87.0% | 17.4% |
| M9 — Release & Adoption | 5 | 0 | 2 | 3 | 0 | 40.0% | 0.0% |
| **Total** | 171 | 42 | 113 | 12 | 4 | 90.6% | 24.6% |

- [Native Task continuation and compact regression results](docs/acceptance/task-continuation-20261207.md): migration and restricted role checks pass, as do the original compact browser selectors. Integrated API validation of PRs #148 and #149 is blocked by #150. Acceptance remains 42/171.
- [Compact Assistant and contract validation](docs/acceptance/compact-thread-20261207.md): both original mobile regressions pass. UX-02, A-04 and ORG-01 have independently reproduced open defects. Acceptance remains 42/171. Subsequent source-only corrections for #114 and #145–147 are tracked in the [Codex follow-up](docs/plan/CODEX_COMPACT_CONTRACT_ROLE_FOLLOWUP_20261207.md); validation remains open.

- DEL-03, RUN-04 and RUN-05 accepted and merged through [PR #136](https://github.com/ehsanasadi72/agentic-company/pull/136). [PR #138](https://github.com/ehsanasadi72/agentic-company/pull/138) integrates the Workspace-first source-lock correction for A-03 (#137); [PR #139](https://github.com/ehsanasadi72/agentic-company/pull/139) integrates the UX-02 zoom/reflow correction (#114). A-03 passed exact-source validation. UX-02 remains open; the targeted narrow-heading and compact Assistant source correction has a [Codex handoff](docs/plan/CODEX_UX02_COMPACT_THREAD_HANDOFF_20261207.md) for exact-candidate verification. [Validation results](docs/acceptance/source-lock-reflow-20261207.md). RUN-06 has a bounded text-only same-attempt continuation source candidate; acceptance remains open. See [development contract and validation assignment](docs/plan/RUN06_TASK_CHECKPOINT_CONTINUATION.md). [Validation and per-check results](docs/acceptance/contract-input-20261207.md).
- Accepted completion: **42/171 (24.6%)**. Development coverage: **155/171 (90.6%)**. [Current program ledger](docs/plan/PROGRAM_ROADMAP.md).
- Accepted A-11, KNW-03 and E-VER-05 after bounded harness, federated Work search and atomic Agent/Skill ref checks on both database engines. [Dependency-ready evidence](docs/acceptance/dependency-ready-20261206.md).
- Accepted RUN-07, E-IDN-02 and E-VER-03. Both databases passed the three-scope quota matrix, native Task rework and authority checks, and scoped model, identity and revision validation. [Integrated checkpoint](docs/acceptance/final-integrated-20261206.md).
- Accepted KNW-02, RUN-02 and RUN-03. Verified bounded import, exact reviewed admission, delegated leaf authority, ordered native read receipts, and accounting on both database engines. RUN-04 and RUN-05 have since been accepted in PR #136; RUN-06 remains open. [Lifecycle evidence](docs/acceptance/native-lifecycle-20261206.md).
- Accepted GATE-00, A-02, KNW-01, E-IDN-01, E-VER-01 and E-VER-02 in the scoped validation pass. [Native gates and parallel acceptance](docs/acceptance/native-gates-20261206.md).
- Parallel validation accepted E-FND-02, E-FND-03, CTX-01, TOOL-01, ORG-02 and ORG-04. The PR #111 regressions passed on SQLite and PostgreSQL. FND-05 accepted the current Work layout after the owner approved the comparison and the required checks passed. [UI/UX refinement issue #114](https://github.com/ehsanasadi72/agentic-company/issues/114) retains mobile and broader design follow-up. RUN-06 retains its predecessor gates. [Exact acceptance and owner handoff](docs/acceptance/parallel-20261206.md).
- M9: **2/5** cards started (40.0% canonical source coverage; 2/2 source-bearing release cards). [PR #95](https://github.com/ehsanasadi72/agentic-company/pull/95) adds exact-candidate inspection, user/upgrade/release contracts and the [final Codex handoff](docs/plan/CODEX_FINAL_HANDOFF.md). Three final evidence gates and remaining M2–M8 implementation gaps are open. See [M9 status](docs/plan/M9_IMPLEMENTATION_STATUS.md). No release, build or acceptance is claimed.
- M8: **20/23** cards started or accepted (87.0%). The scoped process-role, private recovery, authorization and disposable Keycloak checks passed. Resource controls, further recovery scenarios and production-specific evidence remain open. [M8 status](docs/plan/M8_IMPLEMENTATION_STATUS.md).
- M0/M1 have scoped acceptance records for the mission evidence contract, resource ownership and Work summaries. The core foundation gate is accepted. The integrated Workspace and ecosystem foundation gates remain open. [Implementation status](docs/plan/IMPLEMENTATION_STATUS.md).
- M2: **35/36** cards started or accepted (97.2%). Scoped references for existing reports, patches, research and QA passed DEL-01. Typed delegation and the integrated native delivery journey remain open. [Work-output acceptance](docs/acceptance/m2-work-outputs.md).
- [PR #113](https://github.com/ehsanasadi72/agentic-company/pull/113) adds a bounded, explicitly confirmed Local advisory ready-wave endpoint and claim fences (DEL-04/A-07). Native execution, typed/OIDC waves and acceptance remain open. [Codex handoff](docs/plan/CODEX_M2_READY_WAVE_HANDOFF_20261206.md).
- M3: **17/19** cards started. [PR #58](https://github.com/ehsanasadi72/agentic-company/pull/58) adds independent Knowledge result pagination to Work search, reusing the existing bounded ranking with live exact-citation and scope revalidation; PR #57 adds exact document navigation. Privileged managed roles, active directory refresh, queued/workload revocation, actual credential issuance and remaining UX remain open.
- M4: **13/15** cards started (86.7% canonical; 13/13 implementation-bearing cards, excluding GATE-04 and AUTO-06 verification). [PR #65](https://github.com/ehsanasadi72/agentic-company/pull/65) adds occurrence, attention, Workbench, MCP and multi-file source work. [PR #66](https://github.com/ehsanasadi72/agentic-company/pull/66) adds a second reviewed conditional Staging draft field operation. [PR #91](https://github.com/ehsanasadi72/agentic-company/pull/91) adds exact owner-confirmed native occurrence admission, live pre-send checks and UI. [PR #92](https://github.com/ehsanasadi72/agentic-company/pull/92) adds opt-in bounded automatic schedule admission with immutable explicit provider-spend consent. Independent output publication, real provider/worker evidence and wider routine profiles remain open.
- M5: **16/18** cards started (88.9% canonical; 16/16 implementation-bearing cards, excluding E-GATE-01/02). [PR #64](https://github.com/ehsanasadi72/agentic-company/pull/64) adds release candidates, provenance and portable reference manifests. [PR #67](https://github.com/ehsanasadi72/agentic-company/pull/67) adds a dedicated offline local Git bridge, verified object proof, native preview and unprotected-branch import. Runtime activation, cross-workspace content portability, wider resource coverage and acceptance remain incomplete.
- M6: **17/18** cards started (94.4% canonical; no accepted cards). [PR #69](https://github.com/ehsanasadi72/agentic-company/pull/69) transfers exact bounded registry metadata, dependency lock/upgrade preview and inert native Skill archive primitives. Native authorized discovery, quarantine persistence, reviewed installation, and protocol adapters remain open. See [M6 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M6_IMPLEMENTATION_STATUS.md) for all 18 cards and Codex handoff.
- M6 A2A/ACP/UI: PRs [#79](https://github.com/ehsanasadi72/agentic-company/pull/79), [#80](https://github.com/ehsanasadi72/agentic-company/pull/80), and [#81](https://github.com/ehsanasadi72/agentic-company/pull/81) add scoped A2A status/peer quarantine, exact native ACP proposal bridge, A2UI and MCP Apps review surfaces. All 15 implementation-bearing M6 cards now have substantive partial source; both optional protocol assessments are documented. E-GATE-03 is unaccepted; remaining development and Codex checks are listed in [M6 status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M6_IMPLEMENTATION_STATUS.md).
- M6 follow-up: [PR #82](https://github.com/ehsanasadi72/agentic-company/pull/82) adds immutable OpenAPI native read-grant provenance, transactional CloudEvents operator-pull outbox and routine release registry metadata. No new acceptance; automatic remote delivery and broader remaining M6 integration are not claimed.
- M6: [PR #86](https://github.com/ehsanasadi72/agentic-company/pull/86) adds scoped MCP OAuth resource discovery and database-backed hashed App sessions; broader runtime integration and conformance remain open. Counts unchanged.
- M7: **11/12** cards started (91.7% canonical; no accepted cards). [PR #89](https://github.com/ehsanasadi72/agentic-company/pull/89) adds exact evaluated Skill improvement staging, native change provenance and independent review/activation fences. [PR #88](https://github.com/ehsanasadi72/agentic-company/pull/88) adds immutable per-turn reviewed extractive compaction integrated into native admission, dispatch and context inspection. [PR #87](https://github.com/ehsanasadi72/agentic-company/pull/87) adds exact versioned visual and writing/research Skill evaluation suites and matched native Run comparison. [PR #84](https://github.com/ehsanasadi72/agentic-company/pull/84) adds source-bound private memory proposals, exact owner accept/edit/reject, native memory provenance revalidation, visible relationships, timeline and diff. [PR #83](https://github.com/ehsanasadi72/agentic-company/pull/83) adds versioned native candidate evaluation, dependency impact, isolated synthetic comparison and shadow cohort, independent gate and configuration review UI. Real model/functional/runtime evidence remains open. See [M7 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M7_IMPLEMENTATION_STATUS.md).
- M6 registry integration: [PR #71](https://github.com/ehsanasadi72/agentic-company/pull/71) adds exact reviewed private release metadata and preview-bound native candidate installation; no activation or new acceptance. Counts unchanged.
- M6 Agent Skills portability: explicit conservative named-directory ZIP profile, strict frontmatter parsing, raw provenance, independently reviewed pending advisory import and deterministic export (0136). Broader compatibility, retention and UI remain open. No new acceptance.
- M6 Skill package integration: [PR #72](https://github.com/ehsanasadi72/agentic-company/pull/72) adds persistent quarantine, exact independent import review and pending native Skill provenance; no script execution, activation or acceptance. Counts unchanged.
- M6 inbound MCP: [PR #73](https://github.com/ehsanasadi72/agentic-company/pull/73) adds exact service-grant tools/resources/prompts and a bounded JSON-only endpoint. No new acceptance.
- M6 outbound MCP: [PR #74](https://github.com/ehsanasadi72/agentic-company/pull/74) adds opt-in isolated same-session catalog/read lifecycle without retry or fallback. No new acceptance.
- Development integration: [PR #55](https://github.com/ehsanasadi72/agentic-company/pull/55), [PR #56](https://github.com/ehsanasadi72/agentic-company/pull/56) and [PR #57](https://github.com/ehsanasadi72/agentic-company/pull/57) target develop; neither M2 nor M3 is declared code-complete or release-ready. See [M2 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M2_IMPLEMENTATION_STATUS.md), [M3 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M3_IMPLEMENTATION_STATUS.md) and their Codex handoffs. Tests, builds, deployment and acceptance remain Codex-owned.

**Build. Run. Govern. Evolve.**

A self-hosted, native-first workspace for building and operating an agentic organization. Define an outcome, organize specialists, delegate scoped work, inspect evidence and review the exact result. A fluent completion report is not proof of completion.

[Quickstart](#try-the-candidate-locally) · [Capabilities](docs/FEATURES.md) · [Architecture](docs/ARCHITECTURE.md) · [Roadmap](docs/plan/PROGRAM_ROADMAP.md) · [Contributing](CONTRIBUTING.md)

![Agentic Company target architecture](docs/assets/program-architecture.svg)

*Target architecture, not a deployed topology or a claim that every capability is available.*

## Product at a glance

| Build | Run | Govern | Evolve |
| --- | --- | --- | --- |
| Workspaces, Projects, Goals, Agent profiles and Skills | Assistant conversations, Tasks, Missions and bounded native execution | Scope, model budgets, exact reviews, provenance and audit | Target: versioned workspace configuration, evaluation, memory and controlled releases |

Agentic Company owns the work lifecycle and authority. Models provide inference; tools provide explicitly authorized capabilities. Neither an external agent framework nor a protocol adapter owns the native work state.

## Project status

**Development branch:** [`develop`](https://github.com/ehsanasadi72/agentic-company/tree/develop). The reviewed Workspace, native-platform and design-reference histories are consolidated here. The published main release line is also preserved in this branch's ancestry; main remains the release branch. Use develop for all new implementation and local candidate builds.

**Alpha candidate — not production-ready.** The published alpha and active development candidate have different capabilities. The following is the historical 2026-12-02 checkpoint; use the execution snapshot above for current counts. At [`a51dd48`](https://github.com/ehsanasadi72/agentic-company/commit/a51dd48d1fe371361c3c6c5078c96f36bdf9cab4) on 2026-12-02, the canonical program records **8/171 accepted cards (4.7%)**. The P0-priority subset contains 52 cards: 8 done, 12 in progress and 32 not started; this is a priority slice, not an additional denominator. M0/M1 coding and contract-documentation deliverables are 100% implemented; 16 M0/M1 cards remain in progress pending acceptance evidence. M2 development includes the internal TOOL-01 capability-bundle resolver ([PR #35](https://github.com/ehsanasadi72/agentic-company/pull/35)) and the first CTX-01 context-manifest projection ([PR #36](https://github.com/ehsanasadi72/agentic-company/pull/36)). [PR #37](https://github.com/ehsanasadi72/agentic-company/pull/37) adds the scoped DEL-01 output collection and native Run references. [PR #38](https://github.com/ehsanasadi72/agentic-company/pull/38) integrates TOOL-01 with the private conversation RUN-02/RUN-03 admission and sequential dispatch path. [PR #40](https://github.com/ehsanasadi72/agentic-company/pull/40) adds CTX-01 per-call provenance and authorized private Run context inspection, including subsequent tool receipts. CTX-01 also adds current-source reauthorization for exact Task consultation Runs; DEL-01 production code is present. Validation of the native context implementation remains pending. All five M2 cards remain in progress in the acceptance ledger. [PR #39](https://github.com/ehsanasadi72/agentic-company/pull/39) adds the M3 ORG-04/ORG-05 invitation lifecycle and existing administration/acceptance UI; their acceptance remains pending. [PR #48](https://github.com/ehsanasadi72/agentic-company/pull/48) corrects the UX-07 private-draft session boundary; [PR #50](https://github.com/ehsanasadi72/agentic-company/pull/50) preserves the SQLite mission-outcome view during migration 0104. Both remain in progress pending Codex evidence.

- **Available in Local:** workspace creation, Projects, task owners and prerequisites, versioned Knowledge and a keyless sample.
- **Requires configuration:** Assistant replies and consultations with an assigned model, capacity, pricing and budget; existing native work and review paths.
- **Development candidate:** recovered Home/Work/Mission experience, native run inspection, evidence accounting, a shared Home/Work/Team Work summary, the shared Home/Assistant request composer, a workspace command menu and short-lived action readiness with next-step guidance. PR [#33](https://github.com/ehsanasadi72/agentic-company/pull/33) integrated the initial M0/M1 candidate; [PR #34](https://github.com/ehsanasadi72/agentic-company/pull/34) completes the remaining coding and contract-documentation deliverables and is merged into develop. Acceptance gates remain pending Codex validation and visual review.
- **Experimental:** network/OIDC deployment, workspace administration and approved MCP catalog discovery. Live identity/provider and production acceptance require separate evidence.
- **Planned:** generic mission contracts and immutable reviewed delivery, full native registries, Workspace GitOps, protocol adapters, controlled automation and evaluation.

See the [capability inventory](docs/FEATURES.md), [public readiness](docs/PUBLIC_READINESS.md) and [branch integration record](docs/plan/INTEGRATION.md). See the [M0/M1 implementation status](docs/plan/IMPLEMENTATION_STATUS.md) for the separation between code completion and acceptance. Historical CI and Documentation runs do not substitute for exact-head M0/M1 validation. Codex owns the current API, scope, PostgreSQL, browser and build evidence.

## Try the candidate locally

Start on Linux x86-64 with Git, Docker Engine with Compose 2.24 or later, Python 3.12 or later, and Make.

```bash
make local-init
make local-doctor
make local-up
make local-smoke
python3 scripts/demo_workspace.py
```

Open the printed **Sample tasks** link. The fictional workshop project includes an invitation draft in Knowledge, a review task assigned to you, and a follow-up that waits for your review. Run `make local-down` to stop the services and keep the data.

For a software example, seed a preview release project with `python3 scripts/demo_workspace.py --scenario software`. Its release notes task waits for recorded API health evidence. Both examples can share the same Local workspace.

[Deployment and troubleshooting](docs/DEPLOYMENT.md) · [Workspace walkthrough](docs/WORKSPACE.md)

## Architecture

The current application uses a React/Vite workspace, FastAPI service, PostgreSQL and explicit worker roles. Business task status, model execution, authorization, cost, QA and external effects retain distinct authoritative records.

The target connects a **Mission Contract → Native Agent Harness → Verified Delivery**. Workspace context, native registries, versioned configuration, AgentOps and identity/policy govern that path. The protocol gateway is an optional interoperability boundary for MCP, A2A, ACP and reviewed interaction/event adapters, not a replacement for the harness.

- [Current and target architecture](docs/ARCHITECTURE.md)
- [Native architecture and ownership](docs/plan/ARCHITECTURE.md) and [execution assurance](docs/plan/EXECUTION_ASSURANCE.md)
- [Workspace version control](docs/plan/WORKSPACE_VERSION_CONTROL.md)
- [Protocol interoperability](docs/plan/INTEROPERABILITY.md) and [Keycloak identity](docs/plan/KEYCLOAK_IDENTITY.md)

## Product roadmap

![Agentic Company product roadmap](docs/assets/program-roadmap.svg)

*Target program milestones; scheduling follows explicit task dependencies.*

| Milestone | Outcome | Accepted | In progress | Completion |
| --- | --- | ---: | ---: | ---: |
| M0 | Foundation | 5/14 | 8 | 35.7% |
| M1 | Workspace UX | 2/11 | 8 | 18.2% |
| M2 | Verified Execution | 1/36 | 5 | 2.8% |
| M3 | Team & Identity | 0/19 | 2 | 0.0% |
| M4 | Automation | 0/15 | 0 | 0.0% |
| M5 | Workspace GitOps | 0/18 | 0 | 0.0% |
| M6 | Protocols & Ecosystem | 0/18 | 0 | 0.0% |
| M7 | Evaluation & Memory | 0/12 | 0 | 0.0% |
| M8 | Production Readiness | 0/23 | 0 | 0.0% |
| M9 | Release & Adoption | 0/5 | 0 | 0.0% |
| **Total** | **Program** | **8/171** | **23** | **4.7%** |

The program combines **100 core cards + 54 ecosystem cards + 17 execution-assurance cards**. No historical card is counted twice. The snapshot above counts accepted cards, not elapsed time or product readiness.

```bash
python3 scripts/program_plan.py validate
python3 scripts/program_plan.py status
python3 scripts/program_plan.py next --limit 8
python3 scripts/implementation_plan.py validate
```

Priority: continue M2 execution implementation after the native read runtime slice; keep M0/M1 and M2 acceptance evidence separate from production code. See [M2 implementation status](docs/plan/M2_IMPLEMENTATION_STATUS.md). M0/M1 implementation is recorded separately from acceptance; M2 coding is still underway. GATE-00 is accepted. GATE-01 remains open pending its integrated Workspace evidence. Do not count code presence or a merge as acceptance.

## Documentation and development

| Topic | Guide |
| --- | --- |
| Installation and sample | [Deployment](docs/DEPLOYMENT.md), [Workspace walkthrough](docs/WORKSPACE.md) |
| Configure model and tools | [Model connections](docs/MODEL_CONNECTIONS.md), [MCP catalog](docs/MCP_CATALOG.md) |
| Security and operations | [Operations](docs/OPERATIONS.md), [Security](SECURITY.md), [Public readiness](docs/PUBLIC_READINESS.md) |
| Design and evidence | [Design guide](DESIGN.md), [Recovery](docs/design/RECOVERY.md), [Visual acceptance](docs/plan/VISUAL_TARGET.md) |
| Development plan | [Unified roadmap](docs/plan/PROGRAM_ROADMAP.md), [Task index](docs/plan/TASKS.md), [Validation](docs/plan/VALIDATION.md), [Handoff](docs/plan/HANDOFF.md), [M0/M1 implementation status](docs/plan/IMPLEMENTATION_STATUS.md) |
| Repository and releases | [Integration record](docs/plan/INTEGRATION.md), [Changelog](CHANGELOG.md), [Releasing](docs/RELEASING.md) |

Keep public repository-authored text English, preserve user-authored runtime language and distinguish actual checks from planned or skipped acceptance. See [Contributing](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md).

Licensed under [Apache-2.0](LICENSE).

Development-only card coverage, excluding the two acceptance gates: M6 **17/17**, M7 **11/11**. This measures cards with source or explicit scope/decision records, not finished functionality. Unimplemented functionality remains listed in the phase status and Codex handoffs; no acceptance gate is closed.

Current development assignment: [PR #107](https://github.com/ehsanasadi72/agentic-company/pull/107) and [parallel Codex work](docs/plan/CODEX_PARALLEL_20261206.md). Counts unchanged; new source is not covered by the preceding CI run.

2026-12-06 source follow-up: [PR #108](https://github.com/ehsanasadi72/agentic-company/pull/108) adds bounded routine publication/withdrawal, historical configuration and memory provenance, signed archive metadata and restore authority fencing. See [all-milestone source audit](docs/plan/SOURCE_COMPLETION_AUDIT_20261206.md) and [Codex validation handoff](docs/plan/CODEX_PR108_HANDOFF.md). All canonical counts are unchanged; new implementation is unverified.

2026-12-06 source follow-up: [PR #109](https://github.com/ehsanasadi72/agentic-company/pull/109) extends M2 with explicit exact settled native response attachment to a current assigned Task attempt, immutable reviewed-document delegation returns, and the corresponding Task review/Relations UI. Migration 0139 adds API-only receipt history. See [M2 implementation status](docs/plan/M2_IMPLEMENTATION_STATUS.md) and [Codex validation handoff](docs/plan/CODEX_PR109_HANDOFF.md). Canonical counts are unchanged; no autonomous Task dispatch, automatic model-context injection, functional QA, release or new acceptance is claimed.


