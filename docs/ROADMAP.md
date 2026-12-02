# Alpha roadmap

## Execution snapshot — 2026-12-02

This ledger-derived snapshot supersedes older progress estimates in this repository.

| Milestone | Total | Done | In progress | Not started | Untracked |
|---|---:|---:|---:|---:|---:|
| M0 — Foundation | 14 | 5 | 8 | 1 | 0 |
| M1 — Workspace UX | 11 | 2 | 8 | 1 | 0 |
| M2 — Verified Execution | 36 | 1 | 15 | 20 | 0 |
| M3 — Team & Identity | 19 | 0 | 2 | 13 | 4 |
| M4 — Context & Knowledge | 15 | 0 | 0 | 14 | 1 |
| M5 — Agent Harness | 18 | 0 | 0 | 0 | 18 |
| M6 — Tooling & Runtime | 18 | 0 | 0 | 0 | 18 |
| M7 — Observability & Ops | 12 | 0 | 0 | 3 | 9 |
| M8 — Ecosystem Integrations | 23 | 0 | 0 | 20 | 3 |
| M9 — Release & Governance | 5 | 0 | 0 | 3 | 2 |
| **Total** | **171** | **8** | **33** | **75** | **55** |

- Accepted completion: **8/171 (4.7%)**. In-progress: **33**. Explicitly not started: **75**. Untracked in the execution ledgers: **55**.
- The ledgers currently cover 100 core tasks and 16 additional assurance/ecosystem tasks. The remaining 55 consist of 49 ecosystem-extension tasks and 6 later assurance tasks.
- M2 now has all 36 cards represented in the ledgers. Its 4 previously untracked assurance cards (A-06, A-07, A-09, A-11) are explicitly registered as not started.
- RUN-04 and RUN-05 are in development on `feat/m2-run-04-native-decisions`; Codex acceptance, migration validation and PostgreSQL stop-race evidence are pending. M2 is not complete.
- The assistant owns code development and Git changes. Codex owns tests, builds, and deployments.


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
