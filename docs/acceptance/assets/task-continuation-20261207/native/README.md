# Task-owned continuation lifecycle

Production source: `68f8423416ec81d581cfc3e6ba57b7b7ed39dce5`. Test-source revision `daa89784d1f3175b54affb9267affe3af4aad448`. Both engines stopped during collection with one import error each. No lifecycle test executed and no model dispatch, continuation or document delivery was observed. The earlier smaller selection encountered the same error. [JUnit digests and execution counts](results.json).

The import of the ordinary dispatcher reaches `apps/api/agentic_company/task_native_admission.py`. Line 685 is at the same indentation as the conditional on line 684, so Python raises an IndentationError before it can create the API. Reproduce independently of database or credentials:

```sh
python -m py_compile apps/api/agentic_company/task_native_admission.py
```

From the repository root with API dependencies and a disposable PostgreSQL 17 installation:

```sh
suite=docs/acceptance/assets/task-continuation-20261207/native/test_same_attempt.py
PYTHONPATH=apps/api:scripts:apps/api/tests python -m pytest -q --tb=short --junitxml=/tmp/continuation-sqlite.xml "$suite"
PYTHONPATH=apps/api:scripts python docs/acceptance/assets/contract-input-20261207/rehearse_postgres.py /tmp/continuation-postgres.xml "$suite"
```

The staged selectors exercise concurrently competing confirmations, retry after completion, root and child identity, zero settlement, both budget units, source revocation and stale confirmation, final document attachment/review, input-required new attempt, and pause with a claimed, sent or uncertain call. Their expected outcomes remain unverified. A passing result requires actual execution after a corrected production source is integrated. Preserve this failed candidate's record when adding those results. Positive typed final output with an existing valid output reference, rework after a completed child, and full UI-to-worker delivery still require their own evidence.
