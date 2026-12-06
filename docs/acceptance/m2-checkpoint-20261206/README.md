# M2 native execution validation

The original source candidate for [PR #112](https://github.com/ehsanasadi72/agentic-company/pull/112) is merge preview `190ba2796c99610b04fa9c418f11891467dda3e6`, tree `167f89aba228956de8e03bf5923d0063caaf1012`. Its parents are integrated baseline `c43fbe321d9cb126eba2954fce0b882a184301fa` and source `a6cb551dcca94756e6e9586c1696a21eeb99ba93`. Independent milestone validation uses merged develop `a221f2e8b33d71bd89ed8f66eada140bcf5b3ac9`.

## RUN-02 / RUN-03 settlement failure

The shared-grant contention case failed in hosted CI and again with a serial local pytest invocation on SQLite. The tool correctly reported `TOOL_BUNDLE_EXHAUSTED`. While settling that Run, the losing worker propagated `ModelBudgetError("BUDGET_CHANGED")` from the budget version check. The regression test aborted before its final persisted-state assertions. These runs do not establish that funds were double charged. The same targeted concurrency case passed against restricted PostgreSQL.

Reproduce with one pytest worker and the test's built-in two concurrent dispatches:

```sh
PYTHONPATH=apps/api python -m pytest -q apps/api/tests/test_run_capabilities.py::test_parallel_bundle_runs_cannot_double_spend_the_remaining_grant
```

The observation is intermittent. See [the hosted failure](https://github.com/ehsanasadi72/agentic-company/actions/runs/47654360536/job/146097380315), [source settlement check](https://github.com/ehsanasadi72/agentic-company/blob/190ba2796c99610b04fa9c418f11891467dda3e6/apps/api/agentic_company/model_budgets.py#L165) and [exception handling](https://github.com/ehsanasadi72/agentic-company/blob/190ba2796c99610b04fa9c418f11891467dda3e6/apps/api/agentic_company/chat_dispatch.py#L441). The source owner needs to make contended stop settlement durable and idempotent and verify both reservations, both terminal states and exact charges. The historical #110/#111 passes remain in their original receipts.

The [hosted job inventory](receipts/candidate-ci.json) binds the API, Web, browser, installation, recovery and role job logs to their observed checkout SHA. The hosted API job skipped script tests and make check after pytest returned 1. Local evidence below is recorded separately as each group completes.

