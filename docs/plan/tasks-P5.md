# P5 — Operate a dependable installation

Generated from [backlog.json](backlog.json). See the [task index](TASKS.md) and [handoff](HANDOFF.md).

## GATE-05

### Verify a dependable supported private installation

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | senior-review |

**Objective:** The selected self-hosted host/provider/identity combination passes actual operations, security, migration, restore and capacity evidence.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-04](tasks-P4.md#gate-04)
- [QA-02](tasks-P5.md#qa-02)
- [QA-03](tasks-P5.md#qa-03)
- [QA-04](tasks-P5.md#qa-04)
- [QA-05](tasks-P5.md#qa-05)
- [QA-06](tasks-P5.md#qa-06)
- [QA-07](tasks-P5.md#qa-07)
- [QA-08](tasks-P5.md#qa-08)
- [OPS-01](tasks-P5.md#ops-01)
- [OPS-02](tasks-P5.md#ops-02)
- [OPS-03](tasks-P5.md#ops-03)
- [OPS-04](tasks-P5.md#ops-04)
- [OPS-05](tasks-P5.md#ops-05)
- [OPS-06](tasks-P5.md#ops-06)
- [OPS-07](tasks-P5.md#ops-07)
- [OPS-08](tasks-P5.md#ops-08)
- [OPS-09](tasks-P5.md#ops-09)
- [OPS-10](tasks-P5.md#ops-10)
- [REL-01](tasks-P5.md#rel-01)
- [REL-02](tasks-P5.md#rel-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C5](CONTRACTS.md) (section C5)
- [C6](CONTRACTS.md) (section C6)
- [C7](CONTRACTS.md) (section C7)
- [C8](CONTRACTS.md) (section C8)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `docs/plan/ROADMAP.md`
- `docs/plan/CONTRACTS.md`
- `docs/plan/VALIDATION.md`
- `docs/plan/RELEASE.md`
- `docs/plan/HANDOFF.md`

#### Existing write paths

None.

#### Proposed new paths

- `docs/acceptance/gate-05.md` (proposed)

#### Exclusive lock keys

- `file:docs/acceptance/gate-05.md`
- `milestone-evidence`
- `plan-catalog`

#### Implementation steps

- Verify restricted DB roles, actual IdP/session lifecycle, credential rotation, audit/retention and quota behavior on declared fixtures/host.
- Run existing disposable install/upgrade/recovery/restore checks and measure named capacity targets.
- Verify every model path's ledger coverage and candidate image provenance/scan records.
- Record exact source/images/schema/environment and reject hidden required skips.

#### Acceptance criteria

- All P5 cards and GATE-04 have accepted evidence.
- Selected host has tested backup/restore, rotation and bounded operational visibility.
- Declared providers/IdP have their real acceptance records.
- Unsupported environments are explicitly excluded from support claims.

#### Failure cases

- SQLite evidence used for role/lock proof.
- Synthetic session substituted for actual IdP login.
- Backup untested or restored into active data.
- Image attestation for another digest.
- Missing credentials cause skipped checks called PASS.

#### Required validation gates

- plan
- api-scope
- postgres
- docker
- browser
- live-model
- docs

#### Out of scope

- No silent implementation of missing feature work inside the gate.
- No waiver of required evidence from a passing unrelated check.
- No production promotion beyond existing authorization.

#### Expected completion evidence

- An exact-integration-commit milestone record linking the required predecessor completion packets, actual integrated journey results, and every remaining gap; no missing gate is inferred from a source inspection.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Complete predecessor coverage
- Actual executed evidence
- Cross-feature composition
- Exact-revision consistency

#### Source evidence pointers

- docs/plan/ROADMAP.md:GATE-05 milestone result
- docs/plan/VALIDATION.md required evidence categories
- All explicit P5 predecessor cards and prior gate records

## OPS-01

### Verify all native model calls use the existing reservation ledger

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | senior-review |

**Objective:** Close accounting gaps in native multi-step execution while preserving the current workspace/project ledger.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-02](tasks-P5.md#qa-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/model_budgets.py`
- `apps/api/agentic_company/model_budget_policy.py`
- `apps/api/agentic_company/model_budget_units.py`
- `apps/api/agentic_company/model_run_calls.py`
- `apps/api/agentic_company/model_run_results.py`
- `apps/api/tests/test_model_budgets.py`
- `apps/api/tests/test_project_advisory_budgets.py`

#### Existing write paths

- `apps/api/agentic_company/model_run_calls.py`
- `apps/api/agentic_company/model_run_results.py`
- `apps/api/tests/test_model_budgets.py`
- `apps/api/tests/test_project_advisory_budgets.py`
- `apps/api/tests/test_db_roles_postgres.py`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/api/agentic_company/model_run_calls.py`
- `file:apps/api/agentic_company/model_run_results.py`
- `file:apps/api/tests/test_db_roles_postgres.py`
- `file:apps/api/tests/test_model_budgets.py`
- `file:apps/api/tests/test_project_advisory_budgets.py`
- `model-accounting`

#### Implementation steps

- Inventory new native model-dispatch paths against admission/settlement contracts.
- Reuse pinned price/capacity/currency snapshots and transaction-bound reservations.
- Make estimated/reserved/reported/reconciled/unknown amounts explicit in evidence.
- Add only missing concurrency, multi-step and interruption regressions.

#### Acceptance criteria

- Workspace and project limits both apply to every native call.
- Concurrent admission cannot over-reserve.
- Missing usage retains unresolved reservation.
- Repeated settlement preserves one consistent charge.

#### Failure cases

- Mixed currency
- Missing provider usage
- Connection changed after reservation
- Concurrent project/workspace reservations
- Resume attempts to reuse finalized reservation

#### Required validation gates

- api-unit
- postgres
- live-model

#### Out of scope

- Second billing ledger
- Resetting budget history
- Unbounded paid tests

#### Expected completion evidence

- Native-dispatch to ledger mapping
- PostgreSQL concurrent admission outcomes
- Bounded provider UAT separately marked NOT_RUN until configured
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Existing reservation is not retry permission
- Authoritative transaction and dispatch boundaries preserved

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/model_budgets.py
- Audited source entry point: apps/api/agentic_company/model_budget_policy.py
- Audited source entry point: apps/api/agentic_company/model_budget_units.py
- Audited source entry point: apps/api/agentic_company/model_run_calls.py

## OPS-02

### Rehearse provider credential replacement and revocation

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | standard |

**Objective:** Complete operational proof of the existing versioned connection replace/disable flow through native dispatch.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-04](tasks-P5.md#qa-04)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/model_connections.py`
- `apps/api/agentic_company/model_runtime_config.py`
- `apps/api/agentic_company/model_run_calls.py`
- `apps/api/tests/test_model_connections.py`
- `docs/MODEL_CONNECTIONS.md`

#### Existing write paths

- `apps/api/tests/test_model_connections.py`
- `apps/api/tests/test_model_runtime_config.py`
- `docs/MODEL_CONNECTIONS.md`
- `docs/OPERATIONS.md`

#### Proposed new paths

- `apps/api/tests/test_provider_credential_lifecycle.py` (proposed)

#### Exclusive lock keys

- `credential-runbook`
- `file:apps/api/tests/test_model_connections.py`
- `file:apps/api/tests/test_model_runtime_config.py`
- `file:apps/api/tests/test_provider_credential_lifecycle.py`
- `file:docs/MODEL_CONNECTIONS.md`
- `file:docs/OPERATIONS.md`
- `provider-credential-contract`

#### Implementation steps

- Document existing expected_version replace/enable/disable operations.
- Test queued and in-flight native runs across replace/revoke.
- Prove the next dispatch revalidates current connection version and binding.
- Record controlled recovery procedure without revealing keys.

#### Acceptance criteria

- Old credential not used by a new dispatch after revoke.
- In-flight unknown result remains explicit.
- Cross-workspace envelope substitution fails.
- No key appears in API/list/export/error/log response.

#### Failure cases

- Stale expected_version
- Revocation after admission
- Response lost during key replacement
- Ciphertext copied between workspaces

#### Required validation gates

- api-unit
- api-scope
- postgres
- live-model
- docs

#### Out of scope

- Building duplicate connection CRUD
- Replacing encryption master key
- Automatic paid probes

#### Expected completion evidence

- Lifecycle test matrix
- Sanitized run version/dispatch evidence
- Private optional live credential-rotation report
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Current versioned CRUD reused
- Revocation does not pretend to undo already sent requests

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/model_connections.py
- Audited source entry point: apps/api/agentic_company/model_runtime_config.py
- Audited source entry point: apps/api/agentic_company/model_run_calls.py
- Audited source entry point: apps/api/tests/test_model_connections.py

## OPS-03

### Add a reviewed master-key rotation and recovery procedure

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | senior-review |

**Objective:** Enable controlled rotation of the single provider encryption key without losing encrypted credentials.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-03](tasks-P5.md#qa-03)
- [OPS-02](tasks-P5.md#ops-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/model_connections.py`
- `apps/api/agentic_company/secrets.py`
- `scripts/check_provider_master_key.py`
- `scripts/tests/test_provider_master_key_check.py`
- `docs/MODEL_CONNECTIONS.md`
- `docs/OPERATIONS.md`

#### Existing write paths

- `apps/api/agentic_company/model_connections.py`
- `scripts/tests/test_provider_master_key_check.py`
- `docs/MODEL_CONNECTIONS.md`
- `docs/OPERATIONS.md`

#### Proposed new paths

- `scripts/rotate_provider_master_key.py` (proposed)
- `scripts/tests/test_provider_key_rotation.py` (proposed)

#### Exclusive lock keys

- `credential-runbook`
- `file:apps/api/agentic_company/model_connections.py`
- `file:docs/MODEL_CONNECTIONS.md`
- `file:docs/OPERATIONS.md`
- `file:scripts/rotate_provider_master_key.py`
- `file:scripts/tests/test_provider_key_rotation.py`
- `file:scripts/tests/test_provider_master_key_check.py`
- `provider-encryption-envelope`

#### Implementation steps

- Approve a maintenance-window rotation contract before code; preserve workspace/connection/endpoint binding.
- Preflight all envelopes and old/new private key files without logging secrets.
- Implement atomic or resumable bounded re-encryption with explicit progress and failure recovery.
- Verify decryptability after cutover and require separate old-key retirement step.

#### Acceptance criteria

- Interrupted rotation cannot leave inaccessible credentials without a recorded recovery path.
- Wrong/missing key fails before destructive changes.
- Restored encrypted backup can be opened only with matching recovery key.
- Old key retirement is separate from rotation completion.

#### Failure cases

- Wrong old key
- Unbound/tampered envelope
- Crash midway
- Concurrent connection mutation
- New key path has insecure permissions

#### Required validation gates

- api-unit
- postgres
- docker
- docs

#### Out of scope

- Inventing cryptography
- Unreviewed hot key rollover
- Writing plaintext credentials to backup

#### Expected completion evidence

- Reviewed rotation design
- Interrupted-rotation rehearsal
- Post-restore decryptability proof without plaintext output
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Envelope binding and availability
- Secret lifecycle authority
- Compatibility with old backups

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/model_connections.py
- Audited source entry point: apps/api/agentic_company/secrets.py
- Audited source entry point: scripts/check_provider_master_key.py
- Audited source entry point: scripts/tests/test_provider_master_key_check.py

## OPS-04

### Document and rehearse scoped DB and OIDC secret rotation

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | standard |

**Objective:** Fill the missing operations runbook with tested credential rotation for existing deployed services.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-02](tasks-P5.md#qa-02)
- [QA-03](tasks-P5.md#qa-03)

#### Contracts

- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `scripts/deploy.py`
- `apps/api/agentic_company/db_role_config.py`
- `apps/api/agentic_company/db_role_provision.py`
- `compose.db-roles.yml`
- `scripts/tests/test_deployment.py`
- `docs/OPERATIONS.md`

#### Existing write paths

- `scripts/tests/test_deployment.py`
- `docs/OPERATIONS.md`
- `docs/DEPLOYMENT.md`

#### Proposed new paths

- `scripts/tests/test_server_secret_rotation.py` (proposed)

#### Exclusive lock keys

- `credential-runbook`
- `file:docs/DEPLOYMENT.md`
- `file:docs/OPERATIONS.md`
- `file:scripts/tests/test_deployment.py`
- `file:scripts/tests/test_server_secret_rotation.py`
- `server-secret-lifecycle`

#### Implementation steps

- Specify ordering for scoped DB passwords, private URL files and affected-service recreation.
- Specify OIDC client-secret update through existing server-set-secret path and IdP coordination.
- Keep migration-owner credential separate from thirteen worker roles.
- Rehearse wrong/new/old credential handling on disposable stacks.

#### Acceptance criteria

- Unrelated services remain correctly scoped.
- New credential works before old recovery material is retired.
- No partial config exposes a shared owner credential to workers.
- Runbook describes service interruption and recovery accurately.

#### Failure cases

- Partial secret set
- Wrong role URL
- Bind mount not refreshed
- OIDC client rejects new secret
- Rotation interrupted

#### Required validation gates

- api-unit
- postgres
- docker
- docs

#### Out of scope

- Production secret writes
- Automatic secret-manager selection
- Replacing existing private-file validation

#### Expected completion evidence

- Exact operator steps
- Disposable rotation/recreate logs sanitized
- Role identity checks after rotation
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Operational ordering and rollback
- No secret values in commands/history/evidence

#### Source evidence pointers

- Audited source entry point: scripts/deploy.py
- Audited source entry point: apps/api/agentic_company/db_role_config.py
- Audited source entry point: apps/api/agentic_company/db_role_provision.py
- Audited source entry point: compose.db-roles.yml

## OPS-08

### Verify native execution sandbox and independent QA boundaries

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | senior-review |

**Objective:** Prove existing and new execution capabilities stay bounded and cannot fabricate review evidence.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-07](tasks-P5.md#qa-07)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `scripts/functional_qa_sandbox.py`
- `scripts/workbench_sandbox.py`
- `scripts/runner_preflight.py`
- `scripts/tests/test_functional_qa_sandbox.py`
- `scripts/tests/test_functional_qa_receipts.py`
- `docker/qa-python/Dockerfile`
- `docker/workbench/Dockerfile`

#### Existing write paths

- `scripts/runner_preflight.py`
- `scripts/tests/test_functional_qa_sandbox.py`
- `scripts/tests/test_functional_qa_receipts.py`
- `docs/OPERATIONS.md`

#### Proposed new paths

- `scripts/smoke_native_sandbox.py` (proposed)
- `scripts/tests/test_native_sandbox_rehearsal.py` (proposed)

#### Exclusive lock keys

- `file:docs/OPERATIONS.md`
- `file:scripts/runner_preflight.py`
- `file:scripts/smoke_native_sandbox.py`
- `file:scripts/tests/test_functional_qa_receipts.py`
- `file:scripts/tests/test_functional_qa_sandbox.py`
- `file:scripts/tests/test_native_sandbox_rehearsal.py`
- `qa-receipt-contract`
- `sandbox-acceptance`

#### Implementation steps

- Inventory allowed mounts/network/process/output limits for native tools.
- Keep preflight, execution and independent QA identities distinct.
- Add actual disposable Docker denial tests beside mocked subprocess contracts.
- Validate exact source/test revision binding and cleanup after timeout/kill.

#### Acceptance criteria

- Host/path escape and forbidden network access fail.
- Timeout/excess output does not hang host or silently succeed.
- Forged/stale/cross-scope QA receipt is rejected.
- Model worker never receives host Docker socket as a shortcut.

#### Failure cases

- Symlink/path traversal
- Fork/output flood
- Timeout after file write
- QA receipt from another revision
- Sandbox process killed

#### Required validation gates

- api-unit
- api-scope
- docker

#### Out of scope

- Arbitrary production code execution
- Replacing isolated runner with unrestricted shell
- Treating mocked Docker tests as real containment proof

#### Expected completion evidence

- Actual container denial cases
- Resource/egress configuration inventory
- Independent QA receipt verification
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Sandbox authority and evidence origin
- No privileged fallback

#### Source evidence pointers

- Audited source entry point: scripts/functional_qa_sandbox.py
- Audited source entry point: scripts/workbench_sandbox.py
- Audited source entry point: scripts/runner_preflight.py
- Audited source entry point: scripts/tests/test_functional_qa_sandbox.py

## QA-02

### Execute existing PostgreSQL process-role tests in isolated CI

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | standard |

**Objective:** Prove actual PostgreSQL privilege, checkpoint and concurrent-state behavior with the existing thirteen process roles.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-01](tasks-P0.md#qa-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `.github/workflows/ci.yml`
- `compose.db-roles.yml`
- `compose.db-roles-local.yml`
- `scripts/db_role_grants.sql`
- `apps/api/agentic_company/db_role_provision.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/agentic_company/checkpoint_schema.py`
- `apps/api/tests/test_db_roles_postgres.py`

#### Existing write paths

- `.github/workflows/ci.yml`
- `apps/api/tests/test_db_roles_postgres.py`
- `scripts/ci_postgres_roles.py`
- `scripts/tests/test_ci_postgres_roles.py`
- `docs/plan/VALIDATION.md`
- `CHANGELOG.md`

#### Proposed new paths

None.

#### Exclusive lock keys

- `ci`
- `file:.github/workflows/ci.yml`
- `file:apps/api/tests/test_db_roles_postgres.py`
- `file:scripts/ci_postgres_roles.py`
- `file:scripts/tests/test_ci_postgres_roles.py`
- `postgres-role-fixture`
- `file:docs/plan/VALIDATION.md`
- `file:CHANGELOG.md`

#### Implementation steps

- Provision a disposable database through the existing migration/checkpoint/grant path.
- Supply all AGENTIC_COMPANY_TEST_DB_{ROLE}_URL variables from synthetic private credentials; never echo them.
- Run current role suite with explicit expected test/skip counts.
- Publish sanitized schema/role/source identity and cleanup only this generated test database.

#### Acceptance criteria

- No unexpected role-case skips.
- Planner/advisory/patch checkpoint schemas cannot be read across roles.
- Model worker cannot edit protected approvals/configuration/grants.
- Permitted native operations still complete under restricted roles.

#### Failure cases

- Missing role URL
- Wrong database role
- New table accidentally granted
- Worker attempts DDL
- Failed provisioning leaves no published ready fixture

#### Required validation gates

- api-unit
- api-scope
- postgres
- docker

#### Out of scope

- Production DB access
- Replacing PostgreSQL
- Global superuser credentials in application workers

#### Expected completion evidence

- Actual PostgreSQL case counts
- Distinct role inventory without URLs/passwords
- CI artifact with schema head and commit SHA
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Existing role policy remains fail closed
- Secrets not present in logs
- Cleanup target is uniquely disposable

#### Source evidence pointers

- Audited source entry point: .github/workflows/ci.yml
- Audited source entry point: compose.db-roles.yml
- Audited source entry point: compose.db-roles-local.yml
- Audited source entry point: scripts/db_role_grants.sql

## QA-03

### Promote the existing private-server recovery rehearsal to a gate

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | standard |

**Objective:** Exercise the current two-stack backup/restore and failure-recovery harness as repeatable release evidence.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-01](tasks-P0.md#qa-01)
- [QA-02](tasks-P5.md#qa-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `scripts/smoke_private_server.py`
- `scripts/tests/test_smoke_private_server.py`
- `scripts/tests/test_deployment.py`
- `scripts/deploy.py`
- `docs/OPERATIONS.md`
- `.github/workflows/ci.yml`

#### Existing write paths

- `scripts/smoke_private_server.py`
- `scripts/tests/test_smoke_private_server.py`
- `.github/workflows/ci.yml`
- `docs/OPERATIONS.md`
- `compose.db-roles-local.yml`
- `compose.server.yml`
- `apps/web/Dockerfile`
- `scripts/deploy.py`
- `scripts/tests/test_deployment.py`

#### Proposed new paths

None.

#### Exclusive lock keys

- `ci`
- `deployment`
- `file:.github/workflows/ci.yml`
- `file:docs/OPERATIONS.md`
- `file:scripts/smoke_private_server.py`
- `file:scripts/tests/test_smoke_private_server.py`
- `private-server-rehearsal`
- `file:compose.db-roles-local.yml`
- `file:compose.server.yml`
- `file:apps/web/Dockerfile`
- `file:scripts/deploy.py`
- `file:scripts/tests/test_deployment.py`

#### Implementation steps

- Wire the existing DISPOSABLE_CI rehearsal with isolated roles and bounded capacity mode.
- Verify the pinned server Web builder resolves and keep schema, backup and restore operations fenced against restarting or paused writers.
- Extend fixture references only for native run/artifact contracts introduced by approved core work.
- Record backup/restore/startup timings and exact restored data/artifact identities.
- Preserve stopped failed local projects for inspection and clear evidence of NOT_RUN live IdP/model gates.

#### Acceptance criteria

- Fresh destination reproduces scoped records and artifact bytes.
- Restored old browser sessions are invalid.
- Interrupted effects remain reconciled/unknown without blind replay.
- Nonempty or wrong-revision restore rejected.

#### Failure cases

- Tampered archive
- Wrong runtime revision
- Missing recovery master key
- Nonempty destination
- Crash during restore
- Expired execution claim

#### Required validation gates

- postgres
- docker
- api-scope
- docs

#### Out of scope

- Live production restore
- Changing live DNS/browser destination
- Rewriting backup format without a demonstrated need

#### Expected completion evidence

- Exact existing command: python scripts/smoke_private_server.py --confirm DISPOSABLE_LOCAL --isolated-roles --capacity
- Recovery timings and manifest hashes
- Synthetic ACL and restored artifact verification report
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Source and restore projects are generated/disposable
- Synthetic sessions not called real OIDC acceptance
- All new persistent stores included

#### Source evidence pointers

- Audited source entry point: scripts/smoke_private_server.py
- Audited source entry point: scripts/tests/test_smoke_private_server.py
- Audited source entry point: scripts/tests/test_deployment.py
- Audited source entry point: scripts/deploy.py

## QA-04

### Extend the authorization and revocation matrix to native product surfaces

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | standard |

**Objective:** Prove that new native runs, artifacts, streams and replay/export routes retain server-side scope and revocation behavior.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-02](tasks-P5.md#qa-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/security.py`
- `apps/api/tests/test_security.py`
- `scripts/data_integrity_audit.py`
- `scripts/smoke_ux1_scoped_lists_browser.py`

#### Existing write paths

- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/tests/test_security.py`
- `scripts/data_integrity_audit.py`
- `scripts/smoke_ux1_scoped_lists_browser.py`
- `apps/api/tests/test_action_readiness.py`
- `apps/api/tests/test_native_scope_matrix.py`
- `apps/web/src/MemoryPanel.tsx`

#### Proposed new paths

None.

#### Exclusive lock keys

- `auth-route-registry`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/tests/test_native_scope_matrix.py`
- `file:apps/api/tests/test_security.py`
- `file:scripts/data_integrity_audit.py`
- `file:scripts/smoke_ux1_scoped_lists_browser.py`
- `native-scope-matrix`
- `file:apps/api/tests/test_action_readiness.py`
- `file:apps/web/src/MemoryPanel.tsx`

#### Implementation steps

- Inventory every added route and resource operation against viewer/editor/reviewer/admin/revoked membership.
- Add two-workspace/two-project private/shared fixture matrix.
- Test permission rechecks at use/dispatch and artifact retrieval, not only creation.
- Cover nested ID/cursor substitution and stale browser scope caches.

#### Acceptance criteria

- Unknown route policy is denied.
- Cross-workspace/project object substitution fails.
- Revoked source cannot be retrieved through citation/replay/export.
- UI visibility never supplies authorization.

#### Failure cases

- Old private conversation URL
- Cross-workspace cursor
- Revocation between tool read and continuation
- Parent/child scope mismatch
- Stale tab after workspace switch

#### Required validation gates

- api-scope
- postgres
- browser

#### Out of scope

- Inventing a second RBAC system
- Removing existing foreign-key guards
- Changing role meanings without contract approval

#### Expected completion evidence

- Route/action/role matrix
- API negative-case counts
- Actual narrow/browser scope-recovery screenshots
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Authority remains server-side
- No regression in existing local-operator fail-closed route policy

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/authorized_routes.py
- Audited source entry point: apps/api/agentic_company/security.py
- Audited source entry point: apps/api/tests/test_security.py
- Audited source entry point: scripts/data_integrity_audit.py

## QA-05

### Verify real identity and browser session lifecycle

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | standard |

**Objective:** Turn existing identity prechecks and synthetic tests into reproducible real isolated IdP/browser evidence.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-04](tasks-P5.md#qa-04)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/security.py`
- `apps/api/agentic_company/oidc.py`
- `apps/api/agentic_company/identity_preflight.py`
- `apps/api/tests/test_security.py`
- `scripts/smoke_account_sessions_browser.py`
- `scripts/smoke_workspace_administration_browser.py`
- `docs/DEPLOYMENT.md`

#### Existing write paths

- `scripts/smoke_account_sessions_browser.py`
- `scripts/smoke_workspace_administration_browser.py`
- `apps/api/tests/test_security.py`
- `docs/DEPLOYMENT.md`
- `docs/OPERATIONS.md`
- `scripts/keycloak_fixture.py`
- `scripts/tests/test_keycloak_fixture.py`

#### Proposed new paths

- `docs/acceptance/IDENTITY.md` (proposed)

#### Exclusive lock keys

- `file:apps/api/tests/test_security.py`
- `file:docs/DEPLOYMENT.md`
- `file:docs/OPERATIONS.md`
- `file:docs/acceptance/IDENTITY.md`
- `file:scripts/smoke_account_sessions_browser.py`
- `file:scripts/smoke_workspace_administration_browser.py`
- `identity-acceptance`
- `file:scripts/keycloak_fixture.py`
- `file:scripts/tests/test_keycloak_fixture.py`

#### Implementation steps

- Document a disposable identity fixture and TLS/browser origin configuration.
- Execute login/callback/logout/expiry/own-session revoke and all workspace roles.
- Exercise rotated signing keys, IdP outage and stale tabs.
- Record separately application-session logout and IdP sign-in persistence.

#### Acceptance criteria

- Real sign-in produces only authorized workspace visibility.
- Session revocation blocks the affected application's next request.
- Role claims cannot create membership.
- Precheck reports never claim full identity acceptance.

#### Failure cases

- Wrong issuer/audience
- Reused callback
- Expired session
- Identity provider unavailable
- Membership revoked while tab is open

#### Required validation gates

- api-scope
- browser
- docker
- docs

#### Out of scope

- Mandatory external agent platform
- Built-in account subsystem without its own ADR
- Production identity administration

#### Expected completion evidence

- Real fixture/browser run report
- Role and session screenshots with synthetic identities
- Explicit missing environment checks if not runnable
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Session behavior measured, not inferred from mocked JWTs
- No credential/token storage in evidence

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/security.py
- Audited source entry point: apps/api/agentic_company/oidc.py
- Audited source entry point: apps/api/agentic_company/identity_preflight.py
- Audited source entry point: apps/api/tests/test_security.py

## QA-06

### Strengthen migration invariants and supported-version upgrade checks

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | senior-review |

**Objective:** Verify security-critical schema constraints and data preservation beyond table/column/string-length parity.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-02](tasks-P5.md#qa-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/migration_check.py`
- `apps/api/tests/test_migrations.py`
- `apps/api/tests/migration_test_helpers.py`
- `scripts/tests/fixtures/published_upgrade.sql`
- `scripts/data_integrity_audit.py`
- `scripts/deploy.py`

#### Existing write paths

- `apps/api/agentic_company/migration_check.py`
- `apps/api/tests/test_migrations.py`
- `apps/api/tests/migration_test_helpers.py`
- `scripts/data_integrity_audit.py`
- `docs/OPERATIONS.md`
- `apps/api/migrations/env.py`
- `scripts/tests/test_data_integrity_audit.py`

#### Proposed new paths

- `apps/api/tests/test_postgres_upgrade_invariants.py` (proposed)
- `apps/api/agentic_company/schema_metadata.py` (proposed)

#### Exclusive lock keys

- `file:apps/api/agentic_company/migration_check.py`
- `file:apps/api/tests/migration_test_helpers.py`
- `file:apps/api/tests/test_migrations.py`
- `file:apps/api/tests/test_postgres_upgrade_invariants.py`
- `file:docs/OPERATIONS.md`
- `file:scripts/data_integrity_audit.py`
- `migration-fixtures`
- `schema-invariant-checks`
- `file:apps/api/migrations/env.py`
- `file:scripts/tests/test_data_integrity_audit.py`
- `file:apps/api/agentic_company/schema_metadata.py`

#### Implementation steps

- Define a limited explicit set of required composite FKs, uniqueness, nullability and index invariants.
- Run fresh and supported previous-release fixtures to head on PostgreSQL.
- Assert startup rejection on incompatible schema and validate grants after migration.
- Document safe rollback-by-restore and existing guarded downgrade behavior.

#### Acceptance criteria

- Missing critical scope FK is detected.
- Existing IDs, approvals, provenance, artifacts and budgets preserved.
- Unsafe downgrade with unrepresentable records refuses before data loss.
- Standalone migration refuses running writers.

#### Failure cases

- Cross-scope legacy row
- Interrupted backfill
- Duplicate scoped key
- Missing index/constraint
- Worker starts before grants

#### Required validation gates

- api-unit
- api-scope
- postgres
- docker
- docs

#### Out of scope

- Editing published migrations to hide failures
- Universal destructive downgrade
- Zero-downtime rolling upgrade promise

#### Expected completion evidence

- Before/after invariant report
- PostgreSQL upgrade case counts
- Release/schema compatibility notes
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- No unreviewed data deletion
- Database invariant checks are intentional and dialect-aware

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/migration_check.py
- Audited source entry point: apps/api/tests/test_migrations.py
- Audited source entry point: apps/api/tests/migration_test_helpers.py
- Audited source entry point: scripts/tests/fixtures/published_upgrade.sql

## QA-07

### Extend native crash and unknown-effect recovery tests

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | standard |

**Objective:** Verify new native lifecycle transitions under interruption by extending existing recovery and ledger tests.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-02](tasks-P5.md#qa-02)
- [QA-03](tasks-P5.md#qa-03)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/tests/test_db_roles_postgres.py`
- `apps/api/agentic_company/model_run_results.py`
- `apps/api/agentic_company/model_unknown_close.py`
- `apps/api/agentic_company/external_operations.py`
- `scripts/smoke_private_server.py`

#### Existing write paths

- `apps/api/tests/test_db_roles_postgres.py`
- `scripts/smoke_private_server.py`

#### Proposed new paths

- `apps/api/tests/test_native_recovery_faults.py` (proposed)

#### Exclusive lock keys

- `deployment`
- `file:apps/api/tests/test_db_roles_postgres.py`
- `file:apps/api/tests/test_native_recovery_faults.py`
- `file:scripts/smoke_private_server.py`
- `native-recovery-fixture`
- `private-server-rehearsal`

#### Implementation steps

- Enumerate preclaim/postclaim/presend/postsend/precommit/presettlement/cancel/revoke crash points.
- Use deterministic fault injection around new native contracts.
- Run actual PostgreSQL claims and process restart cases.
- Assert recorded outcomes, claim fences, artifact hashes and ledger totals.

#### Acceptance criteria

- Old lease holder cannot commit after reassignment.
- Unknown provider/external effect is not silently retried.
- Repeated event cannot double charge or elevate permission.
- Cancellation defines a no-new-dispatch boundary.

#### Failure cases

- Kill after external effect before DB commit
- Timeout without provider receipt
- Duplicate completion event
- Cancel races with tool send
- Revocation races with resume

#### Required validation gates

- api-unit
- postgres
- docker

#### Out of scope

- Random chaos against production
- Changing core state semantics solely to make tests pass

#### Expected completion evidence

- Fault-point/state-transition table
- Actual restart/reconciliation report
- Budget and effect attempt counts
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- At-most-once known dispatch claims stay bounded
- Unknown outcomes remain honest

#### Source evidence pointers

- Audited source entry point: apps/api/tests/test_db_roles_postgres.py
- Audited source entry point: apps/api/agentic_company/model_run_results.py
- Audited source entry point: apps/api/agentic_company/model_unknown_close.py
- Audited source entry point: apps/api/agentic_company/external_operations.py

## REL-01

### Execute real native model compatibility and user acceptance

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | senior-review |

**Objective:** Prove the declared provider/model combinations through bounded native request-to-output-to-review journeys, distinct from fixture or connectivity checks.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-02](tasks-P2.md#gate-02)
- [QA-04](tasks-P5.md#qa-04)
- [OPS-01](tasks-P5.md#ops-01)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C5](CONTRACTS.md) (section C5)
- [C6](CONTRACTS.md) (section C6)
- [C7](CONTRACTS.md) (section C7)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `scripts/accept_model_knowledge.py`
- `apps/api/agentic_company/model_runtime_config.py`
- `apps/api/agentic_company/provider_results.py`
- `apps/api/agentic_company/chat_dispatch.py`
- `docs/plan/VALIDATION.md`
- `docs/plan/RELEASE.md`

#### Existing write paths

- `scripts/accept_model_knowledge.py`
- `docs/plan/VALIDATION.md`

#### Proposed new paths

- `docs/acceptance/native-model-matrix.md` (proposed)
- `scripts/accept_native_delivery.py` (proposed)

#### Exclusive lock keys

- `file:docs/acceptance/native-model-matrix.md`
- `file:docs/plan/VALIDATION.md`
- `file:scripts/accept_model_knowledge.py`
- `file:scripts/accept_native_delivery.py`
- `live-provider-acceptance`
- `plan-catalog`
- `release-evidence`

#### Implementation steps

- Select named supported configured models/transports and a synthetic scenario under existing approved finite budget; do not imply every OpenAI-compatible endpoint works.
- Execute actual structured response/tool/context/usage/output/review flow; record exact model/config/price revisions and receipts.
- Exercise supported timeout/unknown and capability denial behavior without repeated ambiguous sends.
- Record human ordinary-route comprehension and result review separately from automated assertions; expose NOT_RUN as unsupported evidence, not PASS.
- Proposed path qualification for scripts/accept_native_delivery.py: proposed only if current harness lacks the vertical slice. Reuse an existing equivalent when present at the execution revision.

#### Acceptance criteria

- Each claimed model combination has exact-revision real run/output/review evidence.
- Quoted/reserved/reported/settled costs remain distinguished.
- Keyless/fixture tests are labeled independently.
- Missing provider access leaves that support claim unverified.

#### Failure cases

- Provider has incompatible tool/structured output behavior.
- Response model identity mismatch.
- Unreported or excessive usage.
- Timeout after send.
- No valid persisted output.
- Human review targets wrong revision.

#### Required validation gates

- live-model
- browser
- api-scope
- docs

#### Out of scope

- No unbounded model benchmark.
- No paid calls without the existing configured budget/authority.
- No inferred universal compatibility.

#### Expected completion evidence

- A real supported model/configuration matrix with bounded run IDs, usage, output/review revisions, and separately recorded missing configurations.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Actual inference evidence
- Support matrix honesty
- Bounded cost

#### Source evidence pointers

- accept_model_knowledge.py existing real-model acceptance entry
- provider_results.py strict response validation
- docs/plan/VALIDATION.md live provider evidence definition

## REL-02

### Verify candidate provenance dependency scans and licensing

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P0 | M | senior-review |

**Objective:** Verify existing image attestations and reproducible dependency/security evidence against the actual release candidate digest.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-01](tasks-P0.md#qa-01)
- [QA-06](tasks-P5.md#qa-06)

#### Contracts

- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `.github/workflows/images.yml`
- `.github/workflows/ci.yml`
- `scripts/verify_candidate.sh`
- `scripts/review_bundle.py`
- `LICENSE`
- `NOTICE`
- `apps/api/pyproject.toml`
- `apps/web/package.json`
- `docs/plan/RELEASE.md`

#### Existing write paths

- `.github/workflows/images.yml`
- `scripts/verify_candidate.sh`
- `docs/plan/RELEASE.md`

#### Proposed new paths

- `scripts/verify_release_provenance.py` (proposed)
- `scripts/tests/test_release_provenance.py` (proposed)

#### Exclusive lock keys

- `ci`
- `dependency-policy`
- `file:.github/workflows/images.yml`
- `file:docs/plan/RELEASE.md`
- `file:scripts/tests/test_release_provenance.py`
- `file:scripts/verify_candidate.sh`
- `file:scripts/verify_release_provenance.py`
- `plan-catalog`
- `release-artifacts`

#### Implementation steps

- Inspect current SBOM/provenance generation and reuse its artifacts rather than emitting duplicate manifests.
- Verify source/image digest/attestation relationship and dependency lock inputs; make missing/mismatched evidence a named failure.
- Run selected source/dependency/container scans with explicit severity/exception policy and record executed tools/versions.
- Review newly introduced libraries/fonts/assets/licenses and document scoped unresolved issues.
- Proposed path qualification for scripts/verify_release_provenance.py: proposed if existing workflow verification is insufficient. Reuse an existing equivalent when present at the execution revision.

#### Acceptance criteria

- Candidate image evidence resolves to the intended source and digest.
- Missing/invalid provenance or required scan cannot be called passing.
- License/NOTICE changes cover actual redistributed dependencies/assets.
- Scan success is not described as a comprehensive security audit.

#### Failure cases

- Attestation for another tag/digest.
- Stale lockfile or unpinned build input.
- Scanner unavailable.
- Known finding silently ignored.
- Bundled font/library license omitted.

#### Required validation gates

- api-unit
- docker
- docs

#### Out of scope

- No automatic release publish.
- No fabricated vulnerability-free claim.
- No duplicate SBOM system when existing one suffices.

#### Expected completion evidence

- Candidate source/image-digest provenance, verified scan results, license decisions, and rejection of mismatched evidence.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Supply-chain identity
- Honest scanner results
- Redistribution obligations

#### Source evidence pointers

- Existing images workflow emits SBOM/provenance per baseline review
- verify_candidate.sh/review_bundle.py existing release helpers
- docs/plan/RELEASE.md candidate packet requirements

## OPS-05

### Add correlated native execution traces with first-party inspection

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P1 | M | standard |

**Objective:** Connect API, queue, model and tool events without making an external observability product mandatory.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-01](tasks-P0.md#qa-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/run_events.py`
- `apps/api/agentic_company/run_inspection.py`
- `apps/api/agentic_company/model_run_calls.py`
- `apps/api/agentic_company/security_logging.py`
- `apps/api/agentic_company/worker_observation.py`
- `apps/api/pyproject.toml`

#### Existing write paths

- `apps/api/agentic_company/run_events.py`
- `apps/api/agentic_company/run_inspection.py`
- `apps/api/agentic_company/security_logging.py`
- `apps/api/pyproject.toml`

#### Proposed new paths

- `apps/api/agentic_company/telemetry.py` (proposed)
- `apps/api/tests/test_telemetry.py` (proposed)

#### Exclusive lock keys

- `file:apps/api/agentic_company/run_events.py`
- `file:apps/api/agentic_company/run_inspection.py`
- `file:apps/api/agentic_company/security_logging.py`
- `file:apps/api/agentic_company/telemetry.py`
- `file:apps/api/pyproject.toml`
- `file:apps/api/tests/test_telemetry.py`
- `run-event-contract`
- `telemetry-schema`

#### Implementation steps

- Define request/run/step/attempt correlation and sanitized error/timing fields.
- Instrument approved event boundaries; optional OpenTelemetry export uses the same identifiers.
- Keep prompt/result bodies off by default and redact credentials.
- Keep domain DB/events authoritative if exporter is down.
- If an OpenTelemetry dependency is needed, add only the reviewed compatible optional package set in pyproject.toml; do not upgrade unrelated dependencies.

#### Acceptance criteria

- One native outcome can be traced across processes.
- Retry attempts link to prior attempt without overwriting evidence.
- Telemetry failure cannot repeat a tool effect.
- Product Run inspection works without external collector.

#### Failure cases

- Exporter unavailable
- Oversized prompt metadata
- Secret in exception
- Missing span parent
- Unknown model response

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- Mandatory Langfuse or other agent platform
- Prompt body logging by default
- Trace store as state authority

#### Expected completion evidence

- Sanitized sample trace
- Cross-process correlation test
- Redaction and exporter-outage tests
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Privacy and trace cardinality
- Authoritative state unaffected

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/run_events.py
- Audited source entry point: apps/api/agentic_company/run_inspection.py
- Audited source entry point: apps/api/agentic_company/model_run_calls.py
- Audited source entry point: apps/api/agentic_company/security_logging.py

## OPS-06

### Unify worker inventory and add bounded operational metrics

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P1 | M | standard |

**Objective:** Extend existing runtime reports and watch alerts with measurable service health.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-03](tasks-P5.md#qa-03)
- [OPS-05](tasks-P5.md#ops-05)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/worker_observation.py`
- `apps/api/agentic_company/runtime_work_status.py`
- `apps/api/agentic_company/operations_api.py`
- `scripts/deploy.py`
- `scripts/server_watch_delivery.py`
- `scripts/tests/test_deployment.py`

#### Existing write paths

- `apps/api/agentic_company/worker_observation.py`
- `apps/api/agentic_company/runtime_work_status.py`
- `apps/api/agentic_company/operations_api.py`
- `scripts/deploy.py`
- `scripts/tests/test_deployment.py`

#### Proposed new paths

- `apps/api/agentic_company/operational_metrics.py` (proposed)
- `apps/api/tests/test_operational_metrics.py` (proposed)

#### Exclusive lock keys

- `deployment`
- `file:apps/api/agentic_company/operational_metrics.py`
- `file:apps/api/agentic_company/operations_api.py`
- `file:apps/api/agentic_company/runtime_work_status.py`
- `file:apps/api/agentic_company/worker_observation.py`
- `file:apps/api/tests/test_operational_metrics.py`
- `file:scripts/deploy.py`
- `file:scripts/tests/test_deployment.py`
- `operations-metrics`
- `runtime-report-schema`
- `worker-inventory`

#### Implementation steps

- Replace disconnected expected-worker counts with one versioned inventory.
- Expose restricted internal request/error/latency/queue/lease/resource metrics.
- Keep tenant/user/run IDs out of labels.
- Rehearse existing alert/recovery and webhook pending delivery with new thresholds.

#### Acceptance criteria

- New/removed worker reconciles consistently across process registry and reports.
- Stalled lease and queue age cause actionable alert.
- Missing observation cannot clear unresolved reservation warning.
- Metrics cannot disclose tenant content or identifiers.

#### Failure cases

- Stopped worker
- Stalled queue
- Alert receiver unavailable
- Missing observations
- Excessive metric cardinality

#### Required validation gates

- api-unit
- docker
- api-scope

#### Out of scope

- Replacing existing server-watch
- Public unauthenticated metrics
- External SaaS dependency

#### Expected completion evidence

- Alert-to-recovery report
- Metrics field/label inventory
- Supported-host threshold rationale
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Existing report/alert semantics preserved
- No magic worker-count coupling

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/worker_observation.py
- Audited source entry point: apps/api/agentic_company/runtime_work_status.py
- Audited source entry point: apps/api/agentic_company/operations_api.py
- Audited source entry point: scripts/deploy.py

## OPS-07

### Enforce workload quotas and fair native admission

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P1 | M | senior-review |

**Objective:** Prevent one workspace or unbounded native job from exhausting shared execution resources.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-02](tasks-P5.md#qa-02)
- [OPS-01](tasks-P5.md#ops-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/model_budget_policy.py`
- `apps/api/agentic_company/model_capacity.py`
- `apps/api/agentic_company/tool_grants.py`
- `apps/api/agentic_company/task_dispatcher.py`
- `compose.server.yml`

#### Existing write paths

- `apps/api/agentic_company/task_dispatcher.py`
- `apps/api/agentic_company/model_budget_policy.py`
- `docs/OPERATIONS.md`

#### Proposed new paths

- `apps/api/agentic_company/workload_quotas.py` (proposed)
- `apps/api/tests/test_workload_quotas.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/model_budget_policy.py`
- `file:apps/api/agentic_company/task_dispatcher.py`
- `file:apps/api/agentic_company/workload_quotas.py`
- `file:apps/api/tests/test_workload_quotas.py`
- `file:docs/OPERATIONS.md`
- `model-accounting`
- `native-admission-policy`
- `native-dispatch`
- `quota-schema`

#### Implementation steps

- Approve limits for concurrent/queued runs, tool calls, wall time, output/import/artifact bytes.
- Use atomic scoped admission and fair queue selection.
- Return stable queued/denied reasons for UI.
- Introduce additive policy/usage schema only through the shared migration owner.

#### Acceptance criteria

- Concurrent jobs cannot exceed hard scoped limits.
- One workspace does not indefinitely monopolize workers.
- Cancellation releases only reversible resources.
- Unknown effects remain accounted and are not retried to bypass limits.

#### Failure cases

- Concurrent limit race
- Quota lowered during run
- Disk exhausted
- Unknown effect at timeout
- Repeated admission request

#### Required validation gates

- api-unit
- postgres
- docker

#### Out of scope

- Second monetary ledger
- Unlimited execution fallback
- Distributed scheduler rewrite

#### Expected completion evidence

- Concurrency/fairness workload report
- Quota policy contract
- Atomic admission negative tests
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Accounting and authority boundaries
- Migration/backfill owned with core schema

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/model_budget_policy.py
- Audited source entry point: apps/api/agentic_company/model_capacity.py
- Audited source entry point: apps/api/agentic_company/tool_grants.py
- Audited source entry point: apps/api/agentic_company/task_dispatcher.py

## OPS-09

### Define bounded retention and scoped archive/export lifecycle

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P1 | M | senior-review |

**Objective:** Make stored native work manageable without breaking provenance, references or tenant boundaries.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-04](tasks-P5.md#qa-04)
- [QA-03](tasks-P5.md#qa-03)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/knowledge_lifecycle.py`
- `apps/api/agentic_company/security.py`
- `apps/api/agentic_company/storage_ops.py`
- `docs/OPERATIONS.md`

#### Existing write paths

- `docs/OPERATIONS.md`
- `apps/api/tests/test_managed_artifacts.py`

#### Proposed new paths

- `apps/api/agentic_company/retention_policy.py` (proposed)
- `apps/api/tests/test_retention_policy.py` (proposed)
- `docs/retention-policy.md` (proposed)

#### Exclusive lock keys

- `artifact-lifecycle`
- `db-schema`
- `file:apps/api/agentic_company/retention_policy.py`
- `file:apps/api/tests/test_managed_artifacts.py`
- `file:apps/api/tests/test_retention_policy.py`
- `file:docs/OPERATIONS.md`
- `file:docs/retention-policy.md`
- `retention-contract`

#### Implementation steps

- Specify archive/tombstone/export/purge policy and reference preservation.
- Implement dry-run counts/bytes and bounded cleanup behind explicit admin authority.
- Account separately for backups and external destination retention.
- Block cleanup of active referenced data unless contract explicitly permits it.

#### Acceptance criteria

- Dry-run changes no stored content.
- Deletion/export cannot cross workspace or private ownership.
- Provenance remains readable according to retention policy.
- Irreversible purge and backup retention limitations are explicit.

#### Failure cases

- Active run references artifact
- Revoked source in export
- Concurrent retention change
- Cross-scope identifier
- Backup still retains tombstoned data

#### Required validation gates

- api-unit
- api-scope
- postgres
- docs

#### Out of scope

- Immediate irreversible mass purge
- Invented legal retention duration
- Claiming remote/backed-up data is instantly erased

#### Expected completion evidence

- Approved retention matrix
- Dry-run and reference fixture reports
- Restore/lifecycle interaction notes
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Reversibility and scope
- No accidental deletion through migrations

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/managed_artifacts.py
- Audited source entry point: apps/api/agentic_company/knowledge_lifecycle.py
- Audited source entry point: apps/api/agentic_company/security.py
- Audited source entry point: apps/api/agentic_company/storage_ops.py

## OPS-10

### Add protected audit retention and export durability policy

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P1 | S | standard |

**Objective:** Preserve the existing security audit model while defining bounded retention and optional protected export.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-04](tasks-P5.md#qa-04)
- [OPS-06](tasks-P5.md#ops-06)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/security.py`
- `apps/api/agentic_company/security_logging.py`
- `apps/api/tests/test_security.py`
- `docs/OPERATIONS.md`
- `docs/PUBLIC_READINESS.md`

#### Existing write paths

- `apps/api/tests/test_security.py`
- `docs/OPERATIONS.md`

#### Proposed new paths

- `apps/api/agentic_company/audit_sink.py` (proposed)
- `apps/api/tests/test_audit_sink.py` (proposed)

#### Exclusive lock keys

- `audit-export-contract`
- `audit-retention`
- `db-schema`
- `file:apps/api/agentic_company/audit_sink.py`
- `file:apps/api/tests/test_audit_sink.py`
- `file:apps/api/tests/test_security.py`
- `file:docs/OPERATIONS.md`

#### Implementation steps

- Specify required audit event/actor/target/decision fields using current schema.
- Keep existing bounded workspace export and pagination behavior.
- Add optional protected sink with bounded delivery state and redaction.
- Document retention, availability and recovery behavior without weakening fail-closed protected writes.

#### Acceptance criteria

- Export remains workspace/action scoped and audited.
- Sink outage does not silently erase authoritative audit events.
- No credentials or unnecessary payload body exported.
- Retention never deletes required active incident/review evidence without policy.

#### Failure cases

- Sink unavailable
- Oversized export
- Cross-workspace cursor
- Duplicate delivery
- Untrusted endpoint redirect

#### Required validation gates

- api-unit
- api-scope
- docs

#### Out of scope

- Mandatory commercial logging service
- Replacing authoritative audit DB
- Weakening existing audit-unavailable denial

#### Expected completion evidence

- Sanitized export/sink contract
- Outage/duplicate-delivery tests
- Retention/recovery runbook
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Audit authority and privacy
- Bounded delivery and existing UI compatibility

#### Source evidence pointers

- Audited source entry point: apps/api/agentic_company/security.py
- Audited source entry point: apps/api/agentic_company/security_logging.py
- Audited source entry point: apps/api/tests/test_security.py
- Audited source entry point: docs/OPERATIONS.md

## QA-08

### Measure supported-host capacity and recovery performance

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P5 | P1 | M | standard |

**Objective:** Publish a reproducible support envelope from measured native workloads rather than guessed performance claims.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-03](tasks-P5.md#qa-03)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `scripts/smoke_private_server.py`
- `scripts/smoke_ux1_performance_browser.py`
- `apps/api/agentic_company/runtime_work_status.py`
- `compose.server.yml`

#### Existing write paths

- `scripts/smoke_private_server.py`
- `scripts/smoke_ux1_performance_browser.py`
- `docs/DEPLOYMENT.md`
- `apps/web/src/OrganizationPanel.tsx`

#### Proposed new paths

- `docs/acceptance/CAPACITY.md` (proposed)

#### Exclusive lock keys

- `capacity-fixtures`
- `deployment`
- `file:docs/DEPLOYMENT.md`
- `file:docs/acceptance/CAPACITY.md`
- `file:scripts/smoke_private_server.py`
- `file:scripts/smoke_ux1_performance_browser.py`
- `private-server-rehearsal`
- `file:apps/web/src/OrganizationPanel.tsx`

#### Implementation steps

- Declare synthetic workload and host CPU/RAM/storage/container identities.
- Measure API/frontend/queue/native outcome latency, memory/disk, backup and restore.
- Separate provider waiting from application overhead.
- Set thresholds after baseline measurement and add regression criteria.

#### Acceptance criteria

- Results include raw counts and environment identity.
- No stranded reservations or cross-scope output under concurrent workload.
- Queue wait and recovery times meet the subsequently accepted threshold.
- Idle worker heartbeat alone does not satisfy useful-outcome benchmark.

#### Failure cases

- One workspace saturates queue
- Disk approaches limit
- Provider stalls
- Concurrent imports and runs
- Large artifact rendering

#### Required validation gates

- postgres
- docker
- browser

#### Out of scope

- Invented benchmark numbers
- Premature Kubernetes/HA rewrite
- Testing real user data

#### Expected completion evidence

- Versioned workload parameters
- Raw timings and percentile calculation
- Observed CPU/RAM/storage envelope
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Reproducible meaningful workload
- Thresholds backed by measurements

#### Source evidence pointers

- Audited source entry point: scripts/smoke_private_server.py
- Audited source entry point: scripts/smoke_ux1_performance_browser.py
- Audited source entry point: apps/api/agentic_company/runtime_work_status.py
- Audited source entry point: compose.server.yml
