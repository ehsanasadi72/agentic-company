# Alpha roadmap

## Execution snapshot — 2026-12-03

Derived from program.json and both progress ledgers. **Done** means accepted evidence. *Development coverage is the share of accepted or in-progress cards; it is not the percentage of finished implementation.*

| Milestone | Total | Done | In progress | Not started | Untracked | Development coverage* | Accepted |
|---|---:|---:|---:|---:|---:|---:|---:|
| M0 — Foundation | 14 | 5 | 8 | 1 | 0 | 92.9% | 35.7% |
| M1 — Workspace UX | 11 | 2 | 8 | 1 | 0 | 90.9% | 18.2% |
| M2 — Verified Execution | 36 | 1 | 22 | 13 | 0 | 63.9% | 2.8% |
| M3 — Team & Identity | 19 | 0 | 17 | 2 | 0 | 89.5% | 0.0% |
| M4 — Automation | 15 | 0 | 0 | 14 | 1 | 0.0% | 0.0% |
| M5 — Workspace GitOps | 18 | 0 | 0 | 0 | 18 | 0.0% | 0.0% |
| M6 — Protocols & Ecosystem | 18 | 0 | 0 | 0 | 18 | 0.0% | 0.0% |
| M7 — Evaluation & Memory | 12 | 0 | 0 | 3 | 9 | 0.0% | 0.0% |
| M8 — Production Readiness | 23 | 0 | 0 | 20 | 3 | 0.0% | 0.0% |
| M9 — Release & Adoption | 5 | 0 | 0 | 3 | 2 | 0.0% | 0.0% |
| **Total** | 171 | 8 | 55 | 57 | 51 | 36.8% | 4.7% |

- Accepted completion: **8/171 (4.7%)**. Development coverage: **63/171 (36.8%)**. No new acceptance is claimed.
- M0/M1 previously reported code completion in their implementation ledger; both remain pending their Codex acceptance gates.
- M2: **23/36** cards started or accepted. Current QA and criterion proof guards, contract/Project-bound advisory delegation and existing native execution slices are preserved. DEL-03/04/05/06, TOOL-02, remaining UX and assurance work remain incomplete.
- M3: **17/19** cards started. Managed Viewer leases, scoped service metadata access, search and collaboration work plus opt-in signed OIDC back-channel logout are implemented in part. Privileged managed roles, active directory refresh, queued/stream/workload revocation, actual credential issuance and remaining UX are open.
- Combined development integration: [PR #55](https://github.com/ehsanasadi72/agentic-company/pull/55) into develop; neither M2 nor M3 is declared code-complete or release-ready. See [M2 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M2_IMPLEMENTATION_STATUS.md), [M3 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M3_IMPLEMENTATION_STATUS.md) and their Codex handoffs. Tests, builds, deployment and acceptance remain Codex-owned.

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
