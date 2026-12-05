# P6 — Release and improve

Generated from [backlog.json](backlog.json). See the [task index](TASKS.md) and [handoff](HANDOFF.md).

## GATE-06

### Verify the full declared release evidence packet

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P6 | P0 | M | senior-review |

**Objective:** The supported release scope, integrated candidate and upgrade documentation are complete and mutually consistent.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-05](tasks-P5.md#gate-05)
- [REL-03](tasks-P6.md#rel-03)
- [REL-04](tasks-P6.md#rel-04)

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

- `docs/acceptance/gate-06.md` (proposed)

#### Exclusive lock keys

- `file:docs/acceptance/gate-06.md`
- `milestone-evidence`
- `plan-catalog`

#### Implementation steps

- Verify all milestone and release dependencies are done with exact-candidate evidence.
- Cross-check release packet source/tree/images/schema, actual executed counts, UI captures, native outputs, upgrade/restore and known limitations.
- Confirm remote repository/release/deployment status only from observed operations authorized in the session.
- Leave future/deferred capabilities explicit and preserve unresolved support gaps as blockers.

#### Acceptance criteria

- Every declared release card is transitively covered by accepted evidence.
- Release documentation describes implemented supported behavior only.
- No required gate remains PARTIAL/BLOCKED/NOT_RUN.
- Completion report distinguishes prepared, pushed, merged and deployed states.

#### Failure cases

- Late code change invalidates evidence.
- Required deferred card treated as satisfied dependency.
- Docs reference hypothetical UI/output.
- Unsupported promotion status claim.

#### Required validation gates

- plan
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

- docs/plan/ROADMAP.md:GATE-06 milestone result
- docs/plan/VALIDATION.md required evidence categories
- All explicit P6 predecessor cards and prior gate records

## REL-03

### Publish the documented scope and tested upgrade packet

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P6 | P0 | M | standard |

**Objective:** Prepare complete user/operator documentation that matches the integrated supported release and its tested upgrade/recovery path.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-05](tasks-P5.md#gate-05)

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

- `README.md`
- `docs/DEPLOYMENT.md`
- `docs/OPERATIONS.md`
- `docs/ARCHITECTURE.md`
- `CHANGELOG.md`
- `docs/plan/RELEASE.md`
- `docs/plan/VALIDATION.md`

#### Existing write paths

- `README.md`
- `docs/DEPLOYMENT.md`
- `docs/OPERATIONS.md`
- `CHANGELOG.md`
- `docs/plan/RELEASE.md`
- `docs/plan/INTEGRATION.md`

#### Proposed new paths

- `docs/USER_JOURNEYS.md` (proposed)
- `docs/UPGRADE_RELEASE_PACKET.md` (proposed)

#### Exclusive lock keys

- `deployment-docs`
- `file:CHANGELOG.md`
- `file:README.md`
- `file:docs/DEPLOYMENT.md`
- `file:docs/OPERATIONS.md`
- `file:docs/UPGRADE_RELEASE_PACKET.md`
- `file:docs/USER_JOURNEYS.md`
- `file:docs/plan/RELEASE.md`
- `plan-catalog`
- `release-docs`
- `file:docs/plan/INTEGRATION.md`

#### Implementation steps

- Write actual setup, first useful task, native Agent preparation, context/output/review, routine and recovery journeys against integrated routes.
- State supported host/provider/IdP combinations and concrete unavailable/deferred capabilities.
- Record schema/image/source identities and exercised empty-install/previous-version upgrade/backup-restore procedure; preserve unknown runs/reservations/history.
- Validate commands, links and public-language constraints; distinguish preparation from authorized promotion.

#### Acceptance criteria

- A new operator can follow the selected supported installation and first task without undocumented framework dependencies.
- Upgrade packet matches exact tested schema/images and states rollback limits.
- Documentation never describes a planned card as implemented.
- Known limitations and unrun environment checks are visible.

#### Failure cases

- Command copied from obsolete branch.
- Migration number assumed globally free.
- Rollback erases new immutable records.
- Public doc leaks installation credentials.
- Prototype screenshot presented as production.

#### Required validation gates

- docs
- plan

#### Out of scope

- No unauthorized production upgrade.
- No claim every OS/provider supported.
- No unsupported destructive downgrade instructions.

#### Expected completion evidence

- An operator-followed install/upgrade/rollback packet tied to the selected release and its actual support matrix.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Executable instructions
- Support scope
- Data-preserving upgrade

#### Source evidence pointers

- docs/plan/RELEASE.md migration and candidate packet contract
- README.md supported Linux self-hosted path
- docs/OPERATIONS.md existing operator procedures

## REL-04

### Assemble and verify the integrated release candidate

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P6 | P0 | M | senior-review |

**Objective:** Produce one reviewable candidate whose code, images, schema, task status and evidence all refer to the same integrated revision.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-00](tasks-P0.md#gate-00)
- [GATE-01](tasks-P1.md#gate-01)
- [GATE-02](tasks-P2.md#gate-02)
- [GATE-03](tasks-P3.md#gate-03)
- [GATE-04](tasks-P4.md#gate-04)
- [GATE-05](tasks-P5.md#gate-05)
- [REL-03](tasks-P6.md#rel-03)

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

- `scripts/verify_candidate.sh`
- `scripts/review_bundle.py`
- `scripts/evaluate_platform.py`
- `scripts/eval_harness.py`
- `docs/plan/RELEASE.md`
- `docs/plan/VALIDATION.md`
- `docs/plan/HANDOFF.md`

#### Existing write paths

- `docs/plan/RELEASE.md`
- `docs/acceptance/release-candidate.md`
- `scripts/release_candidate.py`

#### Proposed new paths

- `scripts/tests/test_release_candidate.py` (proposed)

#### Exclusive lock keys

- `file:docs/acceptance/release-candidate.md`
- `file:docs/plan/RELEASE.md`
- `file:scripts/release_candidate.py`
- `plan-catalog`
- `release-candidate`
- `release-evidence`
- `file:scripts/tests/test_release_candidate.py`

#### Implementation steps

- Verify all selected implementation dependencies and milestone records on the integrated commit; resolve composition defects through new bounded cards, not a silent gate patch.
- Run required complete-checkout, selected deployment, real-native journey and provenance evidence against that exact candidate.
- Assemble sanitized candidate manifest with source/tree/images/schema, actual counts, UX captures, upgrades/restore, unknown costs and limitations.
- Prepare the authorized repository handoff and verify actual remote status before stating pushed/merged/released; perform promotion only within current session authorization.
- Use the read-only exact-source release inspector to bind the candidate identity, evidence-only ledger, integrated scenarios and image/support matrix; structural completion is not acceptance.

#### Acceptance criteria

- Every release claim has candidate-matching evidence.
- No required milestone remains PARTIAL/BLOCKED/NOT_RUN.
- Versioned package and documentation identify the same source/schema/images.
- User receives concrete remaining limitations and handoff status.

#### Failure cases

- Late commit invalidates prior evidence.
- Image built from different source.
- Missing browser/live provider/IdP gate hidden by unit pass.
- Outstanding unknown costs removed to green status.
- Unverified remote push/merge claim.

#### Required validation gates

- plan
- docs
- api-unit
- api-scope
- postgres
- docker
- web
- browser
- live-model

#### Out of scope

- No fixing missing product features inside a gate.
- No automatic production deploy absent authorization.
- No claiming deferred ideas are complete.

#### Expected completion evidence

- An integrated exact-candidate release manifest linking all accepted milestone records and declaring remaining limitations.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Exact-candidate consistency
- Complete gate coverage
- Honest promotion status

#### Source evidence pointers

- docs/plan/RELEASE.md completion criteria
- docs/plan/HANDOFF.md actual-evidence definition of done
- verify_candidate.sh/eval_harness.py/review_bundle.py
