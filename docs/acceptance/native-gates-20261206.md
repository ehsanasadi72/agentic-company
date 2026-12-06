# Native execution and dependency-ready acceptance

This pass started from integrated `c43fbe321d9cb126eba2954fce0b882a184301fa` and reconciled current develop before integration. The accepted test-source candidate is [5708a9e](https://github.com/ehsanasadi72/agentic-company/commit/5708a9e73750b59d10943275768174869dc973b0), tree `d68e3535ef043c90a9e4fb0d9e7ccaf0f0a584d2`, in [PR #122](https://github.com/ehsanasadi72/agentic-company/pull/122). It includes the source fixes from PRs #111 and #119, the current advisory integration and the owner's scoped Work approval from [PR #116](https://github.com/ehsanasadi72/agentic-company/pull/116). Earlier passes, failures and source bindings in [the PR #110/#111 record](parallel-20261206.md) remain historical evidence.

## Executed evidence

| Check | Result | Receipt |
| --- | --- | --- |
| Native Run, Task document, constitution, migration and retrieval fixture suite | 57 passed, zero failures or skips at `097a50eb7277393fc0da3ec88630f333a3d3ddbd`. | [SQLite case inventory](assets/native-gates-20261206/native-sqlite.json) |
| Initial restricted PostgreSQL group | 46 passed and one failed during test setup. The legacy Skill case created an uninitialized SQLite database while the restricted runner disabled bootstrap. It was corrected to use the normal restricted PostgreSQL API fixture. | [Initial PostgreSQL inventory](assets/native-gates-20261206/native-postgres-first.json) |
| Final dependency-ready SQLite group | 65 passed, zero failures or skips. Includes constitution, Agent/Skill revisions, selected migration history, citation and retrieval regressions. | [Final SQLite inventory](assets/native-gates-20261206/ready-sqlite.json) |
| Final restricted PostgreSQL group | Eight passed, zero failures or skips. Includes Agent history, scoped Skill reads and damaged-record denial, the exact accounting race, and four migration rehearsals. | [Final PostgreSQL inventory](assets/native-gates-20261206/ready-postgres.json) |
| Native recovery under the restricted model role | Three actual abrupt worker exits recovered as expected. Known outcomes remained readable and the ambiguous send stayed unknown. | [PostgreSQL process-exit inventory](assets/native-gates-20261206/recovery-postgres.json) |
| PR #119 settlement | Six independent file-backed SQLite repetitions passed with two settled reservations and one completed read. The focused PostgreSQL rerun produced the same accounting. Each iteration committed six fixture microdollars of cost and cleared both reservations. | [Six SQLite reports](assets/native-gates-20261206/settlement-races.json) · [Restricted PostgreSQL](assets/native-gates-20261206/ready-postgres.json) |
| Plan, authorization and docs | Both canonical validators and strict documentation build passed. 52 Python cases and four subtests passed across plan tooling, Keycloak fixture and signed-token scope. Tracked text passed the English-language check. | [Plan and authentication inventory](assets/native-gates-20261206/plan-auth.json) |
| Retrieval versions | Two executions per pinned corpus. The lexical run passed 12 checks each. Retrieval v2 passed 11 searches and three revoked/stale citation checks each. Exact match, precision at five and recall at five were 1.0; no denied, stale or invalid results contributed. | [Lexical](assets/native-gates-20261206/knowledge_lexical_v1.json) · [Retrieval v2](assets/native-gates-20261206/knowledge_retrieval_v2.json) |
| Optional Keycloak | 16 actual disposable HTTPS checks passed using the pinned Keycloak container and restricted API against migrated PostgreSQL 17. Verified real browser login/logout, exact access-token audience/scope, verified signing-key rotation and realm denial. | [Identity receipt](assets/native-gates-20261206/identity-0139.json) |
| PR #109 browser | Four intercepted production React scenarios passed at 1366×768 and 390×844, in both themes. They verified rejection of changed preview bytes, exactly one consented attachment, one exact-version return POST, and the exact returned-document link. | [Browser matrix and screenshot digests](assets/native-gates-20261206/task-documents-browser.json) |
| Merged foundation candidate | Hosted API/script, Web build, browser, restricted-role, isolated recovery/capacity and clean installation jobs passed. The first clean installation attempt encountered a registry rate limit. Its unchanged-source hosted retry succeeded. | [Combined workflow](https://github.com/ehsanasadi72/agentic-company/actions/runs/47657976632) · [Successful installation](https://github.com/ehsanasadi72/agentic-company/actions/runs/47657976632/job/146111877425) · [Capacity and recovery](https://github.com/ehsanasadi72/agentic-company/actions/runs/47657976632/artifacts/15991386684) |

The browser fixture intercepted the two document mutations. The SQLite and PostgreSQL API suites exercised real persistence through those same routes. The document workflow used the Local operator role. The real Keycloak run independently validated native identity and did not execute the authenticated Task document workflow. The Task attachment and browser runs used synthetic content throughout.

The private PostgreSQL rehearsal used the pinned repository PostgreSQL 17 image, migration head `0139_task_document_returns`, and the repository's exact role-provisioning SQL. The focused migration checks used new disposable databases for upgrade/downgrade. The current native and delivery checks ran under the restricted API, interaction and model roles. Schema-owner mutations were limited to explicit test setup and defensive storage-integrity fault injection.

## Accepted cards

| Card | Evidence that closes the card |
| --- | --- |
| GATE-00 | Both exact-candidate plan validators, tooling, strict docs and the already accepted source/visual prerequisites. This closes the baseline contract gate. |
| A-02 | Static trusted hierarchy, conflict/deny precedence, narrowed limits and scope, and stale approval plus real API denial following reviewer revocation and prior-plan restoration. |
| KNW-01 | Pinned and repeatable retrieval scores. Tests independently confirmed the benchmark rejects leaked, stale and altered citations as well as an empty run. |
| E-IDN-01 | Current isolated HTTPS Keycloak acceptance, exact audience/issuer/scope denials, rotated-key verification and authenticated browser/logout behavior. |
| E-VER-01 | Existing Agent profile version preserved, concurrent edits select one exact winner, scoped cross-Workspace denial, and populated migration 0119 backfill and downgrade protection under both engines. |
| E-VER-02 | Existing Skill activation and immutable history compatibility, exact digest/revision references, unrelated Workspace denial and invalid legacy-revision withholding under both engines. |

The canonical ledgers report **29/171 accepted (17.0%)** and **155/171 with development coverage (90.6%)**. Development coverage counts cards that are started or accepted.

## Reproduced defects for the production owner

[Draft PR #123](https://github.com/ehsanasadi72/agentic-company/pull/123) retains the four targeted assertions. They all failed on its exact SQLite checkout. On restricted PostgreSQL using production checkout `d28088b` and working-tree test fixtures, the stale Task version and the two resume failures also reproduced; the first-admission race completed in that iteration. The PostgreSQL observation identifies its frozen production source and carries no exact test-source commit claim. The concurrent SQLite start can either return an exact replay or a controlled conflict, but the reproduced unhandled uniqueness error remains open. See [SQLite defects](assets/native-gates-20261206/blockers-sqlite.json) and [PostgreSQL defects](assets/native-gates-20261206/blockers-postgres.json).

| Card | Observed behavior and ownership |
| --- | --- |
| RUN-02 | Two same-quote initial admissions could propagate a unique-constraint exception after competing to persist `model_runs(workspace_id, request_key)`. Production owner needs an atomic first-admission replay boundary. [Issue #121](https://github.com/ehsanasadi72/agentic-company/issues/121) |
| RUN-06 | Pausing before the worker claim issued a ready continuation quote, then exact start returned 409. An inconsistent persisted checkpoint failed direct claim validation with `NATIVE_POLICY_CHANGED`. The normal worker cancelled the child, released its reservation and sent no call. The API projected generic `RUN_CANCELLED` where `RESUME_REVIEW_REQUIRED` was expected. [Worker-path reproduction](assets/native-gates-20261206/worker-checkpoint-reason.json) [Issue #121](https://github.com/ehsanasadi72/agentic-company/issues/121) |
| DEL-02 | An ordinary attachment of a settled response with stale `expected_task_version` hit `UnboundLocalError` in the exception clause. Exact current attachment and reviewed return passed. [Issue #120](https://github.com/ehsanasadi72/agentic-company/issues/120) |

RUN-03 remains dependent on RUN-02. RUN-04 also needs Task-version linkage and depends on RUN-03. RUN-05 depends on RUN-04, and RUN-06 depends on RUN-05. The scoped passing evidence cannot satisfy those predecessors. PR #112's production lineage follow-up is still separate from the exact integration tested here. Validate its final reviewed merged source together with the unresolved resume defects. [Parallel checkpoint verification in PR #117](https://github.com/ehsanasadi72/agentic-company/pull/117) retains separate fixture and production-candidate evidence. PR #109 does not yet implement automatic Task-native admission, independently authenticated typed return acceptance or automatic typed consumption. Its affected cards remain in progress.

## Remaining operational gates

| Cards | Observed work and next qualifying condition |
| --- | --- |
| OPS-01 / OPS-02 | Both engines verified reservation accounting and no repeated effects in the scoped native path. Full native dispatch inventory and configured provider/cost/credential lifecycle evidence are required. No provider request was made in this pass. |
| OPS-04 | Current disposable role restore and Keycloak signing-key rotation passed. Run interrupted DB-password and OIDC client-secret rotation against an explicitly configured disposable deployment before acceptance. |
| QA-06 | Selected SQLite/restricted PostgreSQL upgrade, populated preservation and guard checks ran, including 0104, 0108–0110, 0119 and 0139. Broader supported upgrade history and critical-constraint failure coverage remain open. |
| QA-07 | The six process-exit results and hosted recovery pass are scoped evidence. Current resume finalization and external-effect interruption need additional verification. |
| OPS-05 / OPS-09 | Current Run call/receipt linkage and scope were tested. Cross-process trace propagation and bounded reference-safe export/retention operations remain development gaps. |
| QA-08 | The disposable capacity/recovery job passed. The supported-host envelope, native mixed-workload saturation and agreed acceptance thresholds remain open. |
| Newly dependency-ready cards | 112 SQLite and deployment fixture checks passed across Mission, Knowledge import/lifecycle, provider connection and operational guards. This is scoped supporting evidence. The remaining card-specific browser, version-history and restricted integration gates are open. [Follow-up receipts](assets/native-gates-20261206/follow-up-sqlite.json) |

No production infrastructure was used for these tests. No production deployment or release was published.
