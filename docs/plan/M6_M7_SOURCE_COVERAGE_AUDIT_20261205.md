# M6–M7 source coverage and branch reconciliation

Date: 2026-12-05. Audited online develop: `e4b00ad05d3367bde2af97b91ebf37abdc813254`. Main remains `f44f6a9f1f337d2f4edf584e33bce1e27b938042`. No open PRs at the snapshot.

## Merged development work

| PR | Scope | Merge SHA |
| --- | --- | --- |
| [#86](https://github.com/ehsanasadi72/agentic-company/pull/86) | OAuth resource metadata and shared bounded MCP App sessions (0131) | `5caaccd411076cbb83586d91e952a3090628a35f` |
| [#87](https://github.com/ehsanasadi72/agentic-company/pull/87) | Versioned Skill suites and exact Run comparison (0132) | `2aa954fc5ad4b56a37ad93fbc7d26a94f2486c24` |
| [#88](https://github.com/ehsanasadi72/agentic-company/pull/88) | Reviewed per-turn extractive compaction (0133) | `b27f05515a4e1802abc9e41849e286361a90890c` |
| [#89](https://github.com/ehsanasadi72/agentic-company/pull/89) | Evaluated Skill improvement staging, provenance and independent review/activation fences (0134) | `e4b00ad05d3367bde2af97b91ebf37abdc813254` |

M6: 17/18 canonical source coverage (94.4%), 17/17 development/decision cards. M7: 11/12 canonical source coverage (91.7%), 11/11 development cards. Combined development card coverage: 28/28. Whole program: 132/171 source coverage (77.2%), 8/171 accepted (4.7%). These are coverage counts, not a claim of 100% functional implementation. E-GATE-03 and E-GATE-04 remain open. Live/functional/runtime checks, full protocol capabilities and M7 live evaluation/canary or model-generated memory features are incomplete or unverified. Consult the current implementation status and Codex handoffs. No test, build or deployment by the development owner.

## Branch audit

The previous audited checkpoint `bfb0939f66398492c674f2c5f823881c8e2161c6` is an exact ancestor of the audited develop (ahead=0, merge base equal to that checkpoint). Its 63 noncanonical refs match the previous audit's exact tips plus the merged audit branch. Each of the four newly added branch heads was independently compared to develop and is an exact ancestor (ahead=0, merge base equal to its head). All 67 noncanonical refs at this snapshot have no unique commits relative to develop and are unprotected. Preserve main and develop. No additional feature merges are required for these refs.

| Branch | Exact audited tip | Proof |
| --- | --- | --- |
| `design/workspace-experience-v2` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `docs/codex-p0-validation-handoff` | `f15d8313cd9969ac71335885629bfb64033003b7` | unchanged prior audited tip + ancestor checkpoint |
| `docs/final-p0-branch-alignment` | `c79744fc35f49b62726a9ee09d5225db10ad4992` | unchanged prior audited tip + ancestor checkpoint |
| `docs/m6-m7-integration-checkpoint` | `d6b8c63b6b599fa9b2ac3f353773125a957623e5` | unchanged prior audited tip + ancestor checkpoint |
| `docs/offline-reconciliation-20261205` | `cbe439b5cf344a4dfe8559dd8a1e73fa9948968e` | unchanged prior audited tip + ancestor checkpoint |
| `docs/p0-current-develop-checkpoint` | `3c153cb3585c25f76a4da5f98eb33bbb62b7fb2c` | unchanged prior audited tip + ancestor checkpoint |
| `docs/p0-final-code-checkpoint` | `da05e3a8e87d9e00b3efeb63ae93f6b08b07af3c` | unchanged prior audited tip + ancestor checkpoint |
| `docs/p0-post-merge-housekeeping` | `b2d03e4fe0ec281f0d4f8fe18c4713c032f2d1d1` | unchanged prior audited tip + ancestor checkpoint |
| `docs/p0-pr46-integration-record` | `409b61f49a334f6a449bee9e2929bb5c7058c9cd` | unchanged prior audited tip + ancestor checkpoint |
| `docs/p0-pr48-integration-record` | `73e9004fbd7f1644020eebe4778e130ab5074904` | unchanged prior audited tip + ancestor checkpoint |
| `docs/record-squash-branch-alignment` | `7519489b972279394a5535210e4111d872771fa8` | unchanged prior audited tip + ancestor checkpoint |
| `docs/ui-ux-guidance` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/complete-m0-m1` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/e-git-02-config-bridge` | `8dcb34644bd7e8ac4c4897a9342ba09431964f75` | unchanged prior audited tip + ancestor checkpoint |
| `feat/knw-03-knowledge-search-pagination` | `08856f602c3d37138ab8281b55f50dc700da5503` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m0-m1-code-completion` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-call-context-provenance` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-complete-development` | `fb902b935a405714bede60125360269b6eb497db` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-consultation-context` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-ctx-01-manifest` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-del-01-work-outputs` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-evidence-integrity` | `59d0d6c56e762899d00906fa4bf5a36a90fc49db` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-m3-document-workflow` | `c77885d92a799781668b37c84fd36d1db4a1cc80` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-m3-runtime-hardening` | `e2572cac206d7d32a7613a2e74e04c29cb3747ee` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-native-read-runtime` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-run-04-native-decisions` | `a9146b6d322611e9b7e511c28d4512e6724c502c` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-tool-01-capabilities` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m2-work-review-continuity` | `27d89f2a50a7f804926b2ddb44881d9712a595eb` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m3-team-identity` | `e16ccb7664cea078364bf1a79674dcef55c79eab` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m3-workspace-invitations` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m4-native-routine-contract` | `017347fa41f73330b30b18969e24ac18eb8ee696` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m4-occurrence-workbench` | `61b42cc57b3f6e3a592f8381f0a78063670ccd7e` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m5-native-config-repository` | `cb61d0b62184d13fbf58fc1645eff178f4de9b84` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m5-native-resource-history` | `37d771a05b762e4411fa672df00ef0300a11c6fb` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m5-release-portability` | `d04f7b5d8d95a785b094d48b113339be07ffdb18` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-a2a-scoped-federation` | `20e791daec037912c74fb8d2367e221edaa4c7a6` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-acp-native-coding` | `06c271db5a9401232dcbbe6d3e809d9543f84cb8` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-discovery-shared-app-sessions` | `1fa759df6a051f9690034eac464987a47ee8e9c3` | direct comparison |
| `feat/m6-event-and-openapi-adapters` | `67683faba2b084498b8308c7fa6e8a433556e53e` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-interop-provenance` | `7d5b24696a26f234a98fbc7eeab6ece9b8099b53` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-mcp-session-read` | `5adc07175d04bbd977e7b2cdd0d2dc0b01ee6872` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-native-mcp-read` | `e572feccc72222ceb8c301a8a3aeabc70cd2eb3a` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-native-registry` | `8ac64585e0d828468c729aba33e624c5ec6f0415` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-protocol-studio-decisions` | `9c8af9ddc9375e5f9bd848ad74a8f5e6915cae2f` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-registry-foundation` | `78edcffd134aba0318e5d99bf62139d8f0559892` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-reviewed-mcp-proposal` | `299678b0c32356770eb20ee6be2ff02728ca18f2` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-safe-review-surfaces` | `74843fb8285b644c31cc243d214554894fe81d08` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-skill-quarantine` | `701fe1095a8a11b3639945095621bc89e114e3c6` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m6-virtual-mcp-grant-gateway` | `adcbb7a8f177c8f9145711f7bcbbd10766f8224a` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m7-native-evaluation-pipeline` | `68f1d91c3d79cbc69df1677faf9deb2e3953594f` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m7-reviewed-conversation-compaction` | `de0e0794e6b93677785ec0db9364dfd1fa7b9612` | direct comparison |
| `feat/m7-reviewed-improvement-changes` | `0683207756062e32ef8ec57f88cc6925a99b4209` | direct comparison |
| `feat/m7-reviewed-memory-studio` | `b78dbc4bb994333da50fdde66bda17fabf3c6ef3` | unchanged prior audited tip + ancestor checkpoint |
| `feat/m7-skill-evaluation-suites` | `41930968d774756793bc905fdf1034c5edf5abf5` | direct comparison |
| `feat/native-platform-foundation` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/tool-02-workbench-job-bridge` | `04fa95b890b6f049cf63125171c644f74b308893` | unchanged prior audited tip + ancestor checkpoint |
| `feat/tool-05-draft-summary-effect` | `20a67b15eef66879f8055836fb98d8c989e6b4cf` | unchanged prior audited tip + ancestor checkpoint |
| `feat/workspace-design-recovery` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `feat/workspace-first-work` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `fix/m2-delegation-return-lineage` | `764f99a1d58f62b9999a67ed925cc9e4f89dd0d9` | unchanged prior audited tip + ancestor checkpoint |
| `fix/p0-policy-and-summary-compat` | `553e643b6ef851a761c7fff945d24b2da4df8859` | unchanged prior audited tip + ancestor checkpoint |
| `fix/session-scoped-assistant-drafts` | `9cc948ee04fe8e58128e86b7d46465739f467e64` | unchanged prior audited tip + ancestor checkpoint |
| `fix/sqlite-model-run-view-migration` | `a6fa1bba4f87ade67e048dac22622c7903cbc77b` | unchanged prior audited tip + ancestor checkpoint |
| `fix/ux-home-320-prompt-overlap` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `fix/ux-home-320-prompt-overlap-final` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `fix/ux-home-320-prompt-overlap-reviewed` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |
| `fix/ux-home-320-prompt-overlap-verified` | `051bfa081dce721cb7f9153455ca7df59f99cbde` | unchanged prior audited tip + ancestor checkpoint |

**Deletion status:** GitHub connector exposes no branch/ref deletion action. No branches were physically deleted. Recheck the live tip and ancestry before deleting each ref; never delete main or develop. This record itself is proposed on a new documentation branch and does not include that subsequent branch in the audited snapshot.
