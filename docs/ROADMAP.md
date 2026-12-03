# Alpha roadmap

## Execution snapshot — 2026-12-03

Derived from program.json and both progress ledgers. **Done** means accepted evidence. *Development coverage is the share of accepted or in-progress cards; it is not the percentage of finished implementation.*

| Milestone | Total | Done | In progress | Not started | Untracked | Development coverage* | Accepted |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 — Foundation | 14 | 5 | 8 | 1 | 0 | 92.9% | 35.7% |
| M1 — Workspace UX | 11 | 2 | 8 | 1 | 0 | 90.9% | 18.2% |
| M2 — Verified Execution | 36 | 1 | 34 | 1 | 0 | 97.2% | 2.8% |
| M3 — Team & Identity | 19 | 0 | 17 | 2 | 0 | 89.5% | 0.0% |
| M4 — Automation | 15 | 0 | 13 | 2 | 0 | 86.7% | 0.0% |
| M5 — Workspace GitOps | 18 | 0 | 16 | 0 | 2 | 88.9% | 0.0% |
| M6 — Protocols & Ecosystem | 18 | 0 | 0 | 0 | 18 | 0.0% | 0.0% |
| M7 — Evaluation & Memory | 12 | 0 | 0 | 3 | 9 | 0.0% | 0.0% |
| M8 — Production Readiness | 23 | 0 | 0 | 20 | 3 | 0.0% | 0.0% |
| M9 — Release & Adoption | 5 | 0 | 0 | 3 | 2 | 0.0% | 0.0% |
| **Total** | 171 | 8 | 96 | 33 | 34 | 60.8% | 4.7% |

- Accepted completion: **8/171 (4.7%)**. Development coverage: **104/171 (60.8%)**. No new acceptance is claimed.
- M0/M1 previously reported code completion in their implementation ledger; both remain pending their Codex acceptance gates.
- M2: **35/36** cards started or accepted (97.2% canonical; 35/35 implementation-bearing cards, excluding GATE-02). [PR #63](https://github.com/ehsanasadi72/agentic-company/pull/63) adds Work/Assistant/Mission and review continuity. [PR #68](https://github.com/ehsanasadi72/agentic-company/pull/68) adds a durable human-associated native Run Workbench job/receipt bridge, exact artifact/image/grant pins and a separate operator runner. Automatic model invocation and wider native integration remain open. No new acceptance is claimed.
- M3: **17/19** cards started. PR #57 adds exact document navigation from Work search. Privileged managed roles, active directory refresh, queued/workload revocation, actual credential issuance and remaining UX remain open.
- M4: **13/15** cards started (86.7% canonical; 13/13 implementation-bearing cards, excluding GATE-04 and AUTO-06 verification). [PR #65](https://github.com/ehsanasadi72/agentic-company/pull/65) adds occurrence, attention, Workbench, MCP and multi-file source work. [PR #66](https://github.com/ehsanasadi72/agentic-company/pull/66) adds a second reviewed conditional Staging draft field operation. Full native integration, scheduled dispatch, provider verification and acceptance remain open.
- M5: **16/18** cards started (88.9% canonical; 16/16 implementation-bearing cards, excluding E-GATE-01/02). [PR #64](https://github.com/ehsanasadi72/agentic-company/pull/64) adds release candidates, provenance and portable reference manifests. [PR #67](https://github.com/ehsanasadi72/agentic-company/pull/67) adds a dedicated offline local Git bridge, verified object proof, native preview and unprotected-branch import. Runtime activation, cross-workspace content portability, wider resource coverage and acceptance remain incomplete.
- Development integration: [PR #55](https://github.com/ehsanasadi72/agentic-company/pull/55), [PR #56](https://github.com/ehsanasadi72/agentic-company/pull/56) and [PR #57](https://github.com/ehsanasadi72/agentic-company/pull/57) target develop; neither M2 nor M3 is declared code-complete or release-ready. See [M2 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M2_IMPLEMENTATION_STATUS.md), [M3 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M3_IMPLEMENTATION_STATUS.md) and their Codex handoffs. Tests, builds, deployment and acceptance remain Codex-owned.

The first alpha focuses on a company owner's path from a new workspace to a reviewable result.

1. **Set up the workspace.** Provide a self-hosted installation and a small sample company that can be explored without a model key.
2. **Organize the company.** Set up goals, teams, roles, and agent profiles. Make ownership and the next step visible.
3. **Delegate and review work.** Follow a request from assignment to delivery. Keep the task, run, and review evidence connected.
4. **Prepare the public alpha.** Verify the clean install, scope boundaries, recovery, documentation, and release artifacts on the published revision.

Further releases will expand bounded tool execution, team administration, and automation across the full delivery cycle.

## Full product direction

![Target product roadmap](assets/program-roadmap.svg)

The [unified program roadmap](plan/PROGRAM_ROADMAP.md) defines milestones M0-M9 and tracks core work, ecosystem extensions and execution assurance without changing the historical alpha ledger.

## Program tracking

The full program has 171 cards, grouped into ten milestones. Its source checkpoint and evidence-bound completion table are in the [unified roadmap](plan/PROGRAM_ROADMAP.md). Read the [capability inventory](FEATURES.md) before treating a planned milestone as shipped. The [integration record](plan/INTEGRATION.md) tracks branch ancestry and promotion separately from card acceptance.
