# Branch integration and repository housekeeping

Reviewed on 2026-12-01 from GitHub branch refs, commit ancestry, tree identities, PR state, file contents and Actions results. This record distinguishes source history, current branch policy and test evidence.

## Canonical branch model

- **main** is the published alpha/release line. Its README describes only the published 0.3.0-alpha.1 scope. Do not fast-forward it to unreleased development work.
- **develop** is the single integration branch for all ongoing product, UX, architecture and documentation work. New task branches start from the exact current develop SHA and return to develop through focused review.
- Historical design and feature branch names are retained as fast-forwarded aliases of the consolidated develop commit. They contain no unique commits after the cleanup; no future work should start from them. The connected GitHub actions expose safe ref updates but not branch deletion, so the aliases are retained rather than destructively removed.

## Integrated source history

| Historical source | Reviewed head before cleanup | Integrated through |
| --- | --- | --- |
| Published alpha | [e0197fc](https://github.com/ehsanasadi72/agentic-company/commit/e0197fcdb9d608c71df74bd576756a1586ecf987) | Main release history is an additional parent of the develop consolidation commit; main remains its own release branch |
| UI/UX guidance | [3d65962](https://github.com/ehsanasadi72/agentic-company/commit/3d65962a99948d625937e0b346e6c3de0ea47ba2) | Fast-forwarded into develop; PR #24 merged |
| Workspace design reference | [a91815f](https://github.com/ehsanasadi72/agentic-company/commit/a91815fffd0259341eccabc9c007e3706dfc2cb8) | Preserved as a merge parent; its design research was reconciled with later native-first decisions |
| Workspace first work | [55fdb1c](https://github.com/ehsanasadi72/agentic-company/commit/55fdb1c4629b6f0fc5b1eb37fd926e4d67e6d10e) | Ancestor of recovery and native implementation |
| Workspace design recovery | [0979e82](https://github.com/ehsanasadi72/agentic-company/commit/0979e820eb7c64723a76a2dd3a3608054b3e7c1b) | Integrated in native history; PR #26 superseded and closed |
| Native platform foundation | [f78b146](https://github.com/ehsanasadi72/agentic-company/commit/f78b14638467a62e90e4704050fd52095a8bbaba) | Promoted to develop after exact-tree CI and Documentation passed; PR #27 superseded and closed |
| Consolidated develop | [e5321fc](https://github.com/ehsanasadi72/agentic-company/commit/e5321fcc3f597f282a9c1d1951c01a65f857c8dd) | Starting point for this final documentation and branch-hygiene commit |

The main release commit has the same tree as its develop ancestor 880b5ca; it adds release-history ancestry rather than a code delta. The updated main documentation commit is retained as a parent of the final develop consolidation, while the develop README continues to describe the broader development candidate.

## Pull requests

| PR | Result | Meaning |
| --- | --- | --- |
| [#24](https://github.com/ehsanasadi72/agentic-company/pull/24) | Merged | UI/UX guidance |
| [#28](https://github.com/ehsanasadi72/agentic-company/pull/28) | Merged | Cumulative workspace and native platform candidate |
| [#25](https://github.com/ehsanasadi72/agentic-company/pull/25) | Closed, not merged | Design source retained through explicit merge ancestry and document reconciliation |
| [#26](https://github.com/ehsanasadi72/agentic-company/pull/26) | Closed, not merged | Recovery changes retained in the cumulative native branch |
| [#27](https://github.com/ehsanasadi72/agentic-company/pull/27) | Closed, not merged | Native changes promoted through PR #28 |

No open PR remains from this branch stack. Closing a superseded PR is not a program-card acceptance or release decision.

## Exact workflow evidence

The cumulative native candidate [f78b146](https://github.com/ehsanasadi72/agentic-company/commit/f78b14638467a62e90e4704050fd52095a8bbaba) passed:

- [CI run 46585990415](https://github.com/ehsanasadi72/agentic-company/actions/runs/46585990415): production React browser fixture, API/script tests, clean Local installation, web tests and build all succeeded.
- [Documentation run 46585990345](https://github.com/ehsanasadi72/agentic-company/actions/runs/46585990345): documentation workflow succeeded.

The subsequent develop merge e5321fc and this documentation/branch-hygiene commit trigger their own workflows. Historical CI is not a substitute for the latest commit's status; use the [develop Actions page](https://github.com/ehsanasadi72/agentic-company/actions?query=branch%3Adevelop).

## Program status and product scope

The canonical ledgers at e5321fc record 8 accepted cards out of 171 (4.7%) and three in progress: FND-05, API-02 and A-01. M0 is 5/14 (35.7%), M1 is 2/11 (18.2%), and M2 is 1/36 (2.8%). This documentation and branch consolidation does not change task acceptance.

- The 100 core cards remain in TASKS.md / progress.json.
- The 54 ecosystem cards remain in ECOSYSTEM_EXTENSION.md.
- The 17 execution-assurance cards remain in EXECUTION_ASSURANCE.md / program-progress.json.
- The combined M0-M9 mapping is in program.json; P0-P6 and E0-E5 are source indexes, not extra work to count again.

## Visual documentation assets

The repository includes editable docs/assets/program-architecture.svg and docs/assets/program-roadmap.svg. The two owner-supplied PNGs are still not in the Git tree; their verified source hashes are:

| Intended asset path | SHA-256 |
| --- | --- |
| docs/assets/program-architecture.png | f350e9e2860d076ba99f1f220d3e4daa1bbab4e3320240256e8db1a3b7bf419b |
| docs/assets/program-roadmap.png | f99781a06addf86f65d2ed693a51d6bd11e65396427f35b897d8fced16735ed7 |

Keep the working SVG references until the exact PNG bytes can be uploaded. Do not create broken image links or treat conceptual diagrams as UI acceptance evidence. The two images are not part of FND-05 acceptance.

## Ongoing workflow

1. Start every new task from the current develop head.
2. Select dependency-ready cards, reserve exact paths/schema locks, and record in-progress ownership before implementation.
3. Implement and test a bounded change; preserve native authorization, work state and evidence semantics.
4. Update progress only with typed evidence on the resulting commit.
5. Update README, architecture, feature inventory, roadmap and changelog when behavior changes.
6. Merge only reviewed changes into develop. Keep main for published releases; do not merge develop wholesale into main before release gates pass.
