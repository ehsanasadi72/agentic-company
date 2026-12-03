# Agentic Company

## Execution snapshot — 2026-12-03

Derived from program.json and both progress ledgers. **Done** means accepted evidence. *Development coverage is the share of accepted or in-progress cards; it is not the percentage of finished implementation.*

| Milestone | Total | Done | In progress | Not started | Untracked | Development coverage* | Accepted |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 — Foundation | 14 | 5 | 8 | 1 | 0 | 92.9% | 35.7% |
| M1 — Workspace UX | 11 | 2 | 8 | 1 | 0 | 90.9% | 18.2% |
| M2 — Verified Execution | 36 | 1 | 33 | 2 | 0 | 94.4% | 2.8% |
| M3 — Team & Identity | 19 | 0 | 17 | 2 | 0 | 89.5% | 0.0% |
| M4 — Automation | 15 | 0 | 3 | 11 | 1 | 20.0% | 0.0% |
| M5 — Workspace GitOps | 18 | 0 | 9 | 0 | 9 | 50.0% | 0.0% |
| M6 — Protocols & Ecosystem | 18 | 0 | 0 | 0 | 18 | 0.0% | 0.0% |
| M7 — Evaluation & Memory | 12 | 0 | 0 | 3 | 9 | 0.0% | 0.0% |
| M8 — Production Readiness | 23 | 0 | 0 | 20 | 3 | 0.0% | 0.0% |
| M9 — Release & Adoption | 5 | 0 | 0 | 3 | 2 | 0.0% | 0.0% |
| **Total** | 171 | 8 | 78 | 43 | 42 | 50.3% | 4.7% |

- Accepted completion: **8/171 (4.7%)**. Development coverage: **86/171 (50.3%)**. No new acceptance is claimed.
- M0/M1 previously reported code completion in their implementation ledger; both remain pending their Codex acceptance gates.
- M2: **34/36** cards started or accepted (94.4% coverage, not implementation completion). [PR #63](https://github.com/ehsanasadi72/agentic-company/pull/63) adds substantive source work across six previously unstarted UX cards: native Assistant labels/layout, Work/Attention return context, task form and access fencing, Mission navigation, and exact review revision/control/evidence binding. TOOL-02 Workbench integration and GATE-02 remain unstarted; partially implemented cards retain their open scope and Codex acceptance.
- M3: **17/19** cards started. [PR #58](https://github.com/ehsanasadi72/agentic-company/pull/58) adds independent Knowledge result pagination to Work search, reusing the existing bounded ranking with live exact-citation and scope revalidation; PR #57 adds exact document navigation. Privileged managed roles, active directory refresh, queued/workload revocation, actual credential issuance and remaining UX remain open.
- M4: **3/15** cards started. [PR #62](https://github.com/ehsanasadi72/agentic-company/pull/62) adds immutable routine definitions, exact model/price/capacity and finite budget pins, human/local review and deterministic daily/weekly IANA schedule previews in the contextual Goals UI. No automatic dispatch or actual occurrence is enabled. See [M4 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M4_IMPLEMENTATION_STATUS.md) and [Codex handoff](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/CODEX_M4_HANDOFF.md).
- M5: **9/18** cards started. [PR #60](https://github.com/ehsanasadi72/agentic-company/pull/60) adds Agent/Skill history. [PR #61](https://github.com/ehsanasadi72/agentic-company/pull/61) adds a native Agent/Skill configuration repository, immutable commit trees, branch CAS, exact Skill dependency references, conflict preview, reviewed merge and Settings controls. Coverage is not code completion; run pins, other resource adapters, independent publisher rules, releases, activation/rollback and Git portability remain open. See [M5 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M5_IMPLEMENTATION_STATUS.md) and [Codex handoff](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/CODEX_M5_HANDOFF.md).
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

Priority: continue M2 execution implementation after the native read runtime slice; keep M0/M1 and M2 acceptance evidence separate from production code. See [M2 implementation status](docs/plan/M2_IMPLEMENTATION_STATUS.md). M0/M1 implementation is recorded separately from acceptance; M2 coding is still underway. GATE-00/GATE-01 remain not started until exact source-bound evidence is recorded. Do not count code presence or a merge as acceptance.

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
