# Task continuation and compact regression validation

Integrated candidate 68f8423416ec81d581cfc3e6ba57b7b7ed39dce5 contains PRs #148 and #149. [Issue #150](https://github.com/ehsanasadi72/agentic-company/issues/150) blocks API startup. From the repository root run `python3 -m py_compile apps/api/agentic_company/task_native_admission.py`. The branch at line 684 has no indented suite at line 685. API tests stop during collection, before executing assertions. A source-owner fix and a fresh run on its integrated SHA are required.

| Gate | Actual outcome on this source |
| --- | --- |
| RUN-06 schema and recovery | SQLite 6 passed, 1 PostgreSQL-only skip. Restricted PostgreSQL 7 passed. Verified 0140 to 0141, persisted binding across backup/restore, downgrade protection and current role privileges. |
| RUN-06 lifecycle | Twelve new cases blocked per engine. Same-attempt dispatch, authority, unknown/sent protection, idempotency, ledger effects and delivery require integrated execution. [Selectors and results](assets/task-continuation-20261207/native/README.md) |
| Previously accepted regressions | Six modules failed collection on each database. RUN-04, RUN-05 and A-03 retain their historical acceptance; this run establishes no new runtime evidence for them. |
| UX-02 | 12 original component cases, eight compact cases, six Assistant groups and 130 recovery route checks passed. Three genuine API/browser scenarios blocked before execution. Wider #114 stays open. [Browser evidence and limitations](assets/task-continuation-20261207/browser/README.md) |
| A-04 and ORG-01 | Nine predicate checks passed per engine. Fifteen integration scenarios blocked per engine. Wider semantic contradictions, template upgrades and portable import are separate remaining scenarios. [Exact coverage](assets/task-continuation-20261207/contract-roles/README.md) |
| Web | Production bundle built. All 139 unit tests passed with zero skips. |
| Independent deployment, release-candidate and database role fixtures | Initial 96 passed, 13 failed, one skipped. The simulated privilege cursor lacked the 0141 table. Correcting its grant model and extending the denied/extra SELECT assertions yielded 109 passes and one skip. An integrated API deployment remains blocked. |

[JUnit summaries, historical failures, skip reasons, source bindings and log hashes](assets/task-continuation-20261207/results.json) preserve the first attempts. In that file, mig is the first migration run, mig2 the corrected run, reg the existing regression modules and p1 the independent fixture suite. The s and p suffixes designate SQLite and restricted PostgreSQL. The initial SQLite migration checks found stale pooled schema inspection; an older gate also compared revision 0140 against current application metadata. Final checks refresh connections after DDL and check current metadata at head.

From the repository test environment, run the following for the migration and independent suites. The PostgreSQL rehearsal provisions disposable roles and executes migrations as the owner.

```sh
export PYTHONPATH=apps/api:scripts:apps/api/tests
python -m pytest -q apps/api/tests/test_native_continuation_migration.py apps/api/tests/test_native_gate_migrations.py
python docs/acceptance/assets/contract-input-20261207/rehearse_postgres.py /tmp/pg-result.xml apps/api/tests/test_native_continuation_migration.py apps/api/tests/test_native_gate_migrations.py
python -m pytest -q scripts/tests/test_deployment.py scripts/tests/test_release_candidate.py scripts/tests/test_local_db_role_secrets.py apps/api/tests/test_database_process_role.py
```

Accepted completion stays at 42/171. Development coverage stays at 155/171. Native Memory and supplemental design remain paused.
