# Alpha roadmap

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
- M3: **17/19** cards started. PR #57 adds exact document navigation from Work search. Privileged managed roles, active directory refresh, queued/workload revocation, actual credential issuance and remaining UX remain open.
- M4: **3/15** cards started. [PR #62](https://github.com/ehsanasadi72/agentic-company/pull/62) adds immutable routine definitions, exact model/price/capacity and finite budget pins, human/local review and deterministic daily/weekly IANA schedule previews in the contextual Goals UI. No automatic dispatch or actual occurrence is enabled. See [M4 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M4_IMPLEMENTATION_STATUS.md) and [Codex handoff](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/CODEX_M4_HANDOFF.md).
- M5: **9/18** cards started. [PR #60](https://github.com/ehsanasadi72/agentic-company/pull/60) adds Agent/Skill history. [PR #61](https://github.com/ehsanasadi72/agentic-company/pull/61) adds a native Agent/Skill configuration repository, immutable commit trees, branch CAS, exact Skill dependency references, conflict preview, reviewed merge and Settings controls. Coverage is not code completion; run pins, other resource adapters, independent publisher rules, releases, activation/rollback and Git portability remain open. See [M5 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M5_IMPLEMENTATION_STATUS.md) and [Codex handoff](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/CODEX_M5_HANDOFF.md).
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
