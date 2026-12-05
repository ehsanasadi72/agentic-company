# Codex integration validation — 2026-12-05

[Draft PR #96](https://github.com/ehsanasadi72/agentic-company/pull/96) targets develop. The pass started from `f8b0d88cd2293a1f0be9de50bea49337c0617e59` (tree `d2a56ac0a208dfafba4684416d84813a00aad7b7`). The canonical program still has **8/171 accepted cards**. The release packet is blocked by unfinished program cards and missing integrated evidence.

## Source and execution

| Check | Exact execution source | Observed result |
|---|---|---|
| Baseline API tests | `f8b0d88cd2293a1f0be9de50bea49337c0617e59` | `pytest -n4 -ra -q apps/api/tests`: 916 passed, 136 failed, 177 skipped, 3 errors. |
| Baseline failure rerun | `9180b63402ad7b383813e4e0a2f3463a0f574207` | Reran the exact 139 failed and errored node IDs from baseline JUnit. 91 passed and 48 failed. A fresh complete API pass remains open. |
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

The browser baseline identified an enabled Assistant confirmation beside “Readiness unknown.” The corrected client includes the stored turn ID in the existing scoped server request. The browser rerun checked the updated state through the normal Home, Task and Assistant routes.

The baseline installation exposed a planner view missing from Local metadata bootstrap. The candidate provisions that view for Local bootstrap and uses Alembic before enabling the restricted database roles. The migrated standalone readiness check loads the same complete table registry as Alembic. No migration file or schema revision was added.

## Installed image IDs

| Build | API | Web |
|---|---|---|
| Role-separated Local, `cdfb83e` | `sha256:c94a4f2b406766e048aef70558f7099e63a5a9d9fe98e3ec4f369402a25e9863` | `sha256:c4630a5d1f4e335a6459a696dbf48822c0622c30c397dfd3f92f97e64093f7a6` |
| Local, `3f18e83` | `sha256:e79ac8c7baa9a4017469cb0299994de8a44e75248ca730569e9e32d55a135488` | `sha256:c8cd264a259a43e64a42cba8af15d6ab988e4f5cd38db805d685a7a7dce6591b` |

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

The browser captures remain local. The fingerprint index does not grant an accepted public browser gate.

## Work remaining

The 48 API failures cover chat dispatch and resume assumptions, Assistant repair/task settlement, Skill evaluation, stale-memory replay, authorization and other scoped boundaries. No passing complete API suite is recorded for the branch. Some legacy fixtures declare a model context too small to hold the current native prompt. The selected PostgreSQL acceptance tests use a context and budget that admit that prompt. Capacity preflight and dispatch still need an end-to-end reconciliation pass.

- **M0–M1** require whole-candidate validation and the remaining role, visual and human acceptance cases.
- **M2** still needs complete typed dispatch, delegation, delivery and independently reviewed functional output evidence.
- **M3–M4** still need privileged identity revocation and refresh, plus independently published routine output and broader profiles.
- **M5–M6** still need runtime activation/rollback and the remaining registry, federation and client-conformance paths.
- **M7–M8** still need wider evaluation and safe activation, broader resource fairness and quotas, protocol trace correlation and current-authority reconciliation after restore.
- **M9** still needs exact integrated CI, approved live model and real IdP checks, independent human acceptance, image attestations and release approval.

Scoped evidence leaves the final gates open. The merge requires review of the actual changes and passing required checks. Production publication and promotion were not performed.
