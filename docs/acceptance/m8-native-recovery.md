# Native Run interruption evidence

[PR #99](https://github.com/ehsanasadi72/agentic-company/pull/99) adds three process-exit checks at source `d8e25a2ab4079a04990b817d4f195c7cb76cd466`, tree `97c60b27f8b0fc0c6ba45e9d22e1ad54cc9f7dea`. Each child uses synthetic transport and exits at the selected fault point. A fresh worker reconciles the recorded state and checks for additional work. The PostgreSQL fixture uses the restricted API and model roles with only the admitted Run in the queue.

| Fault point | Calls in fixture | Recovered state | Persisted result |
|---|---:|---|---|
| Dispatch claim committed, call receipt absent | 0 | Cancelled | Reservation released. No reply or spend. |
| Provider reply received, result transaction interrupted | 1 | Unknown | Reservation held. No reply or spend. |
| Result transaction committed, worker interrupted before return | 1 | Completed | One reply and 7 micro-USD spent. Reservation released. |

Recovery did not rerun a send or increase spent usage for any case. The SQLite slice also exercised cancellation before send, known and unknown provider receipts, revocation before continuation, repeat settlement and file recovery. On migrated PostgreSQL, six external-operation outcome checks and one executor claim-fence check ran alongside the three model cases.

| Receipt | Executed | Failed | Skipped | SHA-256 |
|---|---:|---:|---:|---|
| SQLite and synthetic fault tests | 11 | 0 | 0 | `4120c608ff8b03f07cfb02649ef5d1f7d0698ef50c758c3eb34165e1147849a0` |
| Restricted PostgreSQL tests | 10 | 0 | 0 | `7e0c8eb9d509a79d07302230e09a82e7a93f99a0c67052a10e92f8620eeba32f` |
| Isolated private-server rehearsal | 11 | 0 | 0 | `70401564f0a50bd1bad24fbfe04f611b8cdcb06e56819b296d1557c62f682e8b` |

Run the new checks in the checkout. For the PostgreSQL variant, use `AGENTIC_COMPANY_TEST_NATIVE_RECOVERY_DB_API_URL` and `AGENTIC_COMPANY_TEST_NATIVE_RECOVERY_DB_MODEL_URL` only with the dedicated migrated fixture and no other workers.

```sh
python -m pytest -q apps/api/tests/test_native_recovery_faults.py
python3.12 scripts/smoke_private_server.py --confirm DISPOSABLE_LOCAL --isolated-roles --capacity \
  --report .local/native-recovery-rehearsal.json
```

The same-revision packaged rehearsal verified interrupted edit readback, preserved binary bytes, watch recovery and expired planner claims. The API image ID was `sha256:58e647842fe64e7bffe34316ae41b8e9b825b980f458f45f2a1fe36f9eee7763`, Web was `sha256:ca2edc67e3453195b28493a0375853ed8a7011d57039351b2eb4906166f49338` and PostgreSQL was `sha256:fa7e2700e906190f900a3c9d47e87f9032cfa38b60d9ac25129a357f85c2da8c`. Both stacks used the same images.

QA-07 remains in progress. The dedicated child tests call the worker dispatch and recovery methods directly. Revocation racing with resume, the full tool-cancellation matrix and model-worker ownership at packaged restart remain open.
