# P0 — Establish the truth

Generated from [backlog.json](backlog.json). See the [task index](TASKS.md) and [handoff](HANDOFF.md).

## FND-01

### Record baseline drift and the selected implementation revision

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P0 | P0 | S | standard |

**Objective:** Reconcile the reviewed planning baseline with current development and feature 55fdb1c before implementation, preserving each revision's evidence separately.

#### Dependencies

None.

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)

#### Read paths

- `README.md`
- `AGENTS.md`
- `docs/ARCHITECTURE.md`
- `docs/plan/BASELINE.md`
- `docs/plan/HANDOFF.md`

#### Existing write paths

- `docs/plan/BASELINE.md`

#### Proposed new paths

- `docs/plan/BASELINE_DELTA.md` (proposed)

#### Exclusive lock keys

- `execution-baseline`
- `file:docs/plan/BASELINE.md`
- `file:docs/plan/BASELINE_DELTA.md`
- `plan-catalog`

#### Implementation steps

- Resolve full SHAs and ancestry for reviewed a91815fffd0259341eccabc9c007e3706dfc2cb8, current integration head and feature 55fdb1c; inspect actual diff and clean/isolated checkout state.
- Record baseline-versus-feature delta, supported deployment, schema head and changed action paths; do not overwrite old source evidence with an unverified new claim.
- Classify each incoming change as existing, implemented-unverified, verified or unresolved; keep the full-target plan open.
- State exact execution base and task/PR base for subsequent assignments.

#### Acceptance criteria

- Every source/test/screenshot claim identifies its revision and environment.
- The newer feature is a separately identified delta with full SHA and integration status.
- No absent or unrun test is reported as passing.

#### Failure cases

- Short SHA resolves ambiguously or branch moved.
- Partial checkout mistaken for complete clone.
- Uncommitted user changes.
- Feature diff conflicts with baseline contract.

#### Required validation gates

- plan
- docs

#### Out of scope

- No destructive reset or shared-history rewrite.
- No claiming all planned work complete.
- No production deployment.

#### Expected completion evidence

- A revision-resolved delta table separating the audited a91815f design baseline, execution feature 55fdb1c, and subsequent implementation commits; includes merge-base/divergence and current route/test path decisions.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Revision provenance
- Scope reconciliation
- Preservation of existing work

#### Source evidence pointers

- docs/plan/BASELINE.md pins earlier inspection revision
- docs/plan/HANDOFF.md requires exact assignment SHA
- Feature 55fdb1c is newer input and must be resolved/reviewed rather than assumed equivalent.

## FND-02

### Freeze additive shared contracts against actual services

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P0 | P0 | M | senior-review |

**Objective:** Convert C1–C9 target contracts into explicit additive implementation decisions that reuse current identities, authority and durable state.

#### Dependencies

- [FND-01](tasks-P0.md#fnd-01)
- [FND-04](tasks-P0.md#fnd-04)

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

- `docs/plan/CONTRACTS.md`
- `docs/plan/ARCHITECTURE.md`
- `docs/plan/BASELINE.md`
- `apps/api/agentic_company/db.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/model_runs.py`
- `apps/api/agentic_company/mission_tasks.py`
- `apps/web/src/api.ts`
- `apps/web/src/routes.ts`

#### Existing write paths

- `docs/plan/CONTRACTS.md`
- `docs/plan/DECISIONS.md`

#### Proposed new paths

- `docs/plan/CONTRACT_MAP.md` (proposed)

#### Exclusive lock keys

- `api-client`
- `auth-route-registry`
- `db-schema`
- `file:docs/plan/CONTRACTS.md`
- `file:docs/plan/CONTRACT_MAP.md`
- `file:docs/plan/DECISIONS.md`
- `plan-catalog`

#### Implementation steps

- Map every target field/action to existing authoritative models/routes/predicates and identify only necessary additions.
- Freeze identity/version/idempotency/error compatibility, read projections, output/review contract, action readiness and native scope policy.
- Allocate migration ownership and route authorization requirements; record preflight checks for paths added after the baseline.
- Review schema/API consumers and preserve old queued/unknown work, citations, approvals and ledgers; split unresolved cross-cutting changes before implementation.

#### Acceptance criteria

- Dependent cards have concrete reuse points and additive contract decisions.
- No target route/table is represented as already implemented.
- Migration/permission compatibility and state mapping are explicit.
- Feature 55fdb1c is reconciled without silently discarding its behavior.

#### Failure cases

- Duplicate source of permission or budget truth.
- Shared enum meaning changed without migration.
- New route lacks explicit role/resource policy.
- New consumer assumes an unimplemented API.

#### Required validation gates

- plan
- docs

#### Out of scope

- No product implementation in this contract card.
- No mandatory external agent platform.
- No destructive domain-model rename.

#### Expected completion evidence

- Reviewed C1-C9 field, state, authority, version, and reuse decisions, including actual endpoint/schema names and compatibility impact.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Compatibility
- Authority ownership
- Dependency executability
- Migration boundaries

#### Source evidence pointers

- docs/plan/CONTRACTS.md explicitly marks target contracts
- AGENTS.md server authority and exact artifact approval invariants
- authorized_routes.py explicit current route policy

## FND-03

### Record skip-aware task and milestone evidence manifests

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P0 | P0 | M | standard |

**Objective:** Make completion status traceable to exact commits and actually executed acceptance checks after evaluator correctness is fixed.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-01](tasks-P0.md#qa-01)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `docs/plan/VALIDATION.md`
- `docs/plan/HANDOFF.md`
- `scripts/evaluate_platform.py`
- `scripts/eval_harness.py`
- `scripts/review_bundle.py`
- `scripts/verify_candidate.sh`
- `scripts/tests/test_evaluate_platform.py`
- `scripts/tests/test_eval_harness.py`
- `scripts/implementation_plan.py`
- `scripts/tests/test_implementation_plan.py`

#### Existing write paths

- `docs/plan/VALIDATION.md`
- `docs/plan/HANDOFF.md`
- `scripts/implementation_plan.py`
- `scripts/tests/test_implementation_plan.py`

#### Proposed new paths

- `docs/plan/evidence-schema.json` (proposed)
- `docs/fixtures/plan-evidence-valid-v1.json` (proposed)
- `docs/fixtures/plan-evidence-invalid-v1.json` (proposed)

#### Exclusive lock keys

- `evidence-schema`
- `file:docs/plan/HANDOFF.md`
- `file:docs/plan/VALIDATION.md`
- `file:docs/plan/evidence-schema.json`
- `plan-catalog`
- `file:scripts/implementation_plan.py`
- `file:scripts/tests/test_implementation_plan.py`
- `file:docs/fixtures/plan-evidence-valid-v1.json`
- `file:docs/fixtures/plan-evidence-invalid-v1.json`

#### Implementation steps

- Reuse QA-01's executed/skipped-aware results and freeze a compact evidence record with commit/tree, gate, verdict, command/artifact, fixture role/viewport/provider and relevant counts.
- Validate required evidence before a task can be marked done; represent PARTIAL/BLOCKED/NOT_RUN independently.
- Keep source inspection, unit fixture, browser fixture, real service and human review evidence distinct.
- Provide synthetic valid/invalid manifests and link them to the coordinator's actual progress tooling rather than building a parallel task database.
- Extend the existing implementation_plan.validate_evidence validator with evidence-class compatibility and exact selected-case/context checks; do not introduce a parallel validator or task registry.

#### Acceptance criteria

- All-skipped or fixture-only evidence cannot satisfy an incompatible release gate.
- A reader can resolve every done task's exact implementation and required check records.
- Private credentials/prompts are excluded from public manifest examples.

#### Failure cases

- Exit zero with zero passed required tests.
- Screenshot from a different commit.
- Missing mandatory gate.
- Contradictory pass/fail records.
- Secret-bearing artifact path/body.

#### Required validation gates

- plan
- docs
- api-unit

#### Out of scope

- No fake completion of untouched cards.
- No new telemetry collection.
- No duplicate task registry if current tooling already supports the schema.

#### Expected completion evidence

- A validated sample evidence packet plus rejected all-skipped, wrong-commit, unknown-gate, and fixture-as-live examples.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Evidence integrity
- Skip semantics
- Reproducible completion

#### Source evidence pointers

- QA-01 repairs evaluate_platform/verify_candidate evidence gaps
- docs/plan/HANDOFF.md completion packet and status semantics
- docs/plan/VALIDATION.md evidence classes

## FND-04

### Inventory actual action admission runtime and budget paths

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P0 | P0 | M | standard |

**Objective:** Trace every supported user action to its real authority, quote, worker, effect and evidence path before freezing shared abstractions.

#### Dependencies

- [FND-01](tasks-P0.md#fnd-01)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C5](CONTRACTS.md) (section C5)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/conversation_turns.py`
- `apps/api/agentic_company/chat_run_preparation.py`
- `apps/api/agentic_company/chat_dispatch.py`
- `apps/api/agentic_company/mission_worker.py`
- `apps/api/agentic_company/mission_plan_model.py`
- `apps/api/agentic_company/collaboration_worker.py`
- `apps/api/agentic_company/patch_model_worker.py`
- `apps/api/agentic_company/model_budget_policy.py`
- `compose.yml`
- `compose.model-registry.yml`

#### Existing write paths

- `docs/plan/BASELINE.md`
- `docs/plan/ARCHITECTURE.md`

#### Proposed new paths

- `docs/plan/ACTION_PATHS.md` (proposed)

#### Exclusive lock keys

- `file:docs/plan/ACTION_PATHS.md`
- `file:docs/plan/ARCHITECTURE.md`
- `file:docs/plan/BASELINE.md`
- `native-runtime-inventory`
- `plan-catalog`

#### Implementation steps

- Map save task, reply, plan mission, consult, execute, review, export and recovery from actual routes through native workers and receipts.
- Identify direct environment-model paths versus registry/admission bridges and which Compose profiles expose each; inspect called functions rather than relying on names.
- Record permission, configuration, cost reservation, cancellation/retry/unknown semantics and ownership for each path.
- Reconcile application ledger enforcement with budget-policy copy; identify concrete gaps for existing OPS/RUN cards rather than inventing a second ledger.

#### Acceptance criteria

- Every C5 initial action has a current service/route/worker/effect mapping or explicit unsupported classification.
- Budget/admission coverage identifies exceptions precisely.
- Missing model does not classify manual task creation as unavailable.

#### Failure cases

- Legacy path still live but omitted.
- Provider path bypasses expected admission.
- Read projection mistaken for mutation authority.
- Model completion confused with task/effect completion.

#### Required validation gates

- plan
- docs

#### Out of scope

- No broad refactor or runtime replacement.
- No paid provider call needed for inventory.
- No assertion of deploy-time behavior from source alone.

#### Expected completion evidence

- An action-to-route-to-admission-to-worker-to-budget/effect inventory with cited current functions and explicit unsupported paths.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Complete actual entry paths
- Budget truth
- Supported versus legacy behavior

#### Source evidence pointers

- mission_worker.py:process_one has recorded-model and direct graph paths
- collaboration_worker.py:main uses through_model_worker=True
- chat_dispatch.py:dispatch_reserved_chat_run
- model_budget_policy.py:budget_view enforcement_available distinction

## FND-05

### Align production acceptance with the supplied visual target

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P0 | P0 | S | standard |

**Objective:** Reconcile the latest user-supplied design reference with current production and lock its concrete implementation target, without generating alternate designs.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)
- [C5](CONTRACTS.md) (section C5)

#### Read paths

- `DESIGN.md`
- `docs/design/REDESIGN.md`
- `docs/design/IMPLEMENTATION.md`
- `docs/design/prototype/index.html`
- `docs/design/prototype/styles.css`
- `docs/plan/UX_SPEC.md`
- `docs/plan/DECISIONS.md`
- `apps/web/src/WorkspaceView.tsx`
- `apps/web/src/WorkspaceDashboard.tsx`

#### Existing write paths

- `docs/plan/UX_SPEC.md`
- `docs/plan/DECISIONS.md`
- `docs/design/IMPLEMENTATION.md`

#### Proposed new paths

- `docs/plan/VISUAL_TARGET.md` (proposed)

#### Exclusive lock keys

- `design-tokens`
- `file:docs/design/IMPLEMENTATION.md`
- `file:docs/plan/DECISIONS.md`
- `file:docs/plan/UX_SPEC.md`
- `file:docs/plan/VISUAL_TARGET.md`
- `plan-catalog`
- `visual-target`

#### Implementation steps

- Identify the latest supplied reference as the target and record its source/capture identity; distinguish it from earlier prototype images and current production screenshots.
- Map layout, spacing, typography, colors, density, navigation and output hierarchy to reusable production components and actual data states.
- Update any obsolete decision suggesting alternate visual directions; retain functional/error/accessibility obligations.
- Create a concise reference-to-production checklist and exact viewport/journey evidence requirements for UX cards.

#### Acceptance criteria

- Implementers can tell precisely which supplied target they must match and which old mockups are contextual only.
- No substitute design concept is introduced.
- Visual acceptance covers actual populated/loading/error/empty states in production routes.
- Latest user preference supersedes older D04 wording.

#### Failure cases

- Old prototype silently selected instead of latest target.
- Reference decorative data mistaken for live capability.
- Only dark happy-path screenshot compared.
- Pixel matching hides inaccessible focus/contrast.

#### Required validation gates

- plan
- docs

#### Out of scope

- No alternate design exploration.
- No image generation.
- No product repaint in this checkpoint.
- No unsupported screenshot functionality advertised.

#### Expected completion evidence

- A reference identity and viewport mapping with same-fixture production screenshots and an explicit discrepancy list against the latest supplied target.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- User target fidelity
- Production mapping
- Honest reference status

#### Source evidence pointers

- Latest user clarification requests exact supplied target
- docs/design/IMPLEMENTATION.md separates prototype from production
- docs/plan/UX_SPEC.md production journey acceptance

## GATE-00

### Verify implementation baseline and contract evidence

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P0 | P0 | M | senior-review |

**Objective:** Baseline, actual runtime path inventory, exact supplied visual target, frozen additive contracts and skip-aware evidence are ready for bounded implementation.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [QA-01](tasks-P0.md#qa-01)
- [FND-01](tasks-P0.md#fnd-01)
- [FND-04](tasks-P0.md#fnd-04)
- [FND-03](tasks-P0.md#fnd-03)
- [FND-05](tasks-P0.md#fnd-05)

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

- `docs/acceptance/gate-00.md` (proposed)

#### Exclusive lock keys

- `file:docs/acceptance/gate-00.md`
- `milestone-evidence`
- `plan-catalog`

#### Implementation steps

- Confirm FND-01/04 identify old baseline and feature delta separately with exact execution SHA.
- Verify C1–C9 have concrete service mappings and the visual checklist uses the user's supplied target.
- Validate task DAG, schema/route preflights, evaluator skip behavior and evidence manifests; record gaps without implementing product work.

#### Acceptance criteria

- All P0 predecessor records meet their own required gates.
- No unresolved contract blocks the first vertical slice.
- No alternate design or unverified current-baseline assumption remains.

#### Failure cases

- Missing route/admission mapping.
- All-skipped evidence marked PASS.
- Reference target ambiguous.
- Uncommitted/partial checkout presented as candidate.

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

- docs/plan/ROADMAP.md:GATE-00 milestone result
- docs/plan/VALIDATION.md required evidence categories
- All explicit P0 predecessor cards and prior gate records

## QA-01

### Make fixture evaluation skip-aware and candidate gates complete

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P0 | P0 | S | economy |

**Objective:** Prevent skipped tests and partial fixture reports from being accepted as complete validation.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)

#### Contracts

- [C9](CONTRACTS.md) (section C9)
- [C3](CONTRACTS.md) (section C3)

#### Read paths

- `scripts/evaluate_platform.py`
- `scripts/eval_harness.py`
- `scripts/verify_candidate.sh`
- `scripts/tests/test_evaluate_platform.py`
- `scripts/tests/test_eval_harness.py`
- `Makefile`

#### Existing write paths

- `scripts/evaluate_platform.py`
- `scripts/eval_harness.py`
- `scripts/verify_candidate.sh`
- `scripts/tests/test_evaluate_platform.py`
- `scripts/tests/test_eval_harness.py`

#### Proposed new paths

- `scripts/pytest_evidence.py` (proposed)
- `scripts/tests/test_pytest_evidence.py` (proposed)
- `scripts/tests/test_verify_candidate.py` (proposed)

#### Exclusive lock keys

- `candidate-gates`
- `evaluation-reports`
- `file:scripts/eval_harness.py`
- `file:scripts/evaluate_platform.py`
- `file:scripts/tests/test_eval_harness.py`
- `file:scripts/tests/test_evaluate_platform.py`
- `file:scripts/verify_candidate.sh`
- `file:scripts/pytest_evidence.py`
- `file:scripts/tests/test_pytest_evidence.py`
- `file:scripts/tests/test_verify_candidate.py`

#### Implementation steps

- Use structured pytest outcomes with exact selected node identities and required executed-case counts.
- Keep PASS/FAIL/SKIPPED/NOT_RUN/PARTIAL distinct; do not infer execution from exit code zero.
- Add web unit tests to the candidate unit gate or delegate consistently to the existing Make targets.
- Preserve existing source/tree/config/dataset hashes and provider NOT_RUN fields.

#### Acceptance criteria

- All-skipped or missing required cases cannot report PASS.
- One passing fixture plus unrun required live evidence remains PARTIAL.
- Timeout, collection failure and malformed result produce explicit failure.
- Web tests and build both run in a candidate gate advertised as complete.

#### Failure cases

- pytest exit zero with one skipped case
- xfail-only outcome
- missing selected node
- timeout
- partial case selection

#### Required validation gates

- api-unit
- docs

#### Out of scope

- Paid model calls
- New release publisher
- Application runtime changes

#### Expected completion evidence

- Focused evaluator test counts and selected-node report
- Before/after example of skipped fixture output
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- No loss of exact-source report identity
- PARTIAL cannot be mistaken for full live acceptance

#### Source evidence pointers

- Audited source entry point: scripts/evaluate_platform.py
- Audited source entry point: scripts/eval_harness.py
- Audited source entry point: scripts/verify_candidate.sh
- Audited source entry point: scripts/tests/test_evaluate_platform.py
