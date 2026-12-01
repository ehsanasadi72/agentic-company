# Branch integration and documentation checkpoint

Reviewed on 2026-12-01 through GitHub metadata, comparisons, file contents, PR records and workflow results. This is a coordination record, not a runtime acceptance receipt. Review source: [d5bacbc](https://github.com/ehsanasadi72/agentic-company/commit/d5bacbcf916e86cb48e9b1c8a974fc55d616fa17).

## Branch inventory and evidence

| Branch | Observed head | Comparison | Disposition |
| --- | --- | --- | --- |
| main | [135eb8e](https://github.com/ehsanasadi72/agentic-company/commit/135eb8edcb9242252d96975cc0ba32db0840b685) | Published alpha; one history commit ahead of original develop | Preserve release branch |
| develop | [f78b146](https://github.com/ehsanasadi72/agentic-company/commit/f78b14638467a62e90e4704050fd52095a8bbaba) | Promoted cumulative native candidate; original base 880b5ca | Canonical development branch; design-reference reconciliation is the final integration slice |
| docs/ui-ux-guidance | [3d65962](https://github.com/ehsanasadi72/agentic-company/commit/3d65962a99948d625937e0b346e6c3de0ea47ba2) | 3 ahead, 0 behind original develop; 6 paths, documentation and Skills only | Integrated by fast-forward after checking scope and successful CI/Documentation; [PR 24](https://github.com/ehsanasadi72/agentic-company/pull/24) |
| design/workspace-experience-v2 | [a91815f](https://github.com/ehsanasadi72/agentic-company/commit/a91815fffd0259341eccabc9c007e3706dfc2cb8) | 2 ahead of guidance; static reference; one design-only commit relative to native | Retain accepted design authority; reconcile content rather than overwriting production; [PR 25](https://github.com/ehsanasadi72/agentic-company/pull/25) |
| feat/workspace-first-work | [55fdb1c](https://github.com/ehsanasadi72/agentic-company/commit/55fdb1c4629b6f0fc5b1eb37fd926e4d67e6d10e) | 9 ahead, 0 behind original develop; 47 paths | Ancestor of recovery/native; no standalone workflow run found for this exact head |
| feat/workspace-design-recovery | [0979e82](https://github.com/ehsanasadi72/agentic-company/commit/0979e820eb7c64723a76a2dd3a3608054b3e7c1b) | 2 ahead, 0 behind first-work; 50 paths | Ancestor of native; CI and Documentation passed; [PR 26](https://github.com/ehsanasadi72/agentic-company/pull/26) |
| feat/native-platform-foundation | [d5bacbc](https://github.com/ehsanasadi72/agentic-company/commit/d5bacbcf916e86cb48e9b1c8a974fc55d616fa17) | 19 ahead, 0 behind recovery; 30 ahead of original develop and 139 changed paths | Active integration candidate; [PR 27](https://github.com/ehsanasadi72/agentic-company/pull/27) |

The design branch diverges from native at [751d8cc](https://github.com/ehsanasadi72/agentic-company/commit/751d8cc1719d55b449da1f874969a9931533a3e7). Its unique commit touches ecosystem research, redesign and implementation notes, changelog and navigation. Native already contains a recovered ecosystem document and navigation with later production and acceptance records. Preserve later records; reconcile remaining links and attribution rather than applying older files over them. A three-dot comparison is not proof that design-side files are absent.

## Observed workflow results

| Exact submitted head | CI | Documentation |
| --- | --- | --- |
| 3d65962 | [Success](https://github.com/ehsanasadi72/agentic-company/actions/runs/46387787724) | [Success](https://github.com/ehsanasadi72/agentic-company/actions/runs/46387787649) |
| a91815f | [Success](https://github.com/ehsanasadi72/agentic-company/actions/runs/46472383013) | [Success](https://github.com/ehsanasadi72/agentic-company/actions/runs/46472382791) |
| 0979e82 | [Success](https://github.com/ehsanasadi72/agentic-company/actions/runs/46485995477) | [Success](https://github.com/ehsanasadi72/agentic-company/actions/runs/46485995366) |
| d5bacbc | [Success](https://github.com/ehsanasadi72/agentic-company/actions/runs/46581112959) | [Success](https://github.com/ehsanasadi72/agentic-company/actions/runs/46581112983) |

PR 27 records a prior exact-tree browser checkpoint: [CI 46504186666](https://github.com/ehsanasadi72/agentic-company/actions/runs/46504186666) reports 1040 API passes / 176 skips, 257 script passes / 1 skip, 136 frontend passes, 56 intercepted read-only browser passes and 14 persisted Local browser passes. The PR records the tested source/tree and deterministic provider transport. These historical figures are not execution results of this documentation change.

## Integration sequence

The cumulative application candidate was promoted by expected-head fast-forward to develop after [PR 28](https://github.com/ehsanasadi72/agentic-company/pull/28) passed [CI](https://github.com/ehsanasadi72/agentic-company/actions/runs/46585990415) and [Documentation](https://github.com/ehsanasadi72/agentic-company/actions/runs/46585990345). The generated merge tree and submitted candidate tree matched exactly (`d6f63f0d875d816befc437d227241b9b6213d171`). The subsequent design reconciliation is documentation-only and records both histories with an additional merge parent. It preserves current application behavior and the later native-first decision. Future work branches from develop; historical feature and reference branches are retained for provenance, not parallel implementation.

1. Preserve main, tags and branch histories. The initial six-path guidance step advances develop to 3d65962 using an expected-head fast-forward. Do not separately merge ancestors of a later integrated commit just to close PRs.
2. Keep the accepted design reference pinned; retain production recovery and native execution semantics. Reconcile design-only research without blindly applying older files.
3. Review the cumulative first-work/recovery/native diff, verify the updated candidate's exact-head CI and documentation, and record required visual and service evidence. The active branch is a consolidation candidate, not a released product.
4. Promote reviewed, compatible work to develop in bounded ancestry-preserving steps. Refresh the expected head before each update. Do not force-push, delete reference branches or retarget PRs to hide changes.
5. Keep main unchanged until release acceptance. Preserve incomplete program-card status during integration; a merge is not a card receipt.

## Visual documentation assets

The repository includes editable `docs/assets/program-architecture.svg` and `docs/assets/program-roadmap.svg`. The owner supplied two higher-resolution generated illustrations (1672 x 941) on 2026-12-01. They are illustrative target diagrams, not UI acceptance screenshots. Exact binaries are not yet in the Git tree because the connector accepts inline blob content rather than mounted binary files. Do not add broken image references or mark FND-05 complete.

| Intended asset path | SHA-256 of supplied PNG |
| --- | --- |
| `docs/assets/program-architecture.png` | `f350e9e2860d076ba99f1f220d3e4daa1bbab4e3320240256e8db1a3b7bf419b` |
| `docs/assets/program-roadmap.png` | `f99781a06addf86f65d2ed693a51d6bd11e65396427f35b897d8fced16735ed7` |

Once present, verify their hashes, link from README and the product/architecture/roadmap pages, retain the SVG originals, and run strict docs. No design implementation or acceptance credit follows from these images.

## Remaining verification

No complete local Git checkout, real provider, real IdP, PostgreSQL isolation or representative-user review was executed in this documentation pass. Previous workflow results are historical evidence. The cumulative candidate CI and Documentation passed; the subsequent design-only reconciliation needs its own workflow result; FND-05, API-02 and A-01 remain open. See [Validation](VALIDATION.md), [Visual target](VISUAL_TARGET.md) and [Program roadmap](PROGRAM_ROADMAP.md).
