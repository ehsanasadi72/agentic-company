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
| M0/M1 implementation baseline | [65222f0](https://github.com/ehsanasadi72/agentic-company/commit/65222f0ec62c35e647f159ed2b9b0318fcf92a26) | Merged through [PR #33](https://github.com/ehsanasadi72/agentic-company/pull/33) into develop at [66154d6](https://github.com/ehsanasadi72/agentic-company/commit/66154d61ad6029154d8712c01d1a2e7ce37afc2a) |
| M0/M1 implementation completion | [eac338a](https://github.com/ehsanasadi72/agentic-company/commit/eac338aecd831322da29cca4bcfe77c968e29977) | Merged through [PR #34](https://github.com/ehsanasadi72/agentic-company/pull/34) into develop at [a5dcfc3](https://github.com/ehsanasadi72/agentic-company/commit/a5dcfc393da530caf2a282f6e4ad72bb12ee69ac); coding complete, acceptance pending |

The main release commit has the same tree as its develop ancestor 880b5ca; it adds release-history ancestry rather than a code delta. The updated main documentation commit is retained as a parent of the final develop consolidation, while the develop README continues to describe the broader development candidate.

## Pull requests

| PR | Result | Meaning |
| --- | --- | --- |
| [#24](https://github.com/ehsanasadi72/agentic-company/pull/24) | Merged | UI/UX guidance |
| [#28](https://github.com/ehsanasadi72/agentic-company/pull/28) | Merged | Cumulative workspace and native platform candidate |
| [#25](https://github.com/ehsanasadi72/agentic-company/pull/25) | Closed, not merged | Design source retained through explicit merge ancestry and document reconciliation |
| [#26](https://github.com/ehsanasadi72/agentic-company/pull/26) | Closed, not merged | Recovery changes retained in the cumulative native branch |
| [#27](https://github.com/ehsanasadi72/agentic-company/pull/27) | Closed, not merged | Native changes promoted through PR #28 |
| [#33](https://github.com/ehsanasadi72/agentic-company/pull/33) | Merged | Initial M0/M1 implementation consolidation |
| [#34](https://github.com/ehsanasadi72/agentic-company/pull/34) | Merged | M0/M1 coding and contract-documentation completion; Codex acceptance evidence pending |

No open PR remains from this branch stack. Closing a superseded PR is not a program-card acceptance or release decision.

## Exact workflow evidence

The cumulative native candidate [f78b146](https://github.com/ehsanasadi72/agentic-company/commit/f78b14638467a62e90e4704050fd52095a8bbaba) passed:

- [CI run 46585990415](https://github.com/ehsanasadi72/agentic-company/actions/runs/46585990415): production React browser fixture, API/script tests, clean Local installation, web tests and build all succeeded.
- [Documentation run 46585990345](https://github.com/ehsanasadi72/agentic-company/actions/runs/46585990345): documentation workflow succeeded.

PR #34 merged at [a5dcfc3](https://github.com/ehsanasadi72/agentic-company/commit/a5dcfc393da530caf2a282f6e4ad72bb12ee69ac) with `[skip ci]` to respect the owner split. No test, build, browser, PostgreSQL or CI/CD run is claimed for this implementation pass. Codex owns exact-head validation and evidence. Historical CI on f78b146 is not a substitute for the M0/M1 candidate.

## Program status and product scope

The canonical ledgers at eac338a record 8 accepted cards out of 171 (4.7%) and 16 in progress (8 in M0 and 8 in M1). M0 is 5/14 accepted (35.7%), M1 is 2/11 accepted (18.2%), and M2 is 1/36 accepted (2.8%). M0/M1 coding and contract-documentation deliverables are complete and merged; no acceptance status is promoted by the merge. GATE-00 and GATE-01 remain not started pending Codex evidence.

- The 100 core cards remain in TASKS.md / progress.json.
- The 54 ecosystem cards remain in ECOSYSTEM_EXTENSION.md.
- The 17 execution-assurance cards remain in EXECUTION_ASSURANCE.md / program-progress.json.
- The combined M0-M9 mapping is in program.json; P0-P6 and E0-E5 are source indexes, not extra work to count again.

## Post-PR #34 branch cleanup

After PR #34 merged, all historical non-release branches were confirmed to be ancestors of the consolidated develop history and fast-forwarded (without force) to the current develop head:

- `design/workspace-experience-v2`
- `docs/ui-ux-guidance`
- `feat/complete-m0-m1`
- `feat/m0-m1-code-completion`
- `feat/native-platform-foundation`
- `feat/workspace-design-recovery`
- `feat/workspace-first-work`
- `fix/ux-home-320-prompt-overlap`
- `fix/ux-home-320-prompt-overlap-final`
- `fix/ux-home-320-prompt-overlap-reviewed`
- `fix/ux-home-320-prompt-overlap-verified`

`develop` is the sole active integration branch. `main` remains at the published alpha release commit and was not moved. No unique commits were discarded and no history was rewritten.

## Visual documentation assets

The repository includes editable docs/assets/program-architecture.svg and docs/assets/program-roadmap.svg. The two owner-supplied PNGs are still not in the Git tree; their verified source hashes are:

| Intended asset path | SHA-256 |
| --- | --- |
| docs/assets/program-architecture.png | f350e9e2860d076ba99f1f220d3e4daa1bbab4e3320240256e8db1a3b7bf419b |
| docs/assets/program-roadmap.png | f99781a06addf86f65d2ed693a51d6bd11e65396427f35b897d8fced16735ed7 |

Keep the working SVG references until the exact PNG bytes can be uploaded. Do not create broken image links or treat conceptual diagrams as UI acceptance evidence. The two images are not part of FND-05 acceptance.

## M2 first integration checkpoint

The M2 implementation began from `1ee1194181ef7b1a746984bc27c7c46070a55eca` on develop. Two focused branches have been merged:

| Card | Implementation commit | Integration |
| --- | --- | --- |
| TOOL-01 | `11523a145155b26ea8a95aecb26c1fb603494039` | [PR #35](https://github.com/ehsanasadi72/agentic-company/pull/35), merge `543c18dac9c0e9bfdb9cf1ad184517952f7d5408` |
| CTX-01 | `9614f8e29a870a362eb53503a6a7c6597925b095` | [PR #36](https://github.com/ehsanasadi72/agentic-company/pull/36), merge `a824963531ec1c6ad7d9dcfee4f2c53c55996050` |

The accepted-card count is unchanged at 8/171. M2 has one accepted card (RUN-01), two in progress and 33 remaining unstarted cards. TOOL-01's internal resolver is not yet a multi-tool runtime; CTX-01's first-call manifest does not yet cover later tool context or mission/task families. DEL-01 remains unstarted. See [M2 implementation status](M2_IMPLEMENTATION_STATUS.md). No test, build, CI/CD, PostgreSQL, browser or plan-validation command was executed in this implementation pass. Both merges used the skip-CI marker; workflow definitions were unchanged.

Main remains at `e0197fcdb9d608c71df74bd576756a1586ecf987`. The two M2 feature branches have merged ancestry in develop; no force-push or branch deletion was performed.

## DEL-01 integration checkpoint

[PR #37](https://github.com/ehsanasadi72/agentic-company/pull/37) merged into develop at `31a4dc6c9bda24062cac7684749d1db8a6560a8e`. Production implementation commits: `b2adc514ab549090e12da0e04ab25172e4a5045b` and `62034b1857da3aa5c226bb41ad31dd50106dc997`. The collection and native Run reference are integrated with existing source, review and authorization contracts. No new schema migration or external effects. DEL-01 remains in_progress pending Codex test source and API-unit/API-scope evidence.

Current M2 ledger: one accepted card, three in progress, 32 not started. The M2 implementation status report identifies actual remaining coding work separately from acceptance. The implementation owner writes complete production code, integrates required consumers, maintains contracts and documentation, commits and merges. A partially implemented helper does not qualify as implementation completion. Codex owns test/build/CI execution and the associated receipts. The three M2 task branches have merged ancestry; main is not changed. No force-push or branch deletion is needed.

## Ongoing workflow

1. Start every new task from the current develop head.
2. Select dependency-ready cards, reserve exact paths/schema locks, and record in-progress ownership before implementation.
3. Implement and test a bounded change; preserve native authorization, work state and evidence semantics.
4. Update progress only with typed evidence on the resulting commit.
5. Update README, architecture, feature inventory, roadmap and changelog when behavior changes.
6. Merge only reviewed changes into develop. Keep main for published releases; do not merge develop wholesale into main before release gates pass.


### Native read and Workspace invitation integration

- M2 private native read runtime merged in [PR #38](https://github.com/ehsanasadi72/agentic-company/pull/38) (`120f0e03572bd61d8cf3eb2a83a6940891372b21`), with migration 0104 and existing worker integration. Stop older model workers before applying migration 0104 and deploy the matching API/worker together. No broader mission/delegation policy is claimed.
- M3 ORG-04/ORG-05 implementation in [PR #39](https://github.com/ehsanasadi72/agentic-company/pull/39): migration 0105, identity-bound invitations and existing administration/acceptance UI. Apply migrations in order and restore the existing API/isolated worker privilege policy after schema changes. No tests, builds, deployments or acceptance gates were initiated by this implementation pass.


### Native context provenance integration

- [PR #40](https://github.com/ehsanasadi72/agentic-company/pull/40) merged at `893f5ce8f874c3844e242572fcdeb9b915d878f5`. The branch reconciled concurrent ORG-04/ORG-05 changes without rewriting history. Migration 0106 follows 0105_workspace_invitations; both histories are retained.
- [PR #41](https://github.com/ehsanasadi72/agentic-company/pull/41) merged at `4377b20062d274252cfe52560153df2c26b9edce`: scoped Task consultation context inspection. Existing worker lifecycle restrictions remain unchanged. No raw prompt or credential exposure is added.
- Production context implementation is present; acceptance and test evidence remain pending. No tests, builds, validators or deployments were run in this implementation pass. The release branch was not changed.


## P0 implementation follow-up — 2026-12-02

A focused implementation branch, `fix/p0-policy-and-summary-compat`, was created from the exact develop head `3cfa0c4e2355a39505edb63cc5e3ecca55b30ef4`.

- `70443b170e1fc88284a7e33b261496d678617540`: validate parent-to-child policy ordering before the platform-root check. The platform root must still be first and must still declare its explicit allow-set.
- `f7eceb9cacbd03aa1f59389655cdf0e4afe722d2`: preserve the legacy bounded Work summary label when `matched_count` is absent, while retaining the current scanned/matched distinction for the current API schema.

The branch also prepares the GATE-00 evidence packet and updates the implementation/changelog/roadmap records. No tests, builds, validators, browser checks, PostgreSQL checks or CI/CD runs are claimed. These changes do not promote any card to accepted. Codex owns the exact-commit execution and evidence update.

The P0-priority slice contains 52 cards (8 done, 12 in progress, 32 not started). The not-started set includes acceptance gates and dependency-blocked work; it is not permission to bypass the dependency graph. The only currently dependency-ready not-started P0 card is QA-02, whose CI/test-source work belongs to the Codex validation owner.


## PR #42 — P0 implementation follow-up

[PR #42](https://github.com/ehsanasadi72/agentic-company/pull/42) was squash-merged into `develop` at `684ee482d9cdbf319ddf426e5c825f073fa27b23`, based on `3cfa0c4e2355a39505edb63cc5e3ecca55b30ef4`.

The patch changes the Company Constitution hierarchy-validation order and preserves the legacy bounded Work summary label when older projections omit `matched_count`. It also adds the GATE-00 evidence packet and updates README, roadmap, implementation status and changelog. No acceptance status changed.

After the merge, 18 historical non-release refs were fast-forwarded to the new develop head without force: `design/workspace-experience-v2`, `docs/ui-ux-guidance`, `feat/complete-m0-m1`, `feat/m0-m1-code-completion`, `feat/m2-call-context-provenance`, `feat/m2-consultation-context`, `feat/m2-ctx-01-manifest`, `feat/m2-del-01-work-outputs`, `feat/m2-native-read-runtime`, `feat/m2-tool-01-capabilities`, `feat/m3-workspace-invitations`, `feat/native-platform-foundation`, `feat/workspace-design-recovery`, `feat/workspace-first-work`, `fix/ux-home-320-prompt-overlap`, `fix/ux-home-320-prompt-overlap-final`, `fix/ux-home-320-prompt-overlap-reviewed`, and `fix/ux-home-320-prompt-overlap-verified`.

The two squash-merged source refs were connected to current develop with explicit merge commits, without force-updating shared history: `fix/p0-policy-and-summary-compat` at `22876fc7cfe409220d9ac1eb4a51208351343772` and `docs/p0-post-merge-housekeeping` at `0d852c2bfd9477b1c4593f05328bf7ec463db237`. Both merge commits use the current develop tree `717bde69e7d52eea696f6b60363661c0ab680372` and include the exact develop head as a parent, so their file trees match develop. The two refs are retained as PR provenance; branch deletion was not available in the connected branch-management operations. `main` remains unchanged at `e0197fcdb9d608c71df74bd576756a1586ecf987`.

The PR used `[skip ci]` by design. No tests, builds, validators, browser checks, PostgreSQL checks or deployments were run. Codex owns validation of the exact merged SHA.


## Final branch alignment after documentation follow-ups — 2026-12-02

Documentation follow-ups [PR #43](https://github.com/ehsanasadi72/agentic-company/pull/43) and [PR #44](https://github.com/ehsanasadi72/agentic-company/pull/44) were merged into develop at `53522329b82b7b09eef8b7fcbb161b2af3bb4196` and `89dc03f15cab0db0eeb2db19f20da96b47c71b9a`, respectively.

After the final documentation merge, the same 18 historical aliases were fast-forwarded without force to `89dc03f15cab0db0eeb2db19f20da96b47c71b9a`. The three squash-merged source refs were also connected to that exact develop tree with non-force merge commits:

| Source ref | Alignment commit | Tree |
| --- | --- | --- |
| `fix/p0-policy-and-summary-compat` | `fd0456228e2b5faaff1ac194e6dcd122068d35ad` | `0c710e0618386c0ddabbde2c70ec296d2cdce59a` |
| `docs/p0-post-merge-housekeeping` | `be7ca0332abbc53b67d67bb472eead198d6f2218` | `0c710e0618386c0ddabbde2c70ec296d2cdce59a` |
| `docs/record-squash-branch-alignment` | `1599dc8ccabcf88740c9dd7c8a8b86a999894499` | `0c710e0618386c0ddabbde2c70ec296d2cdce59a` |

Each retained source ref has zero file differences from current develop; its extra commits preserve the squash-merged source history and connect it to the current integration tree. No force update was used. The repository has no open PRs after these merges. `main` remains unchanged at `e0197fcdb9d608c71df74bd576756a1586ecf987`.

Branch deletion was not available in the connected branch-management operations, so the three merged PR source refs are retained as tree-identical provenance refs rather than destructively removed. All 18 historical aliases point directly at develop. The PRs used `[skip ci]`; Codex still owns all validation on the exact current develop SHA.

## PR #46 — P0 checkpoint documentation sync

[PR #46](https://github.com/ehsanasadi72/agentic-company/pull/46) was squash-merged into develop at `c955577b1122c2fd3235f2aa685a32679964c414`. It refreshes the README and unified roadmap to the final P0 integration checkpoint, distinguishes the P0 code candidate `684ee482d9cdbf319ddf426e5c825f073fa27b23` from later documentation-only changes, and records the current checkpoint in GATE-00 and the M0/M1 implementation report. No product behavior, canonical acceptance status or test evidence changed.

The merged source ref `docs/p0-current-develop-checkpoint` was connected to the exact develop tree without force by merge commit `0571042da855060f5c518a7e6b455a02487c68e4`. Its tree matches the PR #46 integration result; the ref is retained as squash-merge provenance because branch deletion is not exposed by the connected GitHub operations. No tests, builds, validators, browser checks, PostgreSQL checks or deployments were run. Codex remains responsible for exact-head validation.

## PR #48 — UX-07 private draft session boundary

[PR #48](https://github.com/ehsanasadi72/agentic-company/pull/48) was squash-merged into develop at `b0955d684b5b5144553dcbcf0d73729af8326030`. The implementation adds the authenticated read-context generation to private Assistant draft scope: a new session/read-context invalidation clears retained draft text, attachments and pending request metadata, while same-identity permission refreshes preserve drafts. Identity and Workspace isolation remain unchanged. The source implementation commit is `5e952673a1a31dcd7b20c86b15d57be0c47284e8`; the canonical UX-07 status remains `in_progress` pending Codex web/browser evidence.

No tests, test fixtures, builds, browser checks or CI jobs were run by the implementation owner for PR #48. The existing CI run on the preceding develop head `98e54e38a90e14b52aa7c98e1bb8c2493a6f3eed` is separate and does not validate the PR #48 source. Codex owns exact-head validation after integration.

## PR #50 — SQLite model-run view migration

[PR #50](https://github.com/ehsanasadi72/agentic-company/pull/50) was squash-merged into develop at `a51dd48d1fe371361c3c6c5078c96f36bdf9cab4`. Migration 0104 now preserves the exact SQLite `mission_plan_model_outcomes` view definition while Alembic rebuilds `model_runs`, restoring it on both upgrade and downgrade. PostgreSQL retains the direct ALTER path. The Company Constitution error now matches the explicit parent allow-set contract. RUN-02 remains `in_progress`; no tests, fixtures, builds or CI jobs were run by the implementation owner.

## P0 branch alignment — after PR #50

At code checkpoint `a51dd48d1fe371361c3c6c5078c96f36bdf9cab4`, all 18 historical aliases were fast-forwarded (without force) to develop. Nine retained squash-source refs were connected to the same develop tree `abb576c8555e15853491cba9661183e9028d3907` using non-force merge commits: `docs/final-p0-branch-alignment` (`dbc33761a4376a0ef8a9df519bedf9eb10be7922`), `docs/p0-current-develop-checkpoint` (`738973f9a9b86374d7486285b75e986a9c24a0d7`), `docs/p0-post-merge-housekeeping` (`2ee1b6fa6f9ea99ee3c018be63413419dcbe53ed`), `docs/p0-pr46-integration-record` (`3c899e2a22045b5e3f1159bd62315be456c00255`), `docs/p0-pr48-integration-record` (`f7de5968f8d0e1b02315c684759ff2f71c163e28`), `docs/record-squash-branch-alignment` (`82b90a1462e3d59b8943e0bf6a9cc18afb9154d7`), `fix/p0-policy-and-summary-compat` (`3f74858f0519e89c31a27dbfcbe69c95319883e3`), `fix/session-scoped-assistant-drafts` (`97d7722ac6971d9303600b55a5217840c95ca591`) and `fix/sqlite-model-run-view-migration` (`1286c5e3537617e640116123807f401a44ed005d`). Each has zero file differences from the code checkpoint and includes develop as a parent. `main` remains unchanged at `e0197fcdb9d608c71df74bd576756a1586ecf987`. Branch deletion is not available through the connected operations; retained refs preserve PR provenance. No open PRs remained after PR #50.


## M2 RUN-04 — Native decision integration

Branch: `feat/m2-run-04-native-decisions`

The native chat path now recognizes a strict version-1 decision envelope for two cases only: a final answer with references to existing Work Outputs, or one missing required input represented by a bounded single-property answer schema. Ordinary free text and the existing reference-grounded response path remain separate.

The decision receipt is immutable and SHA-256-bound to the workspace, conversation, turn, message, Run, Run version, and context hash. Output references are independently resolved against the current conversation's authorized Work Outputs and must match the stored content hash. Invalid or unavailable references withhold the final response. The model-worker database role receives SELECT/INSERT only on the receipt table.

The current ModelRun schema has no direct task/version relation. The receipt deliberately records null task identifiers rather than inventing a task binding. Actual answer submission and resume remain RUN-06 scope. See the [Codex M2 handoff](CODEX_M2_HANDOFF.md) and [M2 implementation status](M2_IMPLEMENTATION_STATUS.md).

Codex must validate migration 0108, database-role grants, idempotency, transcript behavior, and the focused acceptance cases before this branch is merged. No tests, builds, or deployments were run in this development pass.


## M2 RUN-04 / RUN-05 — Native result and safe stop controls

PR [#54](https://github.com/ehsanasadi72/agentic-company/pull/54) remains a draft development PR against `develop`.

RUN-04 adds strict typed native decisions, immutable hash-bound receipts, current scoped output-reference verification, a bounded input-required contract and API/UI projection. Migration 0108 adds the receipt table. Generic chat Runs currently have no direct task/version relation; the implementation records null task identifiers rather than inventing one.

RUN-05 adds durable pause/cancel intent and a `paused` Run state (migration 0109). Stop intent is checked at provider-call and native read-tool fences. A provider call already in flight may complete; ambiguous results remain unknown; known usage is settled at a safe boundary. Worker recovery preserves the requested pause/cancel reason.

Both cards remain in progress. Codex owns test-source additions, API-unit/API-scope/PostgreSQL/migration validation and browser evidence. This implementation pass ran no tests, builds, or deployments.

## Offline development handoff — 2026-12-03

- Imported full user-supplied Git bundle, retaining original branch tips, remote-tracking refs, stash and archived worktree heads. Original feature head: `9e396dfd645e36d98a4832f3a320614303f2ac84`, 128 commits ahead of the supplied `develop` head `f44f6a9f1f337d2f4edf584e33bce1e27b938042`.
- Continued on `feat/m2-offline-delivery`; initial source commit `3c420c544d9d28a0ade1a49dec92d7505cf29d44` implements partial DEL-03/04/06. Follow-up documentation records only verified Git changes, not acceptance results.
- The supplied bundle had 33 local branch refs. At this handoff, 21 original refs (including develop/main) are ancestors of develop; 12 are not. Keep them all until the remaining histories and live remote state can be reconciled. No remote deletion or merge was attempted. Both develop and main remain at the original supplied head.
- PR #54 is the previous development reference; its live status was not verified. Import the new branch by fetching only its named ref from the updated bundle. Preserve existing local work and do not force-update develop or main.
- The bundle is an offline source handoff, not Codex acceptance. No product tests, build or deployment was performed.

## 2026-12-03 — Development integration candidate

The complete supplied PR #54 source and the offline follow-up are reconciled on the develop lineage. Eleven superseded divergent branch heads were reviewed: each tree is identical to the already integrated historical checkpoint `051bfa081dce721cb7f9153455ca7df59f99cbde`. Their histories are preserved in an explicit merge without reverting the current source. No force update or main change is authorized. The integration uses a development-only checkpoint, not a release or an acceptance claim. Remote publication must compare the exact live base/head and verify the resulting tree; keep remote aliases if deletion is unavailable. The local bundle preserves archived heads and stash refs. See M2_IMPLEMENTATION_STATUS.md and CODEX_M2_HANDOFF.md for remaining work.

## M3 development branch — 2026-12-03

[Draft PR #55](https://github.com/ehsanasadi72/agentic-company/pull/55) uses `feat/m3-team-identity` from exact develop `07b73469bec07a350719c38d5da3618d2eab538b`. Code checkpoint `9ba11361e6144f37f18d5c189cc4c4a642cad8b8`. The branch has unique unmerged work and must not be deleted or moved. M3 implementation and acceptance remain incomplete; see M3_IMPLEMENTATION_STATUS.md and CODEX_M3_HANDOFF.md. Main and develop were not modified by this checkpoint. Historical aliases remain untouched. No tests/builds/deployments/acceptance runs initiated.

## 2026-12-03 M3 identity checkpoint

Draft [PR #55](https://github.com/ehsanasadi72/agentic-company/pull/55) on `feat/m3-team-identity`; implementation checkpoint `da9ad5da0444fbc53ae770cd0a6e02cc1b8c4f0c`. Six additional source commits since the initial M3 documentation checkpoint, covering managed mapping/revocation, separate scoped service identity, search/authorization and import hardening. M3 ledger: 17 in progress, 2 not started, 0 accepted. No merge into develop, no changes to main, no test/build/deploy/acceptance execution. Codex handoff records the verification boundaries and actual outstanding implementation. Do not treat the limited managed Viewer and service metadata slices as full M3 completion.

## 2026-12-03 — M2/M3 source integration

- Base develop: `07b73469bec07a350719c38d5da3618d2eab538b`.
- M2 source head: `59d0d6c56e762899d00906fa4bf5a36a90fc49db`; M3 source head: `920a03835d6614ecaacff632076914bde9dcf3b4`; combined source commit: `a09022acd4c85be37da9b8aacf1ce8451574a85a`, preserving both parents. Database role policies and grants reconciled without force updates.
- PR #55 is the combined development integration record. Promotion into develop does not imply acceptance or release readiness. Main remains untouched.
- Delete only feature refs proven to be ancestors of the resulting develop head; the connected API lacks a branch-delete operation. Retain all unmerged refs, and use an explicit local Git cleanup with a fresh fetch and an exact SHA lease if remote deletion is unavailable. No deletion claim from this document.
- README and both roadmaps use the same ledger-derived coverage and acceptance counts. Future implementation commits should refresh those counts, implementation status and Codex handoff in the same change.

## 2026-12-03 — M2/M3 bounded execution checkpoint

[PR #56](https://github.com/ehsanasadi72/agentic-company/pull/56) from `9035e29517a25721ba95cd99b3efb057c7dc0f2e`; implementation head `a041d68ead457ee44b24d2d545cb41e55d664f27`; branch `feat/m2-m3-runtime-hardening`. Source commits 453958ae4d86538277b81f7c9817d69ad6cc0046, fabb09404dc82c64b2af578659fcfd3e22ae641e, 4e72810d19e2e6e8a0a7c1818d9862414e2e5e98, a041d68ead457ee44b24d2d545cb41e55d664f27. README, both roadmaps, both progress ledgers, changelog, milestone status and Codex handoffs updated together. Development-only integration into develop; neither milestone is complete, no acceptance claimed, main untouched. No tests, builds, migrations or deployment were executed. Remote feature refs may be deleted only after verifying merge ancestry; connected GitHub API lacks branch-delete. Do not rewrite refs or delete unmerged branches.

## 2026-12-03 — Native document workflow checkpoint

[PR #57](https://github.com/ehsanasadi72/agentic-company/pull/57), branch `feat/m2-m3-document-workflow`, base `727a9f323e4e90126158c51e51815e97d077d2d6`, implementation head `3b8f9d688288b9c0de700dfd3c3daf944ffcdaca`. Source commits b5b951a55e2ae4d05595690e41043a400991d4b8, 8def032e12d49e4e49decec5fe6cffe33e80f9a5 and 3b8f9d688288b9c0de700dfd3c3daf944ffcdaca. Both progress ledgers, all roadmap snapshots, status and Codex handoffs are synchronized. No tests, builds, deployment or new acceptance evidence. Main is not a target. Delete only merged feature refs after verifying ancestry; the connected API lacks branch-delete.

## 2026-12-03 — Branch audit and Knowledge pagination (PR #58)

At develop `a3900d8e2527c44f30f1865506d428cdb9b8ba95`, the GitHub connector returned 37 branches (main, develop and 35 historical refs) and zero open PRs. All 35 historical refs were compared by their 18 unique head SHAs against develop; each was strictly behind, with zero ahead commits. No branch had unique unintegrated commits at that checkpoint. The connector does not expose branch deletion; retain refs without rewriting history. Main is not a target.

[PR #58](https://github.com/ehsanasadi72/agentic-company/pull/58) continues KNW-03 on `feat/knw-03-knowledge-search-pagination` from the exact develop base, with source commit `045bbe5f2bc2ef735d273a0c1a10f76040800140`. The actual reserved source paths are knowledge_search.py, work_search.py, apps/web/src/api.ts and WorkSearch.tsx (federated-search-contract). Existing acceptance evidence and dependency gates remain unchanged. No migration, tests, builds, deployment or CI execution by the implementation owner; Codex owns the validation handoff.

## 2026-12-03 — DEL-05 advisory-return hardening

- Branch `fix/m2-delegation-return-lineage` started from `aca6ef8224a0a88a5e0f8483852cb778f961b611`; source `4bfffa059e72e4490775a68d1e0e1bbec3f2f733`; [PR #59](https://github.com/ehsanasadi72/agentic-company/pull/59) targets develop.
- Reserved scopes: mission task consultation and delegation receipt verification, interaction-worker grants and role checks, DEL-05 implementation ledger and Codex handoff. No release-branch edits or test/build/deploy actions.
- Preserve acceptance status and historical evidence. Codex owns role rollout and validation.

## 2026-12-03 — Native resource history (M5)

[PR #60](https://github.com/ehsanasadi72/agentic-company/pull/60), branch `feat/m5-native-resource-history`, base `b87a5d8011126f2c0ca405f28b86c9c2b5bb3281`, source `69baa60af83e3bc8d4f40da6ae0d3dc173b2dbda`. Adds migration 0119, transactional profile revisions, typed Agent/Skill reads and contextual comparisons. Exact file/lock ownership and acceptance boundaries: [M5 implementation status](M5_IMPLEMENTATION_STATUS.md) and [Codex M5 handoff](CODEX_M5_HANDOFF.md). Preserve prior acceptance evidence; no tests, builds, validators or deployment performed. Main remains the published branch.

- [PR #61](https://github.com/ehsanasadi72/agentic-company/pull/61) — M5 native configuration repository and reviewed merge. Base `d1d50f2`; source `95b4b8e2592a71e3b431034d350f175a486794df`; migrations 0120/0121. Code and docs only, acceptance pending; no test/build/deploy initiated.

## 2026-12-03 — Native routine contract (M4)

[PR #62](https://github.com/ehsanasadi72/agentic-company/pull/62), branch `feat/m4-native-routine-contract`, base `51b9d4d7a3761de0845a8a97f4d96de0c89b537f`, source `35508d1d21b5e4b94ac88c7f2e2e5e452865f0c4`. Migration 0122; immutable routine definition and review, bounded schedule preview, contextual Goals UI. Source scopes/limitations in [M4 implementation status](M4_IMPLEMENTATION_STATUS.md); Codex owns test/build/validation/deploy via [handoff](CODEX_M4_HANDOFF.md). No scheduler activation or occurrence dispatch implemented. No accepted evidence changed.

- [PR #63](https://github.com/ehsanasadi72/agentic-company/pull/63) — M2 work and review continuity. Base `3d503eb`, source `e909321b0c4f246d3cb2597fa8cd109b8dd84ca5`; UX-08/11/12/13/14/16 source work only; Codex acceptance pending.

- [PR #64](https://github.com/ehsanasadi72/agentic-company/pull/64) — M5 release candidates, portable reference manifests, additional resource revision adapters and actual private Run configuration pin. Base `89bfbfe`, source `9c31ca6f73d8e57313c5559d62866ccec2526b6e`. Validation pending; no deployment/activation.

- [PR #65](https://github.com/ehsanasadi72/agentic-company/pull/65) — M4 signed occurrence intents, attention, MCP read, Workbench document/screenshot/public capture and multi-file proposal/overlay source. Base `c60e9b3`, source `ad5bf9241733c5330126a004a5c4fab520eef809`. Validation pending; no deployment/activation.

- [PR #66](https://github.com/ehsanasadi72/agentic-company/pull/66) — TOOL-05 second reviewed Staging draft summary effect, separate target adapter and explicit UI. Base `938ab23`, source `89567f13c861468795032c5fe82d09188c2c6537`. Provider and Codex acceptance pending.

- [PR #67](https://github.com/ehsanasadi72/agentic-company/pull/67) — E-GIT-02 offline Git object bridge and explicit native import. Base `075d086`, source `2842e227b59bfa790311062354f37af4c0c29840`; Codex acceptance pending.

- [PR #68](https://github.com/ehsanasadi72/agentic-company/pull/68) — TOOL-02 scoped offline Workbench job, separately signed receipt, bounded artifacts and Run inspection UI. Base `76c3e71`, source `8b8f71c6ca364443871545049fa6cfad7e601e44`; Codex acceptance pending. All 104 implementation-bearing M0–M5 cards have a source checkpoint; this does not certify their completion.

## Offline reconciliation and branch audit — 2026-12-05

See [the exact reconciliation](OFFLINE_RECONCILIATION_20261205.md). At PR #69 head, all 47 extra remote branches had zero ahead commits; no further source merge was needed. Physical deletion is pending supported ref deletion. The historical offline M2 integration tree matches the recovered develop tree; the four M6 offline paths are preserved without overwriting newer code or ledgers. The main WIP stash is not applied. Main is unchanged; no test, build, deployment or new acceptance is claimed.

## 2026-12-05 — M6/M7 integration and branch audit

PRs #82–84 merged to develop. See [the exact checkpoint](M6_M7_INTEGRATION_20261205.md) for merge SHAs, canonical coverage and 62 ancestor-proven non-main/non-develop branch tips. No physical deletion is claimed. M6 implementation remains partial; M7 source coverage is 8/12. Codex owns acceptance.

## Codex integration and branch cleanup — 2026-12-06

The branch cleanup verified 53 remote topics against develop `2a7d1c6dde6505179de15d27b8b394f5c94f4dce`. Each exact tip was an ancestor of develop. Codex saved the tips locally under `refs/archive/merged/` and removed those remote topics in one atomic Git operation. The 18 documented aliases, the two open review branches, develop and main were present immediately afterward.

Reviewed changes for Local installation and dispatch, private recovery, native scope, model interruption and Team readiness are documented in the [M9 integration evidence](../acceptance/m9-integration-evidence.md), [private recovery](../acceptance/m8-private-recovery.md), [native scope](../acceptance/m8-native-scope.md), [native interruption](../acceptance/m8-native-recovery.md) and [capacity observations](../acceptance/CAPACITY.md). Main remains at `f44f6a9f1f337d2f4edf584e33bce1e27b938042`. Production release approval is separate.

[PR #102](https://github.com/ehsanasadi72/agentic-company/pull/102) merged at `ca8c7674ce2abbecbdf21dd028cbd34cf2068864`. Its tree matches the successful hosted merge-candidate run. The verified topic tip was archived locally before the merged topic was removed. [Keycloak acceptance](../acceptance/IDENTITY.md).

[PR #103](https://github.com/ehsanasadi72/agentic-company/pull/103) records the exact DEL-01 source and regression gates in [work-output acceptance](../acceptance/m2-work-outputs.md).

[PR #104](https://github.com/ehsanasadi72/agentic-company/pull/104) records exact API-02 source and repeatable-read service evidence in [Work summary acceptance](../acceptance/m1-work-summary.md).

[PR #105](https://github.com/ehsanasadi72/agentic-company/pull/105) refreshes resource ownership and records the reviewed A-01 and E-FND-01 plan and documentation gates in [foundation contract acceptance](../acceptance/m0-foundation-contracts.md).

[PR #106](https://github.com/ehsanasadi72/agentic-company/pull/106) records the verified chat framing and historical digest correction in [native context evidence](../acceptance/m2-context-framing.md). CTX-01 remains in progress for the additional call paths.
