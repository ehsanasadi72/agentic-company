# P2 — Complete native delivery

Generated from [backlog.json](backlog.json). See the [task index](TASKS.md) and [handoff](HANDOFF.md).

## API-03

### Review an exact immutable document revision

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Record accept or request-changes decisions on one delivered document revision without approving newer content or unrelated execution/publication.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [DEL-01](tasks-P2.md#del-01)
- [DEL-02](tasks-P2.md#del-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/task_work_reports.py`
- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/goal_review.py`
- `apps/api/agentic_company/db.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/migrations/versions`

#### Existing write paths

- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/db.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/migrations/versions`
- `apps/api/agentic_company/mission_documents.py`
- `apps/api/agentic_company/task_evidence_policy.py`

#### Proposed new paths

- `apps/api/agentic_company/document_reviews.py` (proposed)
- `apps/api/tests/test_document_reviews.py` (proposed)

#### Exclusive lock keys

- `auth-route-registry`
- `db-schema`
- `document-review-contract`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/document_reviews.py`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/tests/test_document_reviews.py`
- `output-reference-contract`
- `file:apps/api/agentic_company/db.py`
- `file:apps/api/agentic_company/db_role_policy.py`
- `file:apps/api/migrations/versions`
- `task-evidence-contract`
- `file:apps/api/agentic_company/mission_documents.py`
- `file:apps/api/agentic_company/task_evidence_policy.py`

#### Implementation steps

- Use DEL-01/02 actual output identities and freeze additive review storage under C4.
- Bind decision to delivery revision/hash, actor, request identity and expected current review/object version.
- Recheck source/output visibility and reviewer authority inside the decision transaction; preserve immutable history.
- Return exact current decision links to existing work views without changing QA/effect approvals.
- Allocate one additive Alembic revision only after the task starts on the then-current integration head, under the exclusive db-schema lock. Preserve historical migrations; update restricted-role table grants and test empty install, populated upgrade and exact-revision visibility.

#### Acceptance criteria

- Reviewing revision 2 never approves concurrently produced revision 3.
- Same decision request replays idempotently; changed payload conflicts.
- Request-changes feedback links to the reviewed revision and remains visible after a new draft.
- Accepted document stays distinct from publication/QA authorization.

#### Failure cases

- Stale review version or artifact hash.
- Reviewer revoked.
- Private source/output becomes unavailable.
- Duplicate decision races.
- Cross-workspace delivery ID.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No external publish/send.
- No generic approval bypass.
- No automatic approval by producing Agent.

#### Expected completion evidence

- Exact output-revision/hash review records and a concurrent-new-revision test demonstrating no silent approval transfer.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Exact revision binding
- Independent authority
- Append-only review evidence

#### Source evidence pointers

- managed_artifacts.py:visible_artifact/verified_content
- mission_tasks.py:review_task exact advisory proof pattern
- docs/plan/CONTRACTS.md:C4

## CTX-01

### Record an inspectable bounded context manifest

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Explain exactly which current task, skills, sources, memory and history enter each native model call.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-01](tasks-P2.md#run-01)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/conversation_context.py`
- `apps/api/agentic_company/chat_transcript.py`
- `apps/api/agentic_company/context_preview.py`
- `apps/api/agentic_company/run_references.py`
- `apps/api/agentic_company/runtime_prompt_skills.py`
- `apps/api/agentic_company/agent_knowledge_policy.py`

#### Existing write paths

- `apps/api/agentic_company/context_preview.py`
- `apps/api/agentic_company/run_references.py`
- `apps/api/agentic_company/chat_run_preparation.py`
- `apps/api/agentic_company/db.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/agentic_company/model_run_calls.py`
- `apps/api/agentic_company/chat_dispatch.py`
- `apps/api/agentic_company/advisory_model_bridge.py`
- `apps/api/agentic_company/run_inspection.py`
- `apps/api/agentic_company/collaboration_worker.py`
- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/authorized_routes.py`

#### Proposed new paths

- `apps/api/agentic_company/context_manifest.py` (proposed)
- `apps/api/tests/test_context_manifest.py` (proposed)
- `apps/api/agentic_company/call_context.py` (proposed)
- `apps/api/migrations/versions/0106_call_context_manifest.py` (proposed)
- `apps/api/agentic_company/consultation_context.py` (proposed)

#### Exclusive lock keys

- `context-manifest-contract`
- `db-schema`
- `file:apps/api/agentic_company/chat_run_preparation.py`
- `file:apps/api/agentic_company/context_manifest.py`
- `file:apps/api/agentic_company/context_preview.py`
- `file:apps/api/agentic_company/run_references.py`
- `file:apps/api/tests/test_context_manifest.py`
- `model-accounting`
- `model-admission-contract`
- `file:apps/api/agentic_company/db.py`
- `file:apps/api/agentic_company/db_role_policy.py`
- `file:apps/api/agentic_company/model_run_calls.py`
- `file:apps/api/agentic_company/chat_dispatch.py`
- `file:apps/api/agentic_company/advisory_model_bridge.py`
- `file:apps/api/agentic_company/run_inspection.py`
- `file:apps/api/agentic_company/call_context.py`
- `file:apps/api/migrations/versions/0106_call_context_manifest.py`
- `file:apps/api/agentic_company/collaboration_worker.py`
- `file:apps/api/agentic_company/mission_tasks.py`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/consultation_context.py`
- `auth-route-registry`

#### Implementation steps

- Map current transcript/reference/skill pinning into C7 without duplicating source authority.
- Record included item IDs/revisions/hashes and exclusion reasons within a bounded context budget.
- Return only currently authorized manifest information in preview/inspection.
- Recheck exact selected inputs at dispatch and replay as current code does.

#### Acceptance criteria

- Manifest matches actual provider-visible inputs in deterministic tests.
- Agent/Project source policy intersection remains enforced.
- Exclusions such as unavailable/expired/over-budget are explainable.

#### Failure cases

- Source revoked after preview.
- Private memory belongs to another user.
- Expired memory.
- Skill pointer changed.
- Over-budget manifest.
- Corrupt hash.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No auto memory extraction.
- No embeddings.
- No hidden full-history context expansion.

#### Expected completion evidence

- Recorded acceptance demonstration: Manifest matches actual provider-visible inputs in deterministic tests.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Actual prompt correspondence
- Provenance
- ACL revalidation

#### Source evidence pointers

- context_preview.py:preview_selected_context/preview_agent_context
- agent_knowledge_policy.py:effective_knowledge
- runtime_prompt_skills.py:checked_run_prompt_skills
- test_context_preview.py

## DEL-01

### Project existing artifacts into versioned work outputs

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Give conversations, Tasks and Missions one output reference without duplicating existing storage or inventing successful deliverables.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-01](tasks-P2.md#run-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C4](CONTRACTS.md) (section C4)

#### Read paths

- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/task_work_reports.py`
- `apps/api/agentic_company/mission_delivery.py`
- `apps/api/agentic_company/task_delivery_worker.py`
- `apps/api/agentic_company/research_briefs.py`
- `apps/api/agentic_company/native_run_projection.py`

#### Existing write paths

- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/task_work_reports.py`
- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/research_briefs.py`
- `apps/api/agentic_company/native_run_projection.py`

#### Proposed new paths

- `apps/api/agentic_company/work_outputs.py` (proposed)
- `apps/api/tests/test_work_outputs.py` (proposed)

#### Exclusive lock keys

- `artifact-schema`
- `db-schema`
- `file:apps/api/agentic_company/managed_artifacts.py`
- `file:apps/api/agentic_company/task_work_reports.py`
- `file:apps/api/agentic_company/work_outputs.py`
- `file:apps/api/tests/test_work_outputs.py`
- `output-reference-contract`
- `auth-route-registry`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/research_briefs.py`
- `file:apps/api/agentic_company/native_run_projection.py`

#### Implementation steps

- Inventory current artifact producers/storage before defining C4 output references.
- Implement scoped read projection with output type, version/hash, producer, source inputs and review/verification state.
- Reuse immutable storage and existing downloads in this read-only projection. DEL-02 owns new document/revision storage; do not invent persisted revisions for legacy results.
- Test old artifacts and unavailable producer/source links.

#### Acceptance criteria

- An existing report, patch or QA artifact can be referenced consistently from work.
- Reviewed versions remain immutable.
- Read/download rechecks visibility.

#### Failure cases

- Cross-workspace producer or output ID.
- Hash mismatch.
- Revoked artifact/source.
- Model-created reference with no stored content.

#### Required validation gates

- api-unit
- api-scope

#### Out of scope

- No new document editor.
- No storage-provider migration.
- No fabricated preview outputs.

#### Expected completion evidence

- Recorded acceptance demonstration: An existing report, patch or QA artifact can be referenced consistently from work.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Provenance
- Backward compatibility
- Review state distinctions

#### Source evidence pointers

- managed_artifacts.py:verified_content/visible_artifact
- task_work_reports.py
- task_delivery_worker.py:process_one

## GATE-02

### Verify native request output review and recovery

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | senior-review |

**Objective:** The integrated native platform completes the first real versioned delivery journey with scoped sources, exact review and truthful interruption recovery.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-01](tasks-P1.md#gate-01)
- [UX-08](tasks-P2.md#ux-08)
- [UX-10](tasks-P2.md#ux-10)
- [UX-11](tasks-P2.md#ux-11)
- [UX-12](tasks-P2.md#ux-12)
- [UX-13](tasks-P2.md#ux-13)
- [UX-14](tasks-P2.md#ux-14)
- [UX-15](tasks-P2.md#ux-15)
- [UX-16](tasks-P2.md#ux-16)
- [RUN-01](tasks-P2.md#run-01)
- [TOOL-01](tasks-P2.md#tool-01)
- [RUN-02](tasks-P2.md#run-02)
- [RUN-03](tasks-P2.md#run-03)
- [RUN-04](tasks-P2.md#run-04)
- [RUN-05](tasks-P2.md#run-05)
- [RUN-06](tasks-P2.md#run-06)
- [RUN-07](tasks-P2.md#run-07)
- [DEL-01](tasks-P2.md#del-01)
- [DEL-02](tasks-P2.md#del-02)
- [DEL-03](tasks-P2.md#del-03)
- [DEL-04](tasks-P2.md#del-04)
- [DEL-05](tasks-P2.md#del-05)
- [DEL-06](tasks-P2.md#del-06)
- [CTX-01](tasks-P2.md#ctx-01)
- [TOOL-02](tasks-P2.md#tool-02)
- [API-03](tasks-P2.md#api-03)
- [ORG-01](tasks-P2.md#org-01)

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

- `docs/acceptance/gate-02.md`
- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/mission_plan_model.py`
- `apps/web/src/assistantThreadDrafts.ts`
- `scripts/smoke_workspace_journeys_browser.py`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:docs/acceptance/gate-02.md`
- `milestone-evidence`
- `plan-catalog`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/agentic_company/mission_plan_model.py`
- `file:apps/web/src/assistantThreadDrafts.ts`
- `file:scripts/smoke_workspace_journeys_browser.py`

#### Implementation steps

- Run the release-brief journey with native Researcher/Writer, two synthetic source revisions, finite work policy and real document artifact.
- Request changes, produce a new revision and decide on its exact hash; inspect old review history.
- Exercise duplicate request, worker interruption, revoked source/grant and unknown provider continuation; verify budgets and receipts.
- Record actual model identity and costs separately from deterministic mechanics/Workbench fixtures.

#### Acceptance criteria

- All P2 cards and GATE-01 have accepted evidence.
- Output exists as immutable authorized bytes and can be opened from work.
- Exact review cannot accidentally accept a newer revision.
- Restart does not duplicate sends/effects or release unknown reservations.

#### Failure cases

- Fake provider result used as live evidence.
- Review only changes a UI badge.
- Model completion mistaken for accepted work.
- Private source leaked through context/replay.
- Unknown outcome blindly retried.

#### Required validation gates

- plan
- api-unit
- api-scope
- postgres
- docker
- web
- browser
- live-model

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

- docs/plan/ROADMAP.md:GATE-02 milestone result
- docs/plan/VALIDATION.md required evidence categories
- All explicit P2 predecessor cards and prior gate records

## RUN-01

### Expose a versioned native run event projection

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Present existing model-call, task and delivery evidence as one versioned read projection without replacing canonical states.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)

#### Read paths

- `apps/api/agentic_company/run_events.py`
- `apps/api/agentic_company/run_inspection.py`
- `apps/api/agentic_company/model_run_calls.py`
- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/task_delivery_worker.py`

#### Existing write paths

- `apps/api/agentic_company/run_events.py`
- `apps/api/agentic_company/run_inspection.py`

#### Proposed new paths

- `apps/api/agentic_company/native_run_projection.py` (proposed)
- `apps/api/tests/test_native_run_projection.py` (proposed)

#### Exclusive lock keys

- `file:apps/api/agentic_company/native_run_projection.py`
- `file:apps/api/agentic_company/run_events.py`
- `file:apps/api/agentic_company/run_inspection.py`
- `file:apps/api/tests/test_native_run_projection.py`
- `run-event-contract`
- `run-inspection`

#### Implementation steps

- Trace and document existing event/read routes before adding a field; retain old response fields.
- Implement a versioned projection with stable event identity and links to provider calls, task transitions and output/QA receipts.
- Expose concise semantic waiting and failure reasons; exclude prompts, secrets and hidden reasoning.
- Add projection tests for old records, missing optional links and stable event ordering.

#### Acceptance criteria

- Legacy inspection responses retain their supported fields and behavior.
- One existing native chat/task fixture renders ordered events from authoritative rows without fabricating completion.
- The same read repeated returns stable event IDs and redacts inaccessible linked content.

#### Failure cases

- Cross-workspace linked IDs.
- Unknown model result displayed as success.
- Missing old event sequence or removed linked artifact.
- Private content leaked into a general operations projection.

#### Required validation gates

- api-unit
- api-scope
- docs

#### Out of scope

- No runtime rewrite.
- No new event broker or websocket infrastructure.
- No new completion authority.

#### Expected completion evidence

- Recorded acceptance demonstration: Legacy inspection responses retain their supported fields and behavior.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Version compatibility
- Scope checks
- Model/task/effect state separation

#### Source evidence pointers

- model_run_calls.py:call_evidence
- model_runs.py:record_run_state call sites
- mission_tasks.py:event/move
- task_delivery_worker.py:process_one

## RUN-02

### Pin one reviewed native work policy to execution admission

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Authorize a finite work envelope once and reuse it for permitted continuations without repeated approvals.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-01](tasks-P2.md#run-01)
- [TOOL-01](tasks-P2.md#tool-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/model_runs.py`
- `apps/api/agentic_company/chat_run_preparation.py`
- `apps/api/agentic_company/model_budgets.py`
- `apps/api/agentic_company/project_execution_api.py`

#### Existing write paths

- `apps/api/agentic_company/chat_run_preparation.py`
- `apps/api/agentic_company/model_runs.py`
- `apps/api/agentic_company/db.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/agentic_company/chat_admission.py`
- `apps/api/agentic_company/conversation_start.py`
- `apps/api/agentic_company/conversation_turns.py`
- `apps/api/agentic_company/native_run_projection.py`

#### Proposed new paths

- `apps/api/agentic_company/native_work_policy.py` (proposed)
- `apps/api/tests/test_native_work_policy.py` (proposed)
- `apps/api/migrations/versions/0104_native_work_policy.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/chat_run_preparation.py`
- `file:apps/api/agentic_company/model_runs.py`
- `file:apps/api/agentic_company/native_work_policy.py`
- `file:apps/api/tests/test_native_work_policy.py`
- `model-accounting`
- `model-admission-contract`
- `native-policy-schema`
- `file:apps/api/agentic_company/db.py`
- `file:apps/api/agentic_company/db_role_policy.py`
- `file:apps/api/agentic_company/chat_admission.py`
- `file:apps/api/agentic_company/conversation_start.py`
- `file:apps/api/agentic_company/conversation_turns.py`
- `file:apps/api/agentic_company/native_run_projection.py`
- `file:apps/api/migrations/versions/0104_native_work_policy.py`

#### Implementation steps

- Freeze work-policy fields and existing route integration in C3/C6; allocate any additive migration through the schema owner.
- Pin scope, capability manifest, maximum calls/time/spend and policy version during admission.
- Require fresh concrete review only for changed scope, added capability or increased limits.
- Revalidate the policy and current underlying authority before dispatch; preserve unknown reservations.

#### Acceptance criteria

- An approved finite read policy admits subsequent permitted steps without another identical confirmation.
- A new target or larger cost cap is returned as a review-needed change.
- Existing explicit chat admission still works.

#### Failure cases

- Revoked Project during queued admission.
- Concurrent policy change.
- Delegated run requesting broader rights.
- Budget increase hidden inside a continuation.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No default unrestricted autonomy.
- No changes to protected external-effect approval.
- No automatic role escalation.

#### Expected completion evidence

- Recorded acceptance demonstration: An approved finite read policy admits subsequent permitted steps without another identical confirmation.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Policy versus authority
- Version binding
- No repeated-confirmation regression

#### Source evidence pointers

- chat_run_preparation.py
- model_runs.py:prepare_priced_model_run/claim_model_dispatch
- model_budgets.py:reserve_model_budget

## TOOL-01

### Resolve a bounded set of native grants for one run

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Allow a run to receive several explicit read capabilities while retaining each grant's current restrictions.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/tool_registry.py`
- `apps/api/agentic_company/tool_grants.py`
- `apps/api/agentic_company/chat_tool_grant.py`
- `apps/api/agentic_company/tool_invocation.py`
- `apps/api/agentic_company/project_scope.py`

#### Existing write paths

- `apps/api/agentic_company/tool_grants.py`
- `apps/api/agentic_company/chat_tool_grant.py`
- `apps/api/agentic_company/tool_registry.py`
- `apps/api/agentic_company/tool_invocation.py`

#### Proposed new paths

- `apps/api/agentic_company/run_capabilities.py` (proposed)
- `apps/api/tests/test_run_capabilities.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/chat_tool_grant.py`
- `file:apps/api/agentic_company/run_capabilities.py`
- `file:apps/api/agentic_company/tool_grants.py`
- `file:apps/api/agentic_company/tool_registry.py`
- `file:apps/api/tests/test_run_capabilities.py`
- `model-admission-contract`
- `tool-grant-contract`
- `tool-registry`
- `file:apps/api/agentic_company/tool_invocation.py`

#### Implementation steps

- Read current grant storage and admission; freeze an additive bundle manifest in C6 before any migration.
- Resolve grant selection server-side by exact tool and scope; pin grant IDs and revisions/expiry.
- Reject ambiguous authority and attempts to enlarge one grant through the bundle.
- Add tests using real current grant fixtures; preserve single-grant compatibility.

#### Acceptance criteria

- Single-grant requests behave unchanged.
- Two authorized native read tools produce a deterministic capability manifest.
- Bundle membership never bypasses the Agent's Knowledge policy or Project scope.

#### Failure cases

- Model-supplied unapproved grant ID.
- Expired/revoked grant in bundle.
- Two grants ambiguously matching a target.
- Grant from another workspace or Project.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No write tools.
- No remote MCP invocation.
- No blanket wildcard permissions.

#### Expected completion evidence

- Recorded acceptance demonstration: Single-grant requests behave unchanged.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Authorization intersection
- Schema compatibility
- Atomic admission

#### Source evidence pointers

- tool_registry.py:ToolSpec/READ_TOOL_INPUTS
- tool_invocation.py:invoke_workspace_read
- test_agent_knowledge_policy.py:test_workspace_tool_grant_cannot_override_saved_knowledge_policy

## UX-08

### Recompose native Assistant conversation surface

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Make the current native thread, intended recipient and structured proposal readable; retain existing native Assistant APIs and recovery.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-07](tasks-P1.md#ux-07)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/ConversationsPanel.tsx`
- `apps/web/src/AssistantFlow.tsx`
- `apps/web/src/AssistantContext.tsx`
- `apps/web/src/AssistantActivityPanel.tsx`
- `apps/web/src/AssistantDesk.css`
- `docs/design/REDESIGN.md`
- `apps/web/src/ConversationsPanel.css`
- `apps/web/src/AssistantActivityPanel.css`

#### Existing write paths

- `apps/web/src/ConversationsPanel.tsx`
- `apps/web/src/AssistantFlow.tsx`
- `apps/web/src/AssistantContext.tsx`
- `apps/web/src/AssistantActivityPanel.tsx`
- `apps/web/src/AssistantDesk.css`
- `apps/web/src/ConversationsPanel.css`
- `apps/web/src/AssistantActivityPanel.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/AssistantActivityPanel.css`
- `file:apps/web/src/AssistantActivityPanel.tsx`
- `file:apps/web/src/AssistantContext.tsx`
- `file:apps/web/src/AssistantDesk.css`
- `file:apps/web/src/AssistantFlow.tsx`
- `file:apps/web/src/ConversationsPanel.css`
- `file:apps/web/src/ConversationsPanel.tsx`
- `web-assistant`

#### Implementation steps

- Give thread and composer the main canvas and responsive secondary history/context panels.
- Distinguish Workspace Assistant, specialist conversation and Private notes.
- Show each typed proposal and exact supported next action without pretending arbitrary edits are accepted by hash-bound endpoints.

#### Acceptance criteria

- First Assistant request reaches a saved private thread without an unnecessary title form.
- A saved request, model response and created work record are visibly different results.
- Long answer/sources and mobile composer remain usable without trapped scroll.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- No agent binding
- Response completed but unavailable
- Proposal superseded
- History partially loaded

#### Required validation gates

- web
- browser

#### Out of scope

- External runtime adapter
- Fictional streaming activity
- Unsafe generic action executor

#### Expected completion evidence

- Normal path: /workspaces/{wid}/assistant -> submitted request -> /workspaces/{wid}/assistant/{cid}; direct specialist uses /conversations/new/{aid}.
- overview-agent-chat-history
- private-conversation-url
- chat-consent-and-unknown
- Populated laptop/mobile screenshot
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Conversation readability
- Correct action semantics
- Controller regression

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/ConversationsPanel.tsx
- Audited source entry point: apps/web/src/AssistantFlow.tsx

## UX-10

### Explain native run progress and recovery

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Expose recorded native run events, supported control and honest unknown-outcome recovery. New resume/control abilities depend on the RUN native contract owner.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-08](tasks-P2.md#ux-08)
- [UX-09](tasks-P1.md#ux-09)
- [RUN-01](tasks-P2.md#run-01)
- [RUN-05](tasks-P2.md#run-05)
- [RUN-06](tasks-P2.md#run-06)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/ConversationsPanel.tsx`
- `apps/web/src/AssistantActivityPanel.tsx`
- `apps/web/src/conversationTurnStatus.ts`
- `apps/web/src/UnknownModelRuns.tsx`
- `apps/web/src/SessionRecovery.tsx`
- `apps/web/src/api.ts`
- `docs/design/REDESIGN.md`

#### Existing write paths

- `apps/web/src/ConversationsPanel.tsx`
- `apps/web/src/AssistantActivityPanel.tsx`
- `apps/web/src/conversationTurnStatus.ts`
- `apps/web/src/UnknownModelRuns.tsx`

#### Proposed new paths

- `apps/web/src/RunInspectionPanel.tsx` (proposed)
- `apps/web/src/RunInspectionPanel.css` (proposed)

#### Exclusive lock keys

- `file:apps/web/src/AssistantActivityPanel.tsx`
- `file:apps/web/src/ConversationsPanel.tsx`
- `file:apps/web/src/RunInspectionPanel.css`
- `file:apps/web/src/RunInspectionPanel.tsx`
- `file:apps/web/src/UnknownModelRuns.tsx`
- `file:apps/web/src/conversationTurnStatus.ts`
- `run-inspector`
- `web-assistant`
- `web-settings`

#### Implementation steps

- Extract run detail presentation without altering run controller semantics.
- Lead with short current recorded state and supported next action; disclose tool evidence/reservation/history.
- Show cancellation or reconciliation only when the server exposes the corresponding permission and version.

#### Acceptance criteria

- Queued, running, response complete and unknown remain distinct.
- Reconnection resumes reads and never repeats a tool effect.
- Canceled request does not imply an already-sent provider call was unsent.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Lost connection after dispatch
- Unknown charge/outcome
- Cancel racing completion
- Incomplete event history

#### Required validation gates

- web
- browser
- api-unit

#### Out of scope

- Client-side runtime orchestration
- Automatic side-effect retry
- Invented progress percentages

#### Expected completion evidence

- Normal path: /workspaces/{wid}/assistant/{cid} -> recorded run details -> supported cancel or Operations reconciliation -> thread.
- Run event state screenshots
- Unknown outcome recovery fixture
- Control-version API test link
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Unknown state honesty
- Supported control only
- Native state ownership

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/ConversationsPanel.tsx
- Audited source entry point: apps/web/src/AssistantActivityPanel.tsx

## UX-11

### Simplify Work filters and preserve shared list-board state

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Present Work as a compact useful queue with All/My/Needs attention views and progressive filters.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-03](tasks-P1.md#ux-03)
- [UX-06](tasks-P1.md#ux-06)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/WorkInbox.tsx`
- `apps/web/src/WorkInbox.css`
- `apps/web/src/workBoard.ts`
- `apps/web/src/workspaceNavigation.ts`
- `apps/web/src/api.ts`
- `docs/design/REDESIGN.md`

#### Existing write paths

- `apps/web/src/WorkInbox.tsx`
- `apps/web/src/WorkInbox.css`
- `apps/web/src/workspaceNavigation.ts`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/WorkInbox.css`
- `file:apps/web/src/WorkInbox.tsx`
- `file:apps/web/src/workspaceNavigation.ts`
- `web-shell`
- `web-work`

#### Implementation steps

- Recompose toolbar into query, quick views, selected chips and labelled Filters.
- Keep entity destinations distinct from saved views.
- Use the same server-filtered paginated collection for List and Board and retain shared status helpers.

#### Acceptance criteria

- Filtered empty state preserves query and can clear it.
- Loading more rows retains the current collection and selection.
- QA/owner/plan precedence matches current workBoard helper tests; board overflow is contained.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Project choices fail to load
- Unknown future state
- No search results
- Next page fails
- Permission changes

#### Required validation gates

- web
- browser

#### Out of scope

- Drag-to-change state without contract
- Specific agent filter before API extension
- Workspace totals from partial list

#### Expected completion evidence

- Normal path: /workspaces/{wid}/tasks -> apply query/filters -> next page -> Board -> same records in List.
- Work API filter tests
- List/Board equal-record comparison
- Long queue at 1366x768 and 320px
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Status correctness
- Filter clarity
- Pagination

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/WorkInbox.tsx
- Audited source entry point: apps/web/src/WorkInbox.css

## UX-12

### Improve task inspector and return context

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Open readable route-based task inspection while preserving current WorkPosition return behavior.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-11](tasks-P2.md#ux-11)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/WorkInbox.tsx`
- `apps/web/src/ManualTasks.tsx`
- `apps/web/src/ManualTaskProgress.tsx`
- `apps/web/src/ui/EntityInspector.tsx`
- `apps/web/src/WorkspaceView.tsx`
- `apps/web/src/routes.ts`
- `docs/design/REDESIGN.md`
- `apps/web/src/ManualTasks.css`
- `apps/web/src/ui/EntityInspector.css`
- `apps/web/src/WorkInbox.css`

#### Existing write paths

- `apps/web/src/WorkInbox.tsx`
- `apps/web/src/ManualTasks.tsx`
- `apps/web/src/ManualTaskProgress.tsx`
- `apps/web/src/ui/EntityInspector.tsx`
- `apps/web/src/WorkspaceView.tsx`
- `apps/web/src/ManualTasks.css`
- `apps/web/src/ui/EntityInspector.css`
- `apps/web/src/WorkInbox.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/ManualTaskProgress.tsx`
- `file:apps/web/src/ManualTasks.css`
- `file:apps/web/src/ManualTasks.tsx`
- `file:apps/web/src/WorkInbox.css`
- `file:apps/web/src/WorkInbox.tsx`
- `file:apps/web/src/WorkspaceView.tsx`
- `file:apps/web/src/ui/EntityInspector.css`
- `file:apps/web/src/ui/EntityInspector.tsx`
- `web-shell`
- `web-work`

#### Implementation steps

- Use a short inspector only where main/detail widths remain readable.
- Lead with title, owner, exact state and expected result; link substantial evidence to full detail.
- Restore previous page/filter/row/scroll/focus after closing or browser Back.

#### Acceptance criteria

- Second-page task can be opened and return restores the same queue context.
- Direct URL identifies exact task and missing ID does not auto-select another.
- Escape closes appropriate inspector and protects unsaved edits.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Task deleted or inaccessible
- Filter changed while detail open
- Failed save
- Narrow viewport

#### Required validation gates

- web
- browser

#### Out of scope

- New route hierarchy
- Auto-select replacement task
- Dropping current return-state cache

#### Expected completion evidence

- Normal path: /workspaces/{wid}/tasks -> /workspaces/{wid}/tasks/{tid} -> browser Back to same selected row; mission task uses /missions/{mid}/tasks/{tid}.
- Back/Escape keyboard trace
- Direct-link test
- Row/scroll restoration recording
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Focus and history
- Identity accuracy
- Detail readability

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/WorkInbox.tsx
- Audited source entry point: apps/web/src/ManualTasks.tsx

## UX-14

### Recompose Mission around outcome and actual evidence

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | standard |

**Objective:** Build the production Mission working surface using current plan, task, report, execution and evidence records.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-09](tasks-P1.md#ux-09)
- [UX-12](tasks-P2.md#ux-12)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C8](CONTRACTS.md) (section C8)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/MissionsPanel.tsx`
- `apps/web/src/MissionTaskBoard.tsx`
- `apps/web/src/PlanQuestions.tsx`
- `apps/web/src/PlanRevisionHistory.tsx`
- `apps/web/src/TaskWorkReports.tsx`
- `apps/web/src/ResponseEvidence.tsx`
- `apps/web/src/missionStatus.ts`
- `docs/design/REDESIGN.md`
- `apps/web/src/MissionsPanel.css`
- `apps/web/src/MissionTaskBoard.css`

#### Existing write paths

- `apps/web/src/MissionsPanel.tsx`
- `apps/web/src/MissionTaskBoard.tsx`
- `apps/web/src/TaskWorkReports.tsx`
- `apps/web/src/MissionsPanel.css`
- `apps/web/src/MissionTaskBoard.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/MissionTaskBoard.css`
- `file:apps/web/src/MissionTaskBoard.tsx`
- `file:apps/web/src/MissionsPanel.css`
- `file:apps/web/src/MissionsPanel.tsx`
- `file:apps/web/src/TaskWorkReports.tsx`
- `web-mission`

#### Implementation steps

- Add outcome/owner/current state/next action hierarchy and Overview/Tasks/Evidence presentation.
- Lead with current plan before work, blocker when blocked and real evidence when reviewing.
- Keep clarification, prior-plan revision and exact approval reachable with scoped return context.

#### Acceptance criteria

- Failed revision shows previous plan explicitly and cannot approve a stale hash.
- Current task owner and independent QA remain clear.
- Linked task opens and returns to the same Mission context on laptop/mobile.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- No current deliverable
- Previous plan during failed revision
- Open clarification
- Missing owner capability
- Execution failed

#### Required validation gates

- web
- browser

#### Out of scope

- Invented release brief
- Generic completed badge
- Removing bounded review semantics

#### Expected completion evidence

- Normal path: /workspaces/{wid}/missions -> /missions/{mid} -> /missions/{mid}/tasks/{tid} -> same Mission.
- Plan/blocked/review screenshot set
- Plan clarification case
- Exact plan-hash mutation test
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Outcome hierarchy
- Plan version truth
- Task and QA separation

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/MissionsPanel.tsx
- Audited source entry point: apps/web/src/MissionTaskBoard.tsx

## UX-15

### Render real immutable deliverables as primary review surface

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | senior-review |

**Objective:** Consume native immutable delivery projection owned by DEL/C4. Existing code/report artifacts can render first; generic documents require real persisted native output records, never prototype data.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-14](tasks-P2.md#ux-14)
- [DEL-01](tasks-P2.md#del-01)
- [DEL-02](tasks-P2.md#del-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C4](CONTRACTS.md) (section C4)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/MissionsPanel.tsx`
- `apps/web/src/TaskWorkReports.tsx`
- `apps/web/src/ResponseEvidence.tsx`
- `apps/web/src/ui/SafeMarkdown.tsx`
- `apps/web/src/api.ts`
- `docs/design/REDESIGN.md`

#### Existing write paths

- `apps/web/src/MissionsPanel.tsx`
- `apps/web/src/TaskWorkReports.tsx`
- `apps/web/src/api.ts`
- `apps/web/src/MissionDocuments.tsx`
- `apps/web/src/MissionTaskBoard.tsx`

#### Proposed new paths

- `apps/web/src/MissionDeliverables.tsx` (proposed)
- `apps/web/src/ui/ArtifactPreview.tsx` (proposed)
- `apps/web/src/ui/ArtifactPreview.css` (proposed)

#### Exclusive lock keys

- `api-client`
- `artifact-viewer`
- `delivery-contract`
- `file:apps/web/src/MissionDeliverables.tsx`
- `file:apps/web/src/MissionsPanel.tsx`
- `file:apps/web/src/TaskWorkReports.tsx`
- `file:apps/web/src/api.ts`
- `file:apps/web/src/ui/ArtifactPreview.css`
- `file:apps/web/src/ui/ArtifactPreview.tsx`
- `web-mission`
- `file:apps/web/src/MissionDocuments.tsx`
- `file:apps/web/src/MissionTaskBoard.tsx`

#### Implementation steps

- Bind each preview to authorized artifact ID, revision/hash, kind, creator role and source references.
- Render supported document/code/table/image/file types safely with honest unavailable-preview fallback.
- Expose exact review destination and permitted download without substituting latest bytes for pinned revision.

#### Acceptance criteria

- Two output revisions remain distinguishable and reproducible.
- Revoked output/source cannot leak through cached preview.
- No deliverable shows real plan/blocker; authored HTML is safe text.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Unsupported media type
- Digest mismatch
- Revoked source
- Superseded revision
- Download failure
- Forbidden artifact

#### Required validation gates

- web
- browser
- api-unit
- api-scope

#### Out of scope

- Rich-text editor
- Unpersisted mock deliverables
- Universal approval endpoint

#### Expected completion evidence

- Normal path: open an actual Mission from Work -> selected deliverable revision -> exact source/review -> return to same output.
- Native delivery response fixture
- Preview/download authorization cases
- Pinned-revision review recording
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Actual output identity
- Safe rendering
- Source provenance

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/MissionsPanel.tsx
- Audited source entry point: apps/web/src/TaskWorkReports.tsx

## UX-16

### Build precise Inbox review workbench

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P0 | M | senior-review |

**Objective:** Place exact target/evidence/consequence beside each authorized decision and return coherently to the same queue.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-14](tasks-P2.md#ux-14)
- [UX-15](tasks-P2.md#ux-15)
- [API-03](tasks-P2.md#api-03)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/ReviewInbox.tsx`
- `apps/web/src/ReviewInbox.css`
- `apps/web/src/reviewLinks.ts`
- `apps/web/src/ReviewRevision.tsx`
- `apps/web/src/MissionTaskBoard.tsx`
- `apps/web/src/TaskFunctionalQAPanel.tsx`
- `docs/design/REDESIGN.md`
- `apps/web/src/MissionTaskBoard.css`

#### Existing write paths

- `apps/web/src/ReviewInbox.tsx`
- `apps/web/src/ReviewInbox.css`
- `apps/web/src/ReviewRevision.tsx`
- `apps/web/src/MissionTaskBoard.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/MissionTaskBoard.css`
- `file:apps/web/src/ReviewInbox.css`
- `file:apps/web/src/ReviewInbox.tsx`
- `file:apps/web/src/ReviewRevision.tsx`
- `web-mission`
- `web-review`

#### Implementation steps

- Show review kind, target, revision, reason and scoped consequences.
- Reuse effect-specific decision components and APIs instead of creating generic Approve.
- Refresh queue/count after authoritative success and retain feedback/selection on failure.

#### Acceptance criteria

- Stale 409 prevents old decision and offers refresh/compare.
- One pending action sends one write; feedback survives failure.
- Advice accepted never means QA or publication authorized.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- 403 after queue read
- Revision changed during review
- Duplicate click
- Page item removed
- Requested changes submit fails

#### Required validation gates

- web
- browser
- api-unit
- api-scope

#### Out of scope

- Collapsing review types
- Automatic next decision
- Optimistic success before server receipt

#### Expected completion evidence

- Normal path: /workspaces/{wid}/reviews -> reviewPath exact kind/target/version -> record authorized decision -> same queue context.
- task-review-conflict
- task-request-changes
- task-access-revoked
- execution-review
- patch-review
- review-queue-access
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Exact target binding
- Decision consequences
- Return queue coherence

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/ReviewInbox.tsx
- Audited source entry point: apps/web/src/ReviewInbox.css

## DEL-02

### Produce a native document draft as a durable output

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Complete the first useful native research/writing journey with an inspectable document, not only a chat answer.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [DEL-01](tasks-P2.md#del-01)
- [RUN-03](tasks-P2.md#run-03)
- [RUN-04](tasks-P2.md#run-04)
- [CTX-01](tasks-P2.md#ctx-01)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/model_run_results.py`
- `apps/api/agentic_company/grounded_response.py`
- `apps/api/agentic_company/task_work_reports.py`
- `apps/api/agentic_company/db.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/migrations/versions`
- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/authorized_routes.py`

#### Existing write paths

- `apps/api/agentic_company/model_run_results.py`
- `apps/api/agentic_company/task_work_reports.py`
- `apps/api/agentic_company/db.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/migrations/versions`
- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/mission_documents.py`
- `apps/web/src/MissionDocuments.tsx`
- `apps/web/src/api.ts`

#### Proposed new paths

- `apps/api/agentic_company/document_outputs.py` (proposed)
- `apps/api/tests/test_document_outputs.py` (proposed)

#### Exclusive lock keys

- `document-output-producer`
- `file:apps/api/agentic_company/document_outputs.py`
- `file:apps/api/agentic_company/model_run_results.py`
- `file:apps/api/agentic_company/task_work_reports.py`
- `file:apps/api/tests/test_document_outputs.py`
- `model-accounting`
- `output-reference-contract`
- `db-schema`
- `file:apps/api/agentic_company/db.py`
- `file:apps/api/agentic_company/db_role_policy.py`
- `file:apps/api/migrations/versions`
- `auth-route-registry`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/managed_artifacts.py`
- `web-mission`
- `api-client`
- `file:apps/api/agentic_company/mission_documents.py`
- `file:apps/web/src/MissionDocuments.tsx`
- `file:apps/web/src/api.ts`

#### Implementation steps

- Use DEL-01 output references and current storage for one bounded text/Markdown draft type.
- Bind draft to producing run, exact sources and Task if present; retain all source citations.
- Make repeated completion idempotent; a revision creates a new immutable version.
- Expose draft/review-needed status through existing output projection.
- Allocate one additive Alembic revision only after the task starts on the then-current integration head, under the exclusive db-schema lock. Preserve historical migrations; update restricted-role table grants and test empty install, populated upgrade and exact-revision visibility.
- Register delivery/revision reads explicitly and add a document-backed artifact authorization hook to the existing direct-content route. Recheck producing source and document scope on every read; preserve ordinary uploaded artifact semantics.

#### Acceptance criteria

- A scoped native research run stores a readable/downloadable draft with source and producer links.
- Revision does not mutate an already reviewed version.
- Production path uses real model output; deterministic fake is test injection only.
- Revoked source or document scope denies the direct backing-artifact content route as well as delivery detail; unrelated uploaded artifacts retain existing access behavior.

#### Failure cases

- Oversized or invalid text output.
- Provider unknown outcome.
- Repeated completion with changed content.
- Malicious HTML/script in Markdown preview.
- Source revoked before finalization.
- Direct artifact content bypasses revoked document or producing-source access.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No rich document editing.
- No publication/email send.
- No auto acceptance of model claims.

#### Expected completion evidence

- Recorded acceptance demonstration: A scoped native research run stores a readable/downloadable draft with source and producer links.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Immutable outputs
- Grounding
- Idempotency

#### Source evidence pointers

- model_run_results.py:finalize_conversation_run
- grounded_response.py
- managed_artifacts.py limits/verified_content

## DEL-03

### Separate dependency satisfaction by evidence type

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Reuse the mission DAG while preventing advice review from being mistaken for executed or tested work.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [DEL-01](tasks-P2.md#del-01)
- [RUN-02](tasks-P2.md#run-02)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)
- [C8](CONTRACTS.md) (section C8)

#### Read paths

- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/task_qa_gate.py`
- `apps/api/agentic_company/task_work_reports.py`
- `apps/api/agentic_company/task_work_status.py`

#### Existing write paths

- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/task_work_status.py`
- `apps/api/tests/test_mission_tasks.py`
- `apps/api/agentic_company/mission_documents.py`

#### Proposed new paths

- `apps/api/agentic_company/task_evidence_policy.py` (proposed)
- `apps/api/tests/test_task_evidence_policy.py` (proposed)

#### Exclusive lock keys

- `file:apps/api/agentic_company/mission_tasks.py`
- `file:apps/api/agentic_company/task_evidence_policy.py`
- `file:apps/api/agentic_company/task_work_status.py`
- `file:apps/api/tests/test_mission_tasks.py`
- `file:apps/api/tests/test_task_evidence_policy.py`
- `task-evidence-contract`
- `task-readiness-contract`
- `document-review-contract`
- `file:apps/api/agentic_company/mission_documents.py`

#### Implementation steps

- Freeze evidence kinds and their satisfaction predicates in C4/C8.
- Keep the existing advisory predicate and introduce a separate reviewed-document predicate using DEL-01.
- Reference current functional-QA proof through its trusted gate instead of testing generic status strings.
- Return exact blockers for each unsatisfied prerequisite.

#### Acceptance criteria

- Existing advisory dependency behavior remains unchanged.
- A reviewed document can satisfy only the declared document dependency.
- A model response or static QA result alone cannot satisfy a functional-code dependency.

#### Failure cases

- Source/evidence hash changed after review.
- Rejected output.
- Unknown model state.
- Functional QA tied to another revision.
- Cross-project prerequisite.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No automatic QA approval.
- No automatic release readiness.
- No replacement of the task DAG.

#### Expected completion evidence

- Recorded acceptance demonstration: Existing advisory dependency behavior remains unchanged.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Semantic completion
- Exact evidence identity
- Backward compatibility

#### Source evidence pointers

- mission_tasks.py:pending_dependencies/advisory_proof
- task_qa_gate.py:verify_task_qa_receipt
- test_mission_tasks.py:test_review_refuses_changed_collaboration_evidence

## DEL-04

### Dispatch ready native tasks under an approved mission policy

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Advance ready permitted work automatically while preserving bounded concurrency, ownership and exact-plan authority.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [DEL-03](tasks-P2.md#del-03)
- [RUN-02](tasks-P2.md#run-02)
- [RUN-05](tasks-P2.md#run-05)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C8](CONTRACTS.md) (section C8)

#### Read paths

- `apps/api/agentic_company/task_dispatcher.py`
- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/mission_coordination.py`
- `apps/api/agentic_company/mission_task_worker.py`

#### Existing write paths

- `apps/api/agentic_company/task_dispatcher.py`
- `apps/api/agentic_company/mission_task_worker.py`
- `apps/api/tests/test_task_dispatcher.py`

- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/db_role_policy.py`
- `scripts/db_role_grants.sql`

#### Proposed new paths

- `apps/api/agentic_company/mission_execution_policy.py` (proposed)
- `apps/api/tests/test_mission_scheduling.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/mission_execution_policy.py`
- `file:apps/api/agentic_company/mission_task_worker.py`
- `file:apps/api/agentic_company/task_dispatcher.py`
- `file:apps/api/tests/test_mission_scheduling.py`
- `file:apps/api/tests/test_task_dispatcher.py`
- `native-dispatch`
- `task-graph-locking`

- `file:apps/api/agentic_company/mission_tasks.py`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/db_role_policy.py`
- `file:scripts/db_role_grants.sql`

#### Implementation steps

- Integrate with existing explicit dispatch and exact approved-plan checks; do not create a parallel DAG.
- Choose ready tasks using C8 evidence predicates, existing capability routing and a low finite per-mission active cap.
- Persist unique dispatch intent before worker execution and check pause/revocation before claim.
- Add concurrent/restart tests with independent and dependent tasks.

#### Acceptance criteria

- Two independent permitted tasks can be dispatched within the configured cap.
- Dependent synthesis waits for current accepted inputs.
- Restart or duplicate scheduler call does not duplicate dispatch.

#### Failure cases

- Concurrent graph change.
- Plan hash changed.
- No capable enabled Agent.
- Budget exhausted.
- Mission paused while selecting work.
- Stale dependency proof.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No recursive unlimited spawning.
- No external runtime adapter.
- No broker or worker-pool rewrite.

#### Expected completion evidence

- Recorded acceptance demonstration: Two independent permitted tasks can be dispatched within the configured cap.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Atomic selection
- Fair bounded work
- Owner/plan integrity

#### Source evidence pointers

- task_dispatcher.py:process_one
- mission_tasks.py:lock_task_graph/approved_mission
- test_task_dispatcher.py:test_dispatch_refuses_unapproved_stale_or_dependency_blocked_tasks

## DEL-05

### Return reviewed document outputs from native delegation

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Extend existing advisory return receipts to one additional concrete output kind without weakening parent/child ownership.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [DEL-02](tasks-P2.md#del-02)
- [DEL-03](tasks-P2.md#del-03)
- [API-03](tasks-P2.md#api-03)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C4](CONTRACTS.md) (section C4)
- [C8](CONTRACTS.md) (section C8)

#### Read paths

- `apps/api/agentic_company/task_interactions.py`
- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/collaboration_worker.py`

#### Existing write paths

- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/collaboration_worker.py`
- `apps/api/tests/test_task_interactions.py`
- `apps/api/agentic_company/task_interactions.py`
- `apps/api/agentic_company/mission_delivery_models.py`
- `apps/api/agentic_company/mission_documents.py`
- `apps/api/agentic_company/task_evidence_policy.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/agentic_company/migration_check.py`
- `scripts/db_role_grants.sql`
- `apps/api/migrations/versions`
- `apps/web/src/MissionTaskBoard.tsx`
- `apps/web/src/api.ts`

#### Proposed new paths

- `apps/api/agentic_company/task_document_returns.py` (proposed)
- `apps/api/migrations/versions/0139_task_document_returns.py` (proposed)

#### Exclusive lock keys

- `delegation-return-contract`
- `file:apps/api/agentic_company/collaboration_worker.py`
- `file:apps/api/agentic_company/mission_tasks.py`
- `file:apps/api/tests/test_task_interactions.py`
- `native-dispatch`
- `task-evidence-contract`
- `db-schema`
- `auth-route-registry`
- `document-review-contract`
- `api-client`
- `web-mission`
- `file:apps/api/agentic_company/task_interactions.py`
- `file:apps/api/agentic_company/mission_delivery_models.py`
- `file:apps/api/agentic_company/mission_documents.py`
- `file:apps/api/agentic_company/task_evidence_policy.py`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/db_role_policy.py`
- `file:apps/api/agentic_company/migration_check.py`
- `file:scripts/db_role_grants.sql`
- `file:apps/api/migrations/versions`
- `file:apps/web/src/MissionTaskBoard.tsx`
- `file:apps/web/src/api.ts`
- `file:apps/api/agentic_company/task_document_returns.py`
- `file:apps/api/migrations/versions/0139_task_document_returns.py`

#### Implementation steps

- Preserve existing delegation depth, owner and accepted-recipient boundaries.
- Add a versioned receipt variant for an exact reviewed document output.
- Validate current child Task/output/review and source visibility at parent continuation.
- Keep existing advisory receipts readable.

#### Acceptance criteria

- A delegated writer returns a reviewed immutable document reference usable by its parent.
- Parent cannot complete while required accepted child work is outstanding.
- Three-hop bound and explicit handoff behavior remain intact.

#### Failure cases

- Tampered output hash.
- Child revised after acceptance.
- Parent/child Project mismatch.
- Revoked output visibility.
- Missing accepted recipient.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No delegation of production deployment.
- No arbitrary executable child proof.
- No additional delegation depth.

#### Expected completion evidence

- Recorded acceptance demonstration: A delegated writer returns a reviewed immutable document reference usable by its parent.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Receipt versioning
- Parent proof validity
- Authority inheritance

#### Source evidence pointers

- mission_tasks.py:verified_delegation_return/outstanding_delegated_children
- collaboration_worker.py:checked_parent_return
- test_task_interactions.py:test_parent_consultation_uses_only_a_verified_child_return

## DEL-06

### Close the native software delivery path with truthful QA status

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Join existing task delivery and functional-QA evidence into a complete reviewable delivery projection.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [DEL-01](tasks-P2.md#del-01)
- [DEL-03](tasks-P2.md#del-03)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)
- [C5](CONTRACTS.md) (section C5)

#### Read paths

- `apps/api/agentic_company/task_delivery_worker.py`
- `apps/api/agentic_company/task_qa_flow.py`
- `apps/api/agentic_company/task_qa_bridge.py`
- `apps/api/agentic_company/task_qa_gate.py`
- `scripts/functional_qa_sandbox.py`

#### Existing write paths

- `apps/api/agentic_company/task_qa_bridge.py`
- `apps/api/agentic_company/task_delivery_worker.py`
- `apps/api/agentic_company/task_work_status.py`
- `apps/api/tests/test_task_delivery.py`

#### Proposed new paths

- `apps/api/tests/test_native_delivery_projection.py` (proposed)

#### Exclusive lock keys

- `file:apps/api/agentic_company/task_delivery_worker.py`
- `file:apps/api/agentic_company/task_qa_bridge.py`
- `file:apps/api/agentic_company/task_work_status.py`
- `file:apps/api/tests/test_native_delivery_projection.py`
- `file:apps/api/tests/test_task_delivery.py`
- `functional-qa-projection`
- `task-delivery-state`

#### Implementation steps

- Trace existing queue/runner/receipt/review wiring and fix only the verified missing projection or transition.
- Expose output artifact, tested revision, selected test manifest, trusted QA receipt and independent review together.
- Preserve byte integrity, static QA, functional QA and release readiness as separate fields.
- Add fixture acceptance from approved patch to reviewed functional evidence; Docker runner gate remains explicit.

#### Acceptance criteria

- One exact approved edit can be followed through its existing QA lifecycle in a coherent read projection.
- Missing runner or tests gives an actionable state.
- Passing selected tests does not imply deployed or release-ready.

#### Failure cases

- Receipt signed for another artifact/test manifest.
- Lease expired before receipt submission.
- No tests collected.
- Static QA only.
- Patch changes after reviewed QA.

#### Required validation gates

- api-unit
- api-scope
- postgres
- docker

#### Out of scope

- No automatic production deployment.
- No generic shell executor.
- No fake QA status from model text.

#### Expected completion evidence

- Recorded acceptance demonstration: One exact approved edit can be followed through its existing QA lifecycle in a coherent read projection.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Exact revision evidence
- Trusted-runner boundary
- Truthful completion

#### Source evidence pointers

- task_delivery_worker.py:process_one
- task_qa_flow.py:submit_task_qa_receipt/review_task_qa
- task_qa_gate.py:verify_task_qa_receipt
- test_task_delivery.py:test_human_approved_agent_patch_flows_into_static_qa_but_no_done

## ORG-01

### Offer native role presets through existing team templates

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Make Researcher, Writer and Reviewer setup understandable using native configurable Agent profiles and current templates.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [API-01](tasks-P1.md#api-01)
- [RUN-07](tasks-P2.md#run-07)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C5](CONTRACTS.md) (section C5)
- [C6](CONTRACTS.md) (section C6)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/organization_templates.py`
- `apps/api/agentic_company/organization.py`
- `apps/api/agentic_company/runtime_prompt_skills.py`
- `apps/api/agentic_company/agent_model_bindings.py`
- `apps/api/tests/test_organization.py`
- `apps/api/tests/test_team_template_origin.py`

#### Existing write paths

- `apps/api/agentic_company/organization_templates.py`
- `apps/api/agentic_company/organization.py`
- `apps/api/tests/test_organization.py`

#### Proposed new paths

- `apps/api/tests/test_native_role_presets.py` (proposed)

#### Exclusive lock keys

- `file:apps/api/agentic_company/organization.py`
- `file:apps/api/agentic_company/organization_templates.py`
- `file:apps/api/tests/test_native_role_presets.py`
- `file:apps/api/tests/test_organization.py`
- `native-role-presets`
- `organization-template-contract`

#### Implementation steps

- Add versioned declarative presets with concise role goals, declared capabilities and suggested native guidance; reuse current template preview/apply/origin.
- Bind explicit configured model presets only through existing authorized settings; expose unmet readiness rather than silently using defaults.
- Keep grants and Skill activation separate from template metadata.
- Preserve idempotent application and user customizations during upgrades.

#### Acceptance criteria

- Two native specialist profiles can be prepared from a clear preset without installing another agent platform.
- Template preview accurately lists created configuration and outstanding setup.
- Disabled or unconfigured profile is never represented as executing.

#### Failure cases

- Template references missing/foreign Skill/model.
- Repeated apply duplicates profiles.
- Upgrade overwrites customized role.
- Preset metadata attempts to confer tool permission.

#### Required validation gates

- api-unit
- api-scope

#### Out of scope

- No hardwired external agent topology.
- No implicit provider calls.
- No global Skill activation by template.

#### Expected completion evidence

- Recorded acceptance demonstration: Two native specialist profiles can be prepared from a clear preset without installing another agent platform.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Native ownership
- Configuration versus authority
- Upgrade behavior

#### Source evidence pointers

- organization_templates.py declarative copyable configuration
- organization.py:apply_template
- team_template_upgrade.py existing controlled upgrade path

## RUN-03

### Extend the existing loop to sequential authorized read tools

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Reuse the current bounded loop so one native run can select among its admitted read capabilities.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-02](tasks-P2.md#run-02)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)

#### Read paths

- `apps/api/agentic_company/chat_dispatch.py`
- `apps/api/agentic_company/provider_results.py`
- `apps/api/agentic_company/model_tool_step.py`
- `apps/api/agentic_company/model_run_calls.py`

#### Existing write paths

- `apps/api/agentic_company/chat_dispatch.py`
- `apps/api/agentic_company/model_tool_step.py`
- `apps/api/agentic_company/provider_results.py`
- `apps/api/tests/test_chat_tool_dispatch.py`
- `apps/api/tests/test_model_tool_step.py`
- `apps/api/agentic_company/model_run_calls.py`
- `apps/api/agentic_company/tool_invocation.py`
- `apps/web/src/api.ts`
- `apps/web/src/ConversationsPanel.tsx`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/api/agentic_company/chat_dispatch.py`
- `file:apps/api/agentic_company/model_tool_step.py`
- `file:apps/api/agentic_company/provider_results.py`
- `file:apps/api/tests/test_chat_tool_dispatch.py`
- `file:apps/api/tests/test_model_tool_step.py`
- `native-dispatch`
- `provider-result-contract`
- `file:apps/api/agentic_company/model_run_calls.py`
- `file:apps/api/agentic_company/tool_invocation.py`
- `file:apps/web/src/api.ts`
- `file:apps/web/src/ConversationsPanel.tsx`

#### Implementation steps

- Use the TOOL-01 manifest to construct the model-visible tool set.
- Resolve each validated proposal to an exact server-selected grant; maintain sequential tool execution.
- Keep current maximum provider calls, per-call accounting, deadlines, repeat suppression and final tool-free answer.
- Extend existing continuation failure tests with two different native tools.

#### Acceptance criteria

- Two different native read tools contribute durable receipts to one answer.
- Total usage is accounted across every provider call.
- Legacy one-tool and no-tool runs pass unchanged.

#### Failure cases

- Repeated tool signature or call ID.
- Changed grant/source before continuation.
- Provider timeout after second call starts.
- Unknown tool name or incompatible schema.
- Context/result exceeds existing bound.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No parallel tool calls.
- No higher call bound by default.
- No writes or external agent runtime.

#### Expected completion evidence

- Recorded acceptance demonstration: Two different native read tools contribute durable receipts to one answer.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- No duplicate sends
- Per-call settlement
- Grant mapping

#### Source evidence pointers

- chat_dispatch.py:dispatch_reserved_chat_run
- model_run_calls.py:MAX_MODEL_CALLS=4
- test_chat_tool_dispatch.py:test_multiple_tool_steps_and_continuation_outcomes

## RUN-04

### Support typed final results and requests for missing input

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Let native execution return a validated final result or one actionable input request instead of interpreting free text as control.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-01](tasks-P2.md#run-01)
- [RUN-03](tasks-P2.md#run-03)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)

#### Read paths

- `apps/api/agentic_company/provider_results.py`
- `apps/api/agentic_company/conversation_turns.py`
- `apps/api/agentic_company/grounded_response.py`
- `apps/api/agentic_company/model_run_results.py`

#### Existing write paths

- `apps/api/agentic_company/provider_results.py`
- `apps/api/agentic_company/conversation_turns.py`
- `apps/api/agentic_company/model_run_results.py`

#### Proposed new paths

- `apps/api/agentic_company/native_decisions.py` (proposed)
- `apps/api/tests/test_native_decisions.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/conversation_turns.py`
- `file:apps/api/agentic_company/model_run_results.py`
- `file:apps/api/agentic_company/native_decisions.py`
- `file:apps/api/agentic_company/provider_results.py`
- `file:apps/api/tests/test_native_decisions.py`
- `model-accounting`
- `native-decision-contract`
- `native-dispatch`
- `provider-result-contract`

#### Implementation steps

- Freeze a minimal typed decision union under C3 without granting model text business-state authority.
- Persist input requests with originating task/context versions and a bounded answer schema.
- Return final output references only after confirming their existence and scope.
- Add tests for one clarifying input, invalid result and repeated-question limit.

#### Acceptance criteria

- One missing business input is represented as a resumable waiting reason.
- Final response cannot claim an artifact that has no recorded output.
- Plain chat response compatibility remains supported.

#### Failure cases

- Malformed decision JSON.
- Unknown artifact ID.
- Input answer targets a stale task version.
- Model claims tool success without receipt.
- Repeated question loop.

#### Required validation gates

- api-unit
- api-scope

#### Out of scope

- No protected action auto-approval.
- No UI layout work.
- No chain-of-thought persistence.

#### Expected completion evidence

- Recorded acceptance demonstration: One missing business input is represented as a resumable waiting reason.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Decision trust boundary
- Idempotent input acceptance
- Output authenticity

#### Source evidence pointers

- provider_results.py parsers
- grounded_response.py
- conversation_turns.py
- model_run_results.py:finalize_conversation_run

## RUN-05

### Fence new dispatch after pause or cancellation

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Extend existing queued cancellation into an honest work-level stop intent checked before each new step.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-02](tasks-P2.md#run-02)
- [RUN-04](tasks-P2.md#run-04)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)

#### Read paths

- `apps/api/agentic_company/model_runs.py`
- `apps/api/agentic_company/chat_model_worker.py`
- `apps/api/agentic_company/chat_dispatch.py`
- `apps/api/agentic_company/mission_executor.py`
- `apps/api/migrations/versions/0066_execution_control.py`

#### Existing write paths

- `apps/api/agentic_company/model_runs.py`
- `apps/api/agentic_company/chat_dispatch.py`
- `apps/api/agentic_company/chat_model_worker.py`

#### Proposed new paths

- `apps/api/tests/test_native_stop_boundaries.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/chat_dispatch.py`
- `file:apps/api/agentic_company/chat_model_worker.py`
- `file:apps/api/agentic_company/model_runs.py`
- `file:apps/api/tests/test_native_stop_boundaries.py`
- `model-accounting`
- `native-dispatch`
- `native-stop-state`

#### Implementation steps

- Trace current execution-control routes and reuse their supported cancellation semantics.
- Define pause versus cancel in C2; add a stop-intent check before every newly claimed provider/tool step.
- Keep in-flight or ambiguous operations visible without marking them unsent.
- Test cancellation/claim races using PostgreSQL where locking matters.

#### Acceptance criteria

- Paused work starts no new step after the stop fence is observed.
- Completed outputs remain readable.
- In-flight result is completed or unknown according to evidence, never falsely cancelled before send.

#### Failure cases

- Cancel wins/loses claim race.
- Worker restarts after provider send.
- Late result from a stale owner.
- Stop while a native read transaction completes.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No remote rollback promise.
- No resume in this PR.
- No external-effect retry changes.

#### Expected completion evidence

- Recorded acceptance demonstration: Paused work starts no new step after the stop fence is observed.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Race semantics
- Reservation integrity
- Truthful state reporting

#### Source evidence pointers

- model_runs.py:cancel_unstarted_model_run/mark_model_pre_send_failure
- chat_model_worker.py:recover_interrupted
- mission_executor.py:apply_claimed_edit

## RUN-06

### Resume only from a verified native boundary

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Create a fresh continuation intent after rechecking policy, inputs and receipts, without replaying unknown work.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-05](tasks-P2.md#run-05)
- [CTX-01](tasks-P2.md#ctx-01)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/model_runs.py`
- `apps/api/agentic_company/model_unknown_close.py`
- `apps/api/agentic_company/run_references.py`
- `apps/api/agentic_company/runtime_prompt_skills.py`

#### Existing write paths

- `apps/api/agentic_company/chat_run_preparation.py`
- `apps/api/agentic_company/conversation_turns.py`

#### Proposed new paths

- `apps/api/agentic_company/native_continuations.py` (proposed)
- `apps/api/tests/test_native_continuations.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/chat_run_preparation.py`
- `file:apps/api/agentic_company/conversation_turns.py`
- `file:apps/api/agentic_company/native_continuations.py`
- `file:apps/api/tests/test_native_continuations.py`
- `model-accounting`
- `model-admission-contract`
- `native-continuation-state`
- `native-dispatch`

#### Implementation steps

- Define resumable states and the exact durable boundary under C2/C3.
- Revalidate task version, policy, Agent/model, sources and known tool receipts before new admission.
- Generate a new idempotent continuation intent and link the previous boundary.
- Route ambiguous model/effect outcomes to current reconciliation; do not copy old send state into a runnable retry.

#### Acceptance criteria

- A paused run with unchanged authorized inputs continues with a new intent.
- A changed source/model/policy produces a clear re-review requirement.
- An unknown prior send cannot be resumed as an automatic duplicate call.

#### Failure cases

- Duplicate resume click.
- Stale task/context/skill version.
- Authority revoked while paused.
- Tampered prior receipt.
- Unknown provider result.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No automatic recovery of ambiguous external effects.
- No unlimited retry or call-budget reset.

#### Expected completion evidence

- Recorded acceptance demonstration: A paused run with unchanged authorized inputs continues with a new intent.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Fresh authorization
- At-most-once intent handling
- Cumulative budgets

#### Source evidence pointers

- model_unknown_close.py:close_unknown_reservation
- run_references.py:checked_preview
- runtime_prompt_skills.py:checked_run_prompt_skills

## RUN-07

### Choose capability-compatible model presets before dispatch

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Offer economical native model selection while preserving explicit profile, capacity, price and budget evidence.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-02](tasks-P2.md#run-02)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C5](CONTRACTS.md) (section C5)

#### Read paths

- `apps/api/agentic_company/model_runtime_config.py`
- `apps/api/agentic_company/model_capacity.py`
- `apps/api/agentic_company/model_prices.py`
- `apps/api/agentic_company/chat_admission.py`
- `apps/api/agentic_company/agent_model_bindings.py`

#### Existing write paths

- `apps/api/agentic_company/model_runtime_config.py`
- `apps/api/agentic_company/chat_admission.py`
- `apps/api/tests/test_model_runtime_config.py`

#### Proposed new paths

- `apps/api/agentic_company/model_selection_policy.py` (proposed)
- `apps/api/tests/test_model_selection_policy.py` (proposed)

#### Exclusive lock keys

- `file:apps/api/agentic_company/chat_admission.py`
- `file:apps/api/agentic_company/model_runtime_config.py`
- `file:apps/api/agentic_company/model_selection_policy.py`
- `file:apps/api/tests/test_model_runtime_config.py`
- `file:apps/api/tests/test_model_selection_policy.py`
- `model-admission-contract`
- `model-selection-policy`

#### Implementation steps

- Read current model compatibility fields and supported transports before defining presets.
- Map a reviewed task preset to an explicit configured compatible profile before quoting/admission.
- Pin selected profile/config and require a new quote for a changed selection.
- Keep spend categories and currencies distinct; do not change full-context accounting without a separate verified counting contract.

#### Acceptance criteria

- Economical preset selects only an enabled compatible configured model.
- Unsupported tools/vision/structured-output requirement gives an actionable readiness blocker.
- No profile switch occurs after a provider call starts.

#### Failure cases

- Missing capacity or declared price.
- Unavailable default profile.
- Currency mismatch.
- Wrong tool/vision capability.
- Provider returns a different model identity.

#### Required validation gates

- api-unit
- api-scope

#### Out of scope

- No live provider price scraping.
- No silent fallback after timeout.
- No token estimates derived from raw byte count.

#### Expected completion evidence

- Recorded acceptance demonstration: Economical preset selects only an enabled compatible configured model.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Provider independence
- Pinned quote/config
- Honest cost labels

#### Source evidence pointers

- model_runtime_config.py:resolve_agent_model
- model_capacity.py:confirmed_capacity
- chat_admission.py:admission_for_agent
- test_model_runtime_config.py

## TOOL-02

### Connect fixed offline Workbench capabilities to native work

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | standard |

**Objective:** Make the existing inspect and screenshot runner usable through a durable native job/receipt bridge, reusing any current integration.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [TOOL-01](tasks-P2.md#tool-01)
- [RUN-02](tasks-P2.md#run-02)
- [DEL-01](tasks-P2.md#del-01)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C6](CONTRACTS.md) (section C6)

#### Read paths

- `scripts/workbench_sandbox.py`
- `scripts/workbench_payload.py`
- `docker/workbench/Dockerfile`
- `apps/api/agentic_company/tool_registry.py`
- `apps/api/agentic_company/managed_artifacts.py`

#### Existing write paths

- `apps/api/agentic_company/tool_registry.py`
- `scripts/workbench_sandbox.py`

#### Proposed new paths

- `apps/api/agentic_company/workbench_jobs.py` (proposed)
- `apps/api/tests/test_workbench_jobs.py` (proposed)

#### Exclusive lock keys

- `capability-registry`
- `db-schema`
- `file:apps/api/agentic_company/tool_registry.py`
- `file:apps/api/agentic_company/workbench_jobs.py`
- `file:apps/api/tests/test_workbench_jobs.py`
- `file:scripts/workbench_sandbox.py`
- `tool-registry`
- `workbench-job-contract`

#### Implementation steps

- Trace current Workbench API/UI/manifest wiring before creating any service; reuse it if present.
- Queue exact input-hash and image-profile jobs under native grants.
- Verify durable status/receipt/artifact before exposing result to the run.
- Register honest labels: terminal.inspect is text metadata; browser.screenshot is sanitized offline static HTML.
- Proposed path qualification for apps/api/agentic_company/workbench_jobs.py: proposed only if no current equivalent. Reuse an existing equivalent when present at the execution revision.

#### Acceptance criteria

- An authorized native run obtains a verified fixed-capability result.
- Missing image/runner is a truthful readiness blocker.
- Model/API process never receives the Docker socket or unrestricted host path.

#### Failure cases

- Image or source digest mismatch.
- Path/symlink escape.
- Container timeout.
- Output corruption.
- Duplicate request after restart.
- Cleanup failure.

#### Required validation gates

- api-unit
- api-scope
- docker

#### Out of scope

- No arbitrary shell.
- No live browser automation.
- No network access inside current profiles.

#### Expected completion evidence

- Recorded acceptance demonstration: An authorized native run obtains a verified fixed-capability result.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Runner trust
- Receipt integrity
- Honest capability scope

#### Source evidence pointers

- workbench_sandbox.py:Manifest.review/verified_controls/run/status
- workbench_payload.py:PROFILES/inspect_text/screenshot

## UX-13

### Standardize task project goal and mission forms

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P2 | P1 | M | economy |

**Objective:** Give creation forms consistent bounded width, clear required fields, optional sections and local Cancel/Save actions.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-02](tasks-P1.md#ux-02)
- [UX-12](tasks-P2.md#ux-12)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/ManualTasks.tsx`
- `apps/web/src/ProjectsPanel.tsx`
- `apps/web/src/GoalsPanel.tsx`
- `apps/web/src/DirectorPanel.tsx`
- `apps/web/src/ui/Primitives.tsx`
- `docs/design/REDESIGN.md`
- `apps/web/src/ManualTasks.css`
- `apps/web/src/ProjectsPanel.css`
- `apps/web/src/GoalsPanel.css`
- `apps/web/src/DirectorPanel.css`

#### Existing write paths

- `apps/web/src/ManualTasks.tsx`
- `apps/web/src/ProjectsPanel.tsx`
- `apps/web/src/GoalsPanel.tsx`
- `apps/web/src/DirectorPanel.tsx`
- `apps/web/src/ManualTasks.css`
- `apps/web/src/ProjectsPanel.css`
- `apps/web/src/GoalsPanel.css`
- `apps/web/src/DirectorPanel.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/DirectorPanel.css`
- `file:apps/web/src/DirectorPanel.tsx`
- `file:apps/web/src/GoalsPanel.css`
- `file:apps/web/src/GoalsPanel.tsx`
- `file:apps/web/src/ManualTasks.css`
- `file:apps/web/src/ManualTasks.tsx`
- `file:apps/web/src/ProjectsPanel.css`
- `file:apps/web/src/ProjectsPanel.tsx`
- `web-work`

#### Implementation steps

- Use shared field/action presentation without changing endpoint ownership.
- Keep title/expected result first and advanced fields in named optional sections.
- Focus first invalid field and retain entered values on server errors.

#### Acceptance criteria

- Manual task creation requires no Mission, Goal or repository.
- Cancel is beside Save and returns to origin.
- Pending prevents duplicates; unknown creation outcome offers reconciliation.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Required-field validation
- 409 revision conflict
- Network outcome unknown
- Long mixed-direction title

#### Required validation gates

- web
- browser

#### Out of scope

- Pseudo-atomic multi-record create
- Changing Goal metric semantics
- Unnecessary wizard

#### Expected completion evidence

- Normal entry paths: /workspaces/{wid}/tasks/new, /missions/new, and the New project/New goal actions in their existing list routes.
- Each affected normal form submission
- Error/draft retention screenshot
- Existing create payload regression results
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Action locality
- Required versus optional
- No domain changes

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/ManualTasks.tsx
- Audited source entry point: apps/web/src/ProjectsPanel.tsx
