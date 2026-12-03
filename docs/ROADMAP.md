# Alpha roadmap

## Execution snapshot — 2026-12-03

This ledger-derived snapshot supersedes older progress estimates in this repository. Done means accepted evidence, not merely written code.

| Milestone | Total | Done | In progress | Not started | Untracked |
|---|---:|---:|---:|---:|---:|
| M0 — Foundation | 14 | 5 | 8 | 1 | 0 |
| M1 — Workspace UX | 11 | 2 | 8 | 1 | 0 |
| M2 — Verified Execution | 36 | 1 | 21 | 14 | 0 |
| M3 — Team & Identity | 19 | 0 | 17 | 2 | 0 |
| M4 — Automation | 15 | 0 | 0 | 14 | 1 |
| M5 — Workspace GitOps | 18 | 0 | 0 | 0 | 18 |
| M6 — Protocols & Ecosystem | 18 | 0 | 0 | 0 | 18 |
| M7 — Evaluation & Memory | 12 | 0 | 0 | 3 | 9 |
| M8 — Production Readiness | 23 | 0 | 0 | 20 | 3 |
| M9 — Release & Adoption | 5 | 0 | 0 | 3 | 2 |
| **Total** | **171** | **8** | **54** | **58** | **51** |

- Accepted completion: **8/171 (4.7%)**. In-progress: **54**. Explicitly not started: **58**. Untracked: **51**.
- M0/M1 previously reported coding complete in the implementation ledger; both remain pending their Codex acceptance gates. M2 development is incomplete; 22/36 cards have been accepted or started (not a development-completion percentage).
- This integration candidate preserves RUN-04–07, adds continuation ORM/worker fixes, partial DEL-03/04/06, bounded advisory waves and native role presets. Reviewed native execution, DEL-05, TOOL-02, remaining UX and assurance work remain open.
- M3 development checkpoint [PR #55](https://github.com/ehsanasadi72/agentic-company/pull/55) targets develop: 17/19 cards in progress, 0 accepted. All 17 non-gate development cards have code changes or implementation history. Reviewed managed Viewer mapping, session-bound leases, explicit revocation, exact metadata-only service grants, scope-first search and administration are implemented. Privileged managed roles, directory refresh/stream/queued-work revocation, downstream credential issuance/native workload integration and remaining UX/search coverage are open; this is not a code-completion percentage or a merged release. See [M3 status](https://github.com/ehsanasadi72/agentic-company/blob/feat/m3-team-identity/docs/plan/M3_IMPLEMENTATION_STATUS.md) and [Codex handoff](https://github.com/ehsanasadi72/agentic-company/blob/feat/m3-team-identity/docs/plan/CODEX_M3_HANDOFF.md).
- Development and Git are implementation-owner scope; tests, builds, deployment and acceptance are Codex scope. See [M2 implementation status](https://github.com/ehsanasadi72/agentic-company/blob/develop/docs/plan/M2_IMPLEMENTATION_STATUS.md) and the Codex handoff. No new acceptance is claimed.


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
