# Versioned work-output acceptance

[DEL-01 implementation](../plan/tasks-P2.md#del-01) projects legacy outputs through `GET /api/workspaces/{workspace_id}/deliveries`. [PR #103](https://github.com/ehsanasadi72/agentic-company/pull/103) verified the normal API paths and corrected discrepancies in accepted patch identity, QA proof freshness and the serialized research reference. The tests ran from clean source [`bd86b78`](https://github.com/ehsanasadi72/agentic-company/commit/bd86b7810ab512d3715d5248622d0cf768d9bc23), tree `e0fef41a59edc6bc713f9fd9ba7ac9f11e0cc80c`.

| Requirement | Exercised outcome |
|---|---|
| An existing report, patch or QA artifact can be referenced from work | The same Task report, patch, applied edit and QA references are available through the scoped collection. The report bytes are delivered by the existing artifact content route. A cited response's collection entry and existing Run output match, with a timestamp normalized to UTC. The existing explicit research export verifies its source. |
| Reviewed versions remain immutable | A patch approval remains associated with the exact persisted execution. Changing and rehashing the draft does not move the approval to the new bytes. The exact signed functional QA receipt appears after independent authenticated review. The patch approver is denied. A changed execution or removed trusted recipe suppresses the current QA output and verdict. Static QA with a changed receipt cannot report success. |
| Read and download recheck visibility | The scoped route rejects another Workspace's Task and artifact IDs, a conflicting Mission/Task filter, a private conversation read by another principal, and a cursor reused outside its original filters. Revoking the report returns no content link or downloadable bytes. Project executor revocation removes the research result from the Workspace list and denies the original conversation, Run and export. |
| Missing source or stored content | An unfinished Run and a queued patch do not become outputs. A revoked citation loses its preview and Run output reference. A damaged artifact has no content link and its download fails integrity verification. The existing report and research references do not allocate document revisions. |

| Gate | Fixture or service | Passed | Failed | Skipped | JUnit SHA-256 |
|---|---|---:|---:|---:|---|
| API unit | SQLite API, local worktree, synthetic model and signed runner fixtures | 76 | 0 | 0 | `327a4d9abe796e2e1125dffdfcdc52818a15452fbcd70213613be041cfc90b48` |
| API scope | SQLite API, signed fixture identities and route matrix | 9 | 0 | 0 | `02a3086a88cf4d0b2a1c46e97856cb87a03abc761d289dd1a06270a5ba617e06` |
| Supplemental shared QA | Disposable PostgreSQL and Docker using the default runtime | 2 | 0 | 0 | `6573126120a0cef0ac7e05c31bd4084b58886118f2d4121d37d5a3f133658752` |

The scope run includes 1,448 expected authorization denials across 408 registered Workspace method/path combinations. The shared QA suite used PostgreSQL 17 at migration `0137_signed_skill_packages`, the restricted API role and the local QA image `sha256:518b454ba6602ca84cfb43eff115c6299968dc1f1feb3ff3a917fdd8e948ee75`. The two synthetic domains exercise genuine offline pytest execution, signed settlement, independent acceptance of the passing result and a changes-required review of the failing result. The Docker host used runc. gVisor and live model execution remain unverified in this run.

```sh
python -m pytest -q apps/api/tests/test_work_outputs.py apps/api/tests/test_task_work_reports.py apps/api/tests/test_task_delivery.py apps/api/tests/test_qa_worker.py apps/api/tests/test_task_qa_bridge.py apps/api/tests/test_task_qa_flow.py apps/api/tests/test_research_briefs.py apps/api/tests/test_native_run_projection.py
python -m pytest -q apps/api/tests/test_work_outputs.py apps/api/tests/test_native_scope_matrix.py
docker build --file docker/qa-python/Dockerfile --tag agentic-company-qa-python:local docker/qa-python
# Set the two test database URLs for a fresh migrated PostgreSQL fixture with process roles.
python -m pytest -q apps/api/tests/test_task_qa_acceptance.py
```

The work-output compatibility card covers existing references. Durable document revisions, their decisions and the integrated native delivery journey have their own acceptance gates. [M2 implementation status](../plan/M2_IMPLEMENTATION_STATUS.md).
