# Work summary acceptance

[API-02](../plan/tasks-P1.md#api-02) verifies the summary returned by the existing Work inbox API. [PR #104](https://github.com/ehsanasadi72/agentic-company/pull/104) fixes a stale count for a Project whose executor access was revoked. Tests ran from clean source [`cd3e80f`](https://github.com/ehsanasadi72/agentic-company/commit/cd3e80ff3414bb4e16de6ac54d161efab9bc1912), tree `7655e05137f903f56ae90b2ef89bf741162594bd`.

| Requirement | Exercised outcome |
|---|---|
| Match the filtered inbox | Project and owner filters yield the same Task identities and summary classifications. Readiness, dependency, assignment and QA precedence match the Work columns. The bounded scan reports 200 inspected rows and an unknown total when 205 Tasks exist. A continuation request cannot request a new first-page summary. |
| Separate Agent setup, Run state and completion | The idle configured profile contributes no running Run. A pending Run contributes to admission and an unknown Run contributes only to its own state. The summary distinguishes advice review, a manual completion report and functional QA. A stale worker observation does not change board or Run counts. |
| Reauthorize before aggregation | Counts exclude another principal's private Runs and a separate Workspace. Executor revocation removes the Project Run in the Workspace and Project-filtered summaries. Re-enrollment does not restore an old Run generation. An authenticated editor-to-viewer change removes the Project Run while preserving the same actor's unbound Run and visible Task count. |
| One consistent database snapshot | A restricted PostgreSQL API transaction reads the original Task state before and after a concurrent committed transition. A new transaction sees the updated state. The normal inbox endpoint also exercises Project revocation and re-enrollment on that restricted PostgreSQL role. |

| Gate | Checks passed | Failed | Skipped | JUnit SHA-256 |
|---|---:|---:|---:|---|
| API unit | 9 | 0 | 0 | `79526590cff4f729aa4cd1e4c6ac71279bddc0a49fabbfa3175b8be0dcdd7eb9` |
| API scope | 5 | 0 | 0 | `df369e3e792a39d0bca9a090c7dca4ec6b8fecab3b38502af9574925a35c4de5` |
| PostgreSQL | 2 | 0 | 0 | `cd1d68b77d28dc6fc8ec2fdee8d93386ddea52befe3ec4977b82ec812f3edeb4` |

The API fixtures used SQLite and signed test identities. The disposable PostgreSQL 17 image is pinned in `compose.yml`. It was migrated to `0137_signed_skill_packages` and provisioned with the repository role grants. The two PostgreSQL cases assert that the connection is `agentic_company_api`. The real database container and its volume were removed after the run. No schema change was needed.

```sh
python -m pytest -q apps/api/tests/test_workspace_work_summary.py apps/api/tests/test_task_inbox.py
python -m pytest -q apps/api/tests/test_workspace_work_summary.py
# With AGENTIC_COMPANY_TEST_DB_API_URL set for the disposable migrated database:
python -m pytest -q apps/api/tests/test_workspace_work_summary.py::test_summary_matches_filtered_work_and_preserves_recorded_outcomes apps/api/tests/test_workspace_work_summary_postgres.py
```

The broader workspace visual and usability gates remain in [M1 implementation status](../plan/IMPLEMENTATION_STATUS.md).
