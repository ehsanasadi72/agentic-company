# Codex integration validation — 2026-12-05

[PR #96](https://github.com/ehsanasadi72/agentic-company/pull/96) targets develop. The pass started from `f8b0d88cd2293a1f0be9de50bea49337c0617e59` (tree `d2a56ac0a208dfafba4684416d84813a00aad7b7`). The review branch records **9/171 accepted cards**, including QA-02. The release packet is blocked by unfinished program cards and missing integrated evidence.

## Source and execution

| Check | Exact execution source | Observed result |
|---|---|---|
| Baseline API tests | `f8b0d88cd2293a1f0be9de50bea49337c0617e59` | `pytest -n4 -ra -q apps/api/tests`: 916 passed, 136 failed, 177 skipped, 3 errors. |
| Baseline failure rerun | `9180b63402ad7b383813e4e0a2f3463a0f574207` | Reran the exact 139 failed and errored node IDs from baseline JUnit. 91 passed and 48 failed at that checkpoint. |
| Complete API suite | `6fd93584b4734c4bc9767aed519eb3e73b5fcabf` | 1,055 passed, 177 skipped, zero failures or errors. All 139 baseline failed or errored node IDs passed. The separate PostgreSQL runs cover named role and migration cases. |
| Script suite | `cdfb83ed81e01fa2f27225e68d61cc92286005dc` | 286 passed, 1 skipped and 92 subtests passed. The Docker-dependent role-file copy case passed in a separate enabled run with the rest of that module (4 passed). |
| Web | `9180b63402ad7b383813e4e0a2f3463a0f574207` | Node.js 24.21.0 production build passed. 139 tests passed. Vite reported the existing Component Sheet mixed-import split warning. |
| Browser | `3f18e83223dcc55d26dd089611d15963354ff8b6` | Playwright 1.55.0 and Chromium 140.0.7339.16. 14 passed at 1366×768 dark and 390×844 light. Created a keyless task, saved a private Assistant request, confirmed the exact turn, processed a deterministic native worker reply and verified both records across API restart. Zero live provider calls. |
| PostgreSQL migration scope | `9180b63402ad7b383813e4e0a2f3463a0f574207` | 130 PostgreSQL cases passed using fresh marked databases. Actual historical fixture data, upgrade/refusal behavior and scoped constraints were exercised. |
| PostgreSQL restricted roles | `9180b63402ad7b383813e4e0a2f3463a0f574207` | 28 selected role-backed and planning cases passed, 7 deselected by `-k "postgres or role"`. Includes real API/worker role privileges, model dispatch, Assistant image revocation and planner visibility with deterministic provider responses. |
| PostgreSQL upgrade and restore | `98f0e956f289ffb4d2158a3825a7daad8126917c` | Migrated the published main schema `mission_contracts_and_documents` to `0137_signed_skill_packages` in a disposable PostgreSQL 17 database. Dumped and restored to an empty database. The synthetic workspace survived. Parity matched 149 tables and deployment readiness checked 35 critical constraints. The restored data audit passed 737 checks. |
| Restored-authority inspection | `9180b63402ad7b383813e4e0a2f3463a0f574207` | `restore_integrity --expected-db-revision 0137_signed_skill_packages` passed 16 inventory checks. This was an isolated synthetic restore. |
| Plan tools | `9180b63402ad7b383813e4e0a2f3463a0f574207` | 60 tests and 4 subtests passed across the candidate inspector and both plan tools. |
| Catalog and documentation | `40e8e7ef34f854cb3fc03797d57fbf906989f1e4` | Core and program validators, strict MkDocs build, public-language scan and static checks passed. |
| Docker with separated roles | `cdfb83ed81e01fa2f27225e68d61cc92286005dc` | Ran the opt-in role overlay in a fresh loopback Compose project. Migrations, checkpoints, all configured role grants, HTTP smoke and restricted API readiness passed. |
| Docker Local and restart | `3f18e83223dcc55d26dd089611d15963354ff8b6` | Ran in a separate loopback Compose project. API/Web smoke passed, the planner remained running with zero automatic restarts, and a synthetic Workspace persisted across API and planner restart. All 12 worker kinds reported recent heartbeats. Reservation observation returned zero outstanding and zero inconsistent reservations. |
| Complete script suite | `6fd93584b4734c4bc9767aed519eb3e73b5fcabf` | 290 passed and 98 subtests passed. Local Docker cases were enabled. |
| Reviewed execution and deployment regressions | `0a65e6ab712a35eaa63466e6a119715d8df280e7` | 148 tests and 59 subtests passed across private admission, model dispatch, Assistant follow-up, Run projection, Local migration handling and browser harness guards. |
| Packaged Local and restricted roles | `2deaf4d36d52b7d0078b8a98737c00302773f88f` | Both isolated stacks passed HTTP smoke. The Local synthetic Workspace survived API and planner restart, and all 12 worker kinds reported fresh observations. All 13 role-separated process containers reported their expected PostgreSQL identity. |
| Restricted role CI | `2deaf4d36d52b7d0078b8a98737c00302773f88f` | 27 real PostgreSQL cases passed with zero skips locally, and seven focused harness and migration cases passed. The hosted role job used merge checkout `927acf690f348503b1ce8a14cdc21e0a3f4159d1` with the identical tree `bf0d944bc4411b8cfb54f54ea8cd14a87751fc62`. [Hosted role receipt](https://github.com/ehsanasadi72/agentic-company/actions/runs/47576332228/artifacts/15956710493) |
| Effective protected-write privileges | `2deaf4d36d52b7d0078b8a98737c00302773f88f` | Five catalog cases passed under the packaged model-worker login. Table-level INSERT, UPDATE, DELETE and TRUNCATE and column-level INSERT were denied on approvals, model configuration and tool grants. The only permitted column-level updates were the declared worker locks and tool-call counter. |
| Current Web and browser | `2deaf4d36d52b7d0078b8a98737c00302773f88f` | 139 Web tests and production build passed. Recovery fixture passed 130 browser checks in five widths and both themes with Playwright 1.62 and Chromium 151. The separate real disposable Local API and deterministic-worker journey passed 14 checks with Playwright 1.55 and Chromium 140. |
| Complete hosted integration checks | `927acf690f348503b1ce8a14cdc21e0a3f4159d1` | Same tree as `2deaf4d`. API: 1,059 passed and 177 skipped. Scripts: 293 passed, 1 skipped and 98 subtests passed. The Docker-dependent script also passed in the clean-install job. Web tests/build, role job, clean Local installation and both browser fixtures passed. [GitHub CI](https://github.com/ehsanasadi72/agentic-company/actions/runs/47576332228) |

The browser baseline identified an enabled Assistant confirmation beside “Readiness unknown.” The corrected client includes the stored turn ID in the existing scoped server request. The browser rerun checked the updated state through the normal Home, Task and Assistant routes.

The baseline installation exposed a planner view missing from Local metadata bootstrap. The candidate provisions that view for Local bootstrap and uses Alembic before enabling the restricted database roles. The migrated standalone readiness check loads the same complete table registry as Alembic. No migration file or schema revision was added.

The review found concurrency defects in queued Assistant consent and stop settlement. The admission transaction now preserves the originally bound follow-up, and settlement honors the current persisted pause or cancel while retaining the send fence. The first hosted recovery fixture failed on an outdated swatch count. Subsequent runs exercised dynamic fixture updates and exposed command-menu dismissal and focus defects. The current recovery and persisted journeys passed on the source recorded above.

## Installed image IDs

| Build | API | Web |
|---|---|---|
| Role-separated Local, `cdfb83e` | `sha256:c94a4f2b406766e048aef70558f7099e63a5a9d9fe98e3ec4f369402a25e9863` | `sha256:c4630a5d1f4e335a6459a696dbf48822c0622c30c397dfd3f92f97e64093f7a6` |
| Local, `3f18e83` | `sha256:e79ac8c7baa9a4017469cb0299994de8a44e75248ca730569e9e32d55a135488` | `sha256:c8cd264a259a43e64a42cba8af15d6ab988e4f5cd38db805d685a7a7dce6591b` |
| Local, `2deaf4d` | `sha256:7e5923c6062347900d92f106ed27addfd9f0cadc8994220a8445446e54e517af` | `sha256:a8be0a4586e10dce67eedebfbbfd9ee98da0cc79d1e3222d5db8a85a436c7db2` |
| Role-separated Local, `2deaf4d` | `sha256:fc8c75c9311ecb48982b646903de2544fe05ae1edbc09d7625a04804a08f36ff` | `sha256:bdf7f875c4c85f4e8b67cdc8dde75c5a82ad4dc5137f363167248babaa6d61ec` |

Docker 28.0.4 and Compose 2.34.0 used disposable project names and loopback ports. No image was distributed. Supply-chain attestation subjects and the supported private-host deployment are still pending.

## Retained artifact fingerprints

Full logs, JUnit XML, screenshots and synthetic database dumps stay in the local acceptance directory.

| Artifact | SHA-256 |
|---|---|
| Baseline API JUnit | `5611bd9e2b8e37524b1c644ae6b22a56ce7219d1bbc3062dee050ea3aeff6df3` |
| Browser report | `51a2795347e580cb68486454f41ff75941163b52a5176e36c3ae29f91b1b7669` |
| Desktop Assistant quote screenshot | `f7d68ab8da0dc57c812442430b05177558e6991433a99d3d6e7880400225ccc0` |
| Mobile Assistant quote screenshot | `737cb9e904ffcc548fb112828fccb8aa8a7b30069aa9fe89bff8a31bea49243e` |
| Synthetic PostgreSQL dump | `278077bc6b7b14af858d2a04e071d362964a828d3106305e6d6cad4661efd8a8` |
| PostgreSQL role rerun output | `a5b4efbf57e6abfcca6412606a039122f3f37f867e8bc0d0657f7b783a9bfd2b` |
| Complete API JUnit, `6fd9358` | `399951ee69b03f2acc330f31ad1650291348e6c2184765c7e6182cdfaafbc5c8` |
| Complete script JUnit, `6fd9358` | `7118bcd0f36f5a84f45db8ea8170b5d5da172eb28a45560b688c2a0043005764` |
| Review regression JUnit, `0a65e6a` | `3e45d3d10f14c620e6c76b608700b2abdd487e13d1d3e8da21f9743500d924b1` |
| Recovery browser report, `2deaf4d` | `9eaa3e6e9a4c87cc24429e8fef0d5d2887e91d47e202b17e604943a4babf9523` |
| Persisted Local journey report, `2deaf4d` | `ddf3d8b16351fa617d7834b75bb810bbe1713f5405e271f78a4f6802f3f8961e` |
| Local role suite report, `2deaf4d` | `67b61b9bf7fb8e95960481d621fe9bb8d84003ce08003efc1cfaf8af302efbee` |
| Local role identity and service smoke, `2deaf4d` | `9f9c2559dd71aa71aee90447f1c2fca5a2ce4d044a41588b3c28c95ae14125eb` |
| Packaged model-worker effective ACL, `2deaf4d` | `e20c4ea373a9bc175d5be16e782bed91c5a071711e340db5ea4b066e9931a8c6` |
| Local packaged restart, `2deaf4d` | `98c14b56c3871e9849e17860f688bc52ac924385b2150e1bad11b36fc1ea8ed8` |

The ACL probe used PostgreSQL's `has_table_privilege`, `has_any_column_privilege` and `has_column_privilege` from the process connection. It covered `mission_approvals`, `model_connections`, `model_profiles`, `agent_model_bindings` and `tool_grants` without modifying records or grants.

The local captures remain in the acceptance directory. GitHub also retained the [recovery fixture](https://github.com/ehsanasadi72/agentic-company/actions/runs/47576332228/artifacts/15956302115) and [persisted Local journey](https://github.com/ehsanasadi72/agentic-company/actions/runs/47576332228/artifacts/15956685542) from the same-tree checkout. Same-fixture human assessment remains open.

## Work remaining

The complete API pass resolved the original recorded failures. Environment-dependent cases still require their matching role, sandbox, identity or model fixture. Capacity preflight and dispatch still need an end-to-end reconciliation pass for models whose declared context cannot admit the current native prompt.

- **M0–M1** require whole-candidate validation and the remaining role, visual and human acceptance cases.
- **M2** still needs complete typed dispatch, delegation, delivery and independently reviewed functional output evidence.
- **M3–M4** still need privileged identity revocation and refresh, plus independently published routine output and broader profiles.
- **M5–M6** still need runtime activation/rollback and the remaining registry, federation and client-conformance paths.
- **M7–M8** still need wider evaluation and safe activation, broader resource fairness and quotas, protocol trace correlation and current-authority reconciliation after restore.
- **M9** still needs exact integrated CI, approved live model and real IdP checks, independent human acceptance, image attestations and release approval.

Scoped evidence leaves the final gates open. The merge requires review of the actual changes and passing required checks. Production publication and promotion were not performed.
