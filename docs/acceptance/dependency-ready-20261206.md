# Dependency-ready acceptance after PR #130

[PR #132](https://github.com/ehsanasadi72/agentic-company/pull/132) starts from merged develop `988d12fee59fe2f12eb2b5e6ef0497fca8f80540`. It extends the [integrated validation](final-integrated-20261206.md) with the gates now eligible after RUN-07 and E-VER-03. It preserves the earlier signed identity, Task and recovery receipts. Production source and release branches remain outside this work.

## Exact restricted and SQLite results

The selected suite passed 12 cases with zero failures and zero skips on each engine at test commit `94a2bd047e4e85a403c54c3bbd034da09b6c7931`, tree `486388ee3facf8e3e1279d70168e364470ebe725`. PostgreSQL used pinned version 17, migration `0140_task_native_admissions`, restricted API and model worker logins, and a disposable database. Provider inputs and results were synthetic and bounded. [Case inventory](assets/dependency-ready-20261206/checks.json).

| Card | Exact evidence and scope |
| --- | --- |
| A-11 | Four read profiles have distinct reviewed quote digests. Fast sends one approved tool request and one final call with tool choice disabled. An unoffered model-proposed read records zero tool invocations and preserves the uncertain reservation. The pinned persisted manifest preserves the original review and maximum of two calls. Oversize requested output, unreviewed grants, absent consent, profile substitution, incorrect reservation amount, and an incompatible model are rejected. Budget and Project checks remain authoritative. This is the read harness v1 contract. |
| KNW-03 | A single read returns current Task, Knowledge source and Task document identities. The document revision and checksum match the saved record. Private memory is absent. Adding a Project pin makes an existing non-Project output unavailable. The authorized preview initially returns the saved bytes. After the Project pin changes, the old document stays unavailable. Executor revocation removes the linked Task and the preview remains denied. Source revocation removes the Knowledge result, and ordinary Knowledge search keeps its separate behavior. Overlong queries, mismatched queries and other Workspace cursors are denied. A 22-Task fixture yields disjoint 20 and two result pages, and revoking the anchor returns 409. |
| E-VER-05 | The Agent and Skill commit together with an exact dependency lock. Incomplete and foreign refs and the unsupported private-artifact reference kind leave the history unchanged. Concurrent commits against generation one have one winner and one conflict. Exact replay returns the same committed event, UTC time, branch movement and tree. |

Acceptance is 38/171 (22.2 percent), canonical development coverage is 155/171 (90.6 percent), and source-start coverage is 154/154 (100 percent). The release gate retains the separate prerequisites and integrated evidence requirements.

## Migration and defect receipts

One ordinary native Task Run created a persisted admission on [the reviewed test source](https://github.com/ehsanasadi72/agentic-company/commit/94a2bd047e4e85a403c54c3bbd034da09b6c7931). All thirteen separately provisioned PostgreSQL roles matched their table and function privileges. API has SELECT and INSERT on immutable admission rows. The model worker has SELECT and the scoped current-admission checker. Remaining logins have neither. Downgrading populated 0140 to 0139 refused, and the Alembic revision, attempt and exact quote hash remained intact. The preceding [empty downgrade](final-integrated-20261206.md) complements this check. [Role and populated-history receipt](assets/dependency-ready-20261206/native-admission-history.json). QA-06 retains the broader supported-version histories and candidate upgrade requirements.

- [#131](https://github.com/ehsanasadi72/agentic-company/issues/131) reproduces independently on both engines. Confirm a native Task, issue an `input_required` fixture response, inspect the Turn and the Task status, then attempt the attachment. Turn origin Task/version are null, the status exposes an attachable response digest, and the document API correctly refuses the question with 409. The Work instruction is driven by the digest in [TaskNativeRunPanel.tsx](https://github.com/ehsanasadi72/agentic-company/blob/988d12fee59fe2f12eb2b5e6ef0497fca8f80540/apps/web/src/TaskNativeRunPanel.tsx#L152). [Status projection](https://github.com/ehsanasadi72/agentic-company/blob/988d12fee59fe2f12eb2b5e6ef0497fca8f80540/apps/api/agentic_company/task_native_admission.py#L302) · [Retained failing fixture](assets/dependency-ready-20261206/test_task_input_status.py).
- [#127](https://github.com/ehsanasadi72/agentic-company/issues/127) still fails on both engines. A covered synthetic nonexistent artifact receives approval 200 and binds one Task. The input fixture and exact approval path remain in the previous record.
- Earlier Work search and preset fixture assertions failed on differing response shapes, the changed Project proof or an attempt to create Tasks directly after contract approval. The corrected tests use the documented identity at each boundary and a separate approved legacy Mission for pagination. The original trial verdicts remain in the inventory.

The product owner can use the current independent and accepted single-hop native execution, typed document readiness, and exact replay. RUN-04/05/06 retain the Task-linked-input predecessor, and typed workflow execution, general Task resume, real model, supported peer deployments and product-wide release remain gated.

## Reproduction

```bash
PYTHONPATH=apps/api:scripts python -m pytest -q \
  apps/api/tests/test_read_harness_acceptance.py \
  apps/api/tests/test_workspace_search.py \
  apps/api/tests/test_config_repository_replay.py \
  apps/api/tests/test_native_work_policy.py

PYTHONPATH=apps/api:scripts:apps/api/tests python -m pytest -q \
  docs/acceptance/assets/dependency-ready-20261206/test_task_input_status.py

PYTHONPATH=apps/api:scripts python \
  docs/acceptance/assets/dependency-ready-20261206/rehearse_native_admission_history.py \
  /tmp/native-admission-history.json
```

The second command is the retained failing reproduction and is excluded from normal CI test discovery. The third provisions an isolated database, runs one admitted Task, checks actual role privileges and rehearses the downgrade refusal. For the restricted run, follow [the PostgreSQL fixture instructions](final-integrated-20261206.md#reproduce-the-checks). The complete acceptance workload uses the [PR #132 checks](https://github.com/ehsanasadi72/agentic-company/pull/132/checks). The earlier exact hosted run is [CI 47686550509](https://github.com/ehsanasadi72/agentic-company/actions/runs/47686550509) with 1,182 API passes and 178 skips, 305 script passes and one skip plus 98 subtests, Web/browser, clean installation, restricted roles and isolated recovery.
