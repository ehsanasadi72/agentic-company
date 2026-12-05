# Offline source reconciliation and branch audit

**Checkpoint: 2026-12-05.** The GitHub connector read the exact online integration head `c4468c04f725306fe0a239886968494d79d540bd` (PR #69) and the unchanged release head `f44f6a9f1f337d2f4edf584e33bce1e27b938042`. No open pull requests existed at the audit checkpoint. This is Git/source metadata review, not runtime, test or release acceptance.

## Recovery bundle reconciliation

The original `agentic-company-develop-integrated.bundle` contains recovered develop `07b73469bec07a350719c38d5da3618d2eab538b` and an offline integration archive at `fe2d510654617c057c25c91d594c7fbc34cbbbe3`. Both have exactly the same Git tree `90d871209630be85523c7e47efe6b994ec3cec9a`. The online recovered develop commit has that same tree and is an ancestor of the audited online head (zero ahead, exact merge base). Therefore the earlier local M2 integration and branch reconciliation do not contain a net source delta requiring a second merge. The offline-only M2 delivery archive `d7ec7c1eb453a206d6547c9340caffa104677a31` and the local integration archive SHA are not remotely resolvable; preserve the original bundle for their provenance. The source tree equality establishes incorporation of the integrated local state, not identity of all local commit objects or preservation of every historical intermediate change. Do not replay old source over newer work.

The M6 reviewed bundle `ac777dcb96809b54af26d3efff7d174123a51b85` differs from the recovered develop in exactly four added paths:

| Path | Exact blob SHA | Integration |
| --- | --- | --- |
| apps/api/agentic_company/m6_registry_contracts.py | 39354306f6dc2d8ac87cc6358d2fdb3f86e80777 | Verified at PR #69 develop |
| apps/api/agentic_company/m6_skill_archive.py | 6c2dfdef670097d03e9b444203357a559a55b7b3 | Verified at PR #69 develop |
| docs/plan/M6_OFFLINE_CANDIDATE.md | 2fc1c6921cbb4e9b520d4231ce2ff8eadc3d8c5a | Exact historical document added in this reconciliation |
| docs/plan/M6_OFFLINE_REVIEW.md | 0fe3856e88480d39692c7a23b2d49ba92f5caae3 | Exact historical document added in this reconciliation |

The two offline documents are immutable historical snapshots. Their old blocked-connection language and historical progress counters are not current status; use [M6 implementation status](M6_IMPLEMENTATION_STATUS.md) and [program roadmap](PROGRAM_ROADMAP.md). No source or ledger is overwritten by old counts. All four source and documentation changes are now included in the proposed reconciliation tree. PR #69 already recorded the current ledger and Codex handoff. M6 remains partial (3/18 cards started; no acceptance).

The original bundle also retains a personal WIP stash `00e7f3b1092a08ca159c54eeaf676781bd4ee745` on main, changing the Makefile default Python executable from python3 to python3.12. This is not a committed development-owner M6 change and is not in the reviewed M6 bundle. It remains unmodified and unapplied; the current online Makefile retains python3. No main changes or private stash upload were performed.

## Remote branch audit

All 47 non-main/non-develop refs present at this checkpoint were checked against the exact audited develop SHA using the connector compare operation. Each returned zero ahead commits and its exact tip as the merge base. There was no unique unmerged commit history in these branches at the audit time; no additional merge is required. Branch name, tip and result are recorded below. A later branch movement invalidates the deletion assessment for that ref. Preserve main and develop; do not force-update or delete a changed branch. Historical links should use immutable commit references rather than deleted branch aliases.

| Branch | Audited tip | Ahead of develop |
| --- | --- | ---: |
| `design/workspace-experience-v2` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `docs/codex-p0-validation-handoff` | `f15d8313cd9969ac71335885629bfb64033003b7` | 0 |
| `docs/final-p0-branch-alignment` | `c79744fc35f49b62726a9ee09d5225db10ad4992` | 0 |
| `docs/p0-current-develop-checkpoint` | `3c153cb3585c25f76a4da5f98eb33bbb62b7fb2c` | 0 |
| `docs/p0-final-code-checkpoint` | `da05e3a8e87d9e00b3efeb63ae93f6b08b07af3c` | 0 |
| `docs/p0-post-merge-housekeeping` | `b2d03e4fe0ec281f0d4f8fe18c4713c032f2d1d1` | 0 |
| `docs/p0-pr46-integration-record` | `409b61f49a334f6a449bee9e2929bb5c7058c9cd` | 0 |
| `docs/p0-pr48-integration-record` | `73e9004fbd7f1644020eebe4778e130ab5074904` | 0 |
| `docs/record-squash-branch-alignment` | `7519489b972279394a5535210e4111d872771fa8` | 0 |
| `docs/ui-ux-guidance` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/complete-m0-m1` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/e-git-02-config-bridge` | `8dcb34644bd7e8ac4c4897a9342ba09431964f75` | 0 |
| `feat/knw-03-knowledge-search-pagination` | `08856f602c3d37138ab8281b55f50dc700da5503` | 0 |
| `feat/m0-m1-code-completion` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/m2-call-context-provenance` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/m2-complete-development` | `fb902b935a405714bede60125360269b6eb497db` | 0 |
| `feat/m2-consultation-context` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/m2-ctx-01-manifest` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/m2-del-01-work-outputs` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/m2-evidence-integrity` | `59d0d6c56e762899d00906fa4bf5a36a90fc49db` | 0 |
| `feat/m2-m3-document-workflow` | `c77885d92a799781668b37c84fd36d1db4a1cc80` | 0 |
| `feat/m2-m3-runtime-hardening` | `e2572cac206d7d32a7613a2e74e04c29cb3747ee` | 0 |
| `feat/m2-native-read-runtime` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/m2-run-04-native-decisions` | `a9146b6d322611e9b7e511c28d4512e6724c502c` | 0 |
| `feat/m2-tool-01-capabilities` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/m2-work-review-continuity` | `27d89f2a50a7f804926b2ddb44881d9712a595eb` | 0 |
| `feat/m3-team-identity` | `e16ccb7664cea078364bf1a79674dcef55c79eab` | 0 |
| `feat/m3-workspace-invitations` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/m4-native-routine-contract` | `017347fa41f73330b30b18969e24ac18eb8ee696` | 0 |
| `feat/m4-occurrence-workbench` | `61b42cc57b3f6e3a592f8381f0a78063670ccd7e` | 0 |
| `feat/m5-native-config-repository` | `cb61d0b62184d13fbf58fc1645eff178f4de9b84` | 0 |
| `feat/m5-native-resource-history` | `37d771a05b762e4411fa672df00ef0300a11c6fb` | 0 |
| `feat/m5-release-portability` | `d04f7b5d8d95a785b094d48b113339be07ffdb18` | 0 |
| `feat/m6-registry-foundation` | `78edcffd134aba0318e5d99bf62139d8f0559892` | 0 |
| `feat/native-platform-foundation` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/tool-02-workbench-job-bridge` | `04fa95b890b6f049cf63125171c644f74b308893` | 0 |
| `feat/tool-05-draft-summary-effect` | `20a67b15eef66879f8055836fb98d8c989e6b4cf` | 0 |
| `feat/workspace-design-recovery` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `feat/workspace-first-work` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `fix/m2-delegation-return-lineage` | `764f99a1d58f62b9999a67ed925cc9e4f89dd0d9` | 0 |
| `fix/p0-policy-and-summary-compat` | `553e643b6ef851a761c7fff945d24b2da4df8859` | 0 |
| `fix/session-scoped-assistant-drafts` | `9cc948ee04fe8e58128e86b7d46465739f467e64` | 0 |
| `fix/sqlite-model-run-view-migration` | `a6fa1bba4f87ade67e048dac22622c7903cbc77b` | 0 |
| `fix/ux-home-320-prompt-overlap` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `fix/ux-home-320-prompt-overlap-final` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `fix/ux-home-320-prompt-overlap-reviewed` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |
| `fix/ux-home-320-prompt-overlap-verified` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | 0 |

### Physical deletion status

The GitHub connector exposes branch listing, comparison, creation, and ref update, but no delete-ref operation. No remote branch deletion is claimed. The 47 audited refs are deletion candidates, not a list of already deleted refs. The reconciliation branch created after this snapshot is not in the table; assess it after its PR merges. The cleanup operator must re-read every tip and confirm ancestry on the current develop before deleting; never rewrite history or delete main/develop. This audit does not authorize applying unrelated WIP or changing workflows merely to delete refs.

## Codex ownership

No test, build, deployment, acceptance command, or CI rerun was executed by the development owner. All M0–M6 verification and release acceptance remain Codex-owned. The acceptance ledgers are unchanged.
