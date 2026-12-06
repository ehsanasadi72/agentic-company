# Integrated acceptance checkpoint

This pass starts from [develop a70d180](https://github.com/ehsanasadi72/agentic-company/commit/a70d180c520262f796844d52ef0df98960933fc5). It preserves the [lifecycle evidence](native-lifecycle-20261206.md) and validates supported workflows on both database engines. [PR #130](https://github.com/ehsanasadi72/agentic-company/pull/130) adds validation fixtures and evidence. Production implementation is owned by the source lane.

RUN-07, E-IDN-02 and E-VER-03 meet their scoped card gates. Acceptance advances from 32/171 to 35/171 (20.5 percent). Source-start coverage remains 154/154 (100 percent) and canonical development coverage remains 155/171 (90.6 percent).

The [machine-readable case inventory](assets/final-integrated-20261206/checks.json) records test-source commits, trees, individual outcomes, raw local JUnit digests and historical fixture provenance. Fixture and actual restricted service results are identified separately. Provider replies and identity assertions were synthetic. No external provider inference or production service was used.

## Validation results

| Scope | SQLite or local fixture | Restricted PostgreSQL | Gate result |
| --- | ---: | ---: | --- |
| Quotas, Task native execution, presets and security | 83 passed | 21 passed | Passed for the selected cases on `090cfbf`. The two columns have different selectors. |
| Task evidence and authority | 15 passed | Nine passed | Passed on `936d2e1`. The local group also ran existing advisory and QA cases. |
| 0140 migration constraints and ACL | One passed | One passed | Passed on `29119d5`. Each focused run deselected four unrelated migration cases. |
| Draft #117 historical fixtures | Four passed | Four passed | Passed using the pinned draft fixture blobs. The PostgreSQL command deselected two other cases. |
| Signed managed mapping and typed revision history | Five passed | Five passed | Passed on `001613b`. Added exact client-role only mapping, wrong client denial, scoped Skill reads and a bounded maximum-length revision comparison. |
| Representative milestone checks | 104 passed | See the scoped groups above | Passed. These selectors are supplementary to the full CI jobs. |
| Release candidate inspector | Exit 2 | Not applicable | `PROGRAM_CARDS_NOT_ACCEPTED` and `INTEGRATED_EVIDENCE_PACKET_MISSING` on clean `a70d180`. No candidate promotion. |

Initial regression fixtures reported five failed assertions across the retained Task trial runs. The application returned `completed` for known settled provider usage, independently set the Turn's blocker and withheld the output. The monetary assertion also needed to count two independently rounded nonzero components. The final fixture verifies amount two for known sent usage and zero for a blocked unsent call. Historical draft identity fixtures were additionally rerun before adding the new signed role and Skill-bound cases. The new combined fixture's first execution recorded one missing import and one fixture-setup error. The affected raw JUnit files remain local and the sanitized case outcomes are retained in the inventory.

### Native execution and quota scope

- [PR #129](https://github.com/ehsanasadi72/agentic-company/pull/129) passed all six combinations of Workspace 64, Agent 16 and Project 32 with USD and Codex credits on both engines. Concurrent distinct requests race for one slot. One obtains a Run; the other obtains 409 with its Turn unlinked. At capacity, exact replay returns the same Run. The original reservations remain identifiable, including the unknown result. Cancellation cannot free that uncertain slot. Known settlement is idempotent and a retry occupies exactly one freed slot. Readiness reports the saturated scope; Operations returns aggregate diagnostics without scoped identifiers. Sibling Project and unrelated Workspace operations remain available. Full OPS-07 also requires the existing operational predecessor gates and broader resources/fairness.
- [PR #128](https://github.com/ehsanasadi72/agentic-company/pull/128) supports independent and explicitly accepted delegated leaf Task runs. A read-only quote creates no reservation, matching admission is idempotent, wrong amount is rejected, and an explicit settled rework pins a fresh attempt and quote. An unknown outcome preserves the reservation and does not permit replay at the worker or rework. Changing the Task generation after worker claim but before send prevents transport. Changing it during the synthetic transport settles known usage, records `TASK_NATIVE_CHANGED` and withholds response bytes.
- Migration 0140 preserved prior Workspace and document schema and supported downgrade when the new table was empty. Verified the Run primary key, scope foreign keys, unique generation and request/Turn/conversation keys, checks and function ACL. Effective installed-role checks use the repository CI role job, alongside the retained 0139 populated-history proof. A populated 0140 downgrade and wider supported-version history are separate QA-06 checks.
- RUN-07 selects economy from reviewed model setup. It requires independently configured capacity and price, an enabled compatible profile and matching currency/version. An in-flight mapping replacement leaves the original request pinned. The wrong model identity holds the reservation and withholds its output. Cross-Workspace Agent assignment and Workspace administration boundaries were checked.
- DEL-03 checks document review, rejected output, changed response bytes, unknown model result and cross-Project scope on the real Task readiness path. A reviewed document satisfies its document edge while advisory and functional edges retain their own blockers. Existing advisory, static and independent functional QA tests cover their component behavior. Direct positive functional QA evidence and wrong-revision rejection through a typed edge remain open.
- Issues [#120](https://github.com/ehsanasadi72/agentic-company/issues/120), [#121](https://github.com/ehsanasadi72/agentic-company/issues/121) and [#124](https://github.com/ehsanasadi72/agentic-company/issues/124) were closed after the previous integrated regression pass. The evidence covers native Task attachment and exact Task binding, concurrent admission, no-call pause/resume and durable invalid-checkpoint settlement. The current suite extends that baseline without assuming Task-native pause or resume support.

### Milestone gate boundaries

| Milestone | Executed scope | Outstanding acceptance |
| --- | --- | --- |
| M0 | Plan, schema validation and source-coverage reports | The Version Control visual reference needs its own review. |
| M1 | Retained exact-source built desktop/mobile and browser journey gates | FND-05 is scoped to the current Work layout. Semantic token migration and [#114](https://github.com/ehsanasadi72/agentic-company/issues/114) remain open. |
| M2 | Both database backends exercised Task admission, rework, typed evidence, model selection and authority. | RUN-04 Task-bound input resolution, RUN-05/06 successor gates, wider delegation, Workbench native invocation and A-03. |
| M3 | API security and signed browser identity mapping on both engines | End-to-end directory revocation, queued work and real IdP revocation timing remain separate. Combined work search still needs scope and revocation evidence. |
| M4 | Goal schedule API and Workbench status | Full routine execution, governed remote tool invocation and scheduler recovery remain open. |
| M5 | Scoped revision replay and version-history cases | Atomic ref races and broader GitOps release activation and rollback gates remain open. |
| M6 | Bounded MCP registry checks | Configured peer conformance and broader interoperable lifecycle remain open. |
| M7 | Memory records, search and Skill improvement fixtures | Full evaluation, live canary and rollback require separate gates. |
| M8 | Restricted quota, migration and previously verified isolated recovery | Live model, combined secrets rotation, supported-host and wider trace/retention gates remain open. |
| M9 | Read-only candidate provenance, dependency and blocker checks | Integrated candidate packet and remaining accepted cards are prerequisites. |

## Production-owner handoff

| Item | Exact failure or missing boundary |
| --- | --- |
| [#127](https://github.com/ehsanasadi72/agentic-company/issues/127), A-03 | In a disposable Workspace, create an ordinary Mission contract for a current covered unstarted Task. Declare an artifact source with a new UUID, revision `1` and a 64-digit zero digest. Draft returns 201, coverage 200 and approval 200 even though the artifact does not exist. See [retained failing fixture](assets/lifecycle-20261206/test_contract_reference_eligibility.py) and [approval implementation](https://github.com/ehsanasadi72/agentic-company/blob/a70d180c520262f796844d52ef0df98960933fc5/apps/api/agentic_company/mission_contracts.py#L470). Expected rejection before approval and Task rebinding. |
| RUN-04, RUN-05 and RUN-06 | The input origin writer and reader in [native_decisions.py](https://github.com/ehsanasadi72/agentic-company/blob/a70d180c520262f796844d52ef0df98960933fc5/apps/api/agentic_company/native_decisions.py#L268) use Conversation origins and reject populated Task/version pins. Task-bound input resolution and stale-version checking remain to be implemented. RUN-05 depends on RUN-04; RUN-06 depends on RUN-05. |
| DEL-02 through DEL-06 and A-04 through A-10 | The current native Task profile covers independent and accepted single-hop work. General typed DAG execution and consumption of typed returns remain open. See [Task implementation](../plan/CODEX_M2_NATIVE_TASK_ADMISSION_HANDOFF_20261206.md). The canonical predecessor gates still apply. |
| TOOL-02 and E-VER-04 | Workbench fixtures validate existing offline worker behavior. Admission of supported offline capabilities from model work, and release-bound execution provenance respectively, remain source gaps. |

## Reproduce the checks

Use the repository Python 3.12 API development environment. The full command selectors correspond to the individual checks in the machine-readable inventory.

```bash
PYTHONPATH=apps/api:scripts python -m pytest -n 2 -q \
  apps/api/tests/test_scoped_reservation_limits.py \
  apps/api/tests/test_model_preset_admission.py \
  apps/api/tests/test_native_gate_migrations.py \
  apps/api/tests/test_task_native_execution.py \
  apps/api/tests/test_model_runtime_config.py \
  apps/api/tests/test_model_profiles.py apps/api/tests/test_security.py

PYTHONPATH=apps/api:scripts python -m pytest -q \
  apps/api/tests/test_identity_revision_acceptance.py

python3 scripts/program_plan.py coverage --min-source-coverage 98
python3 scripts/implementation_plan.py validate
python3 scripts/program_plan.py validate
python scripts/release_candidate.py --candidate a70d180c520262f796844d52ef0df98960933fc5
```

For PostgreSQL, use the repository-pinned PostgreSQL 17 image and checked-in role provisioning from `scripts/ci_postgres_roles.py`. Migrate a disposable database to `0140_task_native_admissions` before pointing the API and worker test variables at their restricted roles. A separate disposable migration owner drives the schema round-trip. Keep credentials and raw diagnostic output in the disposable environment. Run the four specialized P0 files and the identity history file against the corresponding restricted roles. The broader shipped tests also run in hosted [CI for PR #130](https://github.com/ehsanasadi72/agentic-company/pull/130/checks).
