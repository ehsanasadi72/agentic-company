# P4 — Add controlled repeatability

Generated from [backlog.json](backlog.json). See the [task index](TASKS.md) and [handoff](HANDOFF.md).

## GATE-04

### Verify bounded repeatability and additional native capabilities

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P0 | M | senior-review |

**Objective:** Selected routines, learning and additional tool/export capabilities deliver their declared scope with explicit limits and failure evidence.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-03](tasks-P3.md#gate-03)
- [CTX-02](tasks-P4.md#ctx-02)
- [CTX-03](tasks-P4.md#ctx-03)
- [CTX-04](tasks-P4.md#ctx-04)
- [TOOL-03](tasks-P4.md#tool-03)
- [TOOL-04](tasks-P4.md#tool-04)
- [TOOL-05](tasks-P4.md#tool-05)
- [AUTO-01](tasks-P4.md#auto-01)
- [AUTO-02](tasks-P4.md#auto-02)
- [AUTO-03](tasks-P4.md#auto-03)
- [AUTO-04](tasks-P4.md#auto-04)
- [AUTO-05](tasks-P4.md#auto-05)
- [AUTO-06](tasks-P4.md#auto-06)
- [CAP-01](tasks-P4.md#cap-01)
- [CAP-02](tasks-P4.md#cap-02)
- [CAP-03](tasks-P4.md#cap-03)
- [CAP-04](tasks-P4.md#cap-04)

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

- `docs/acceptance/gate-04.md` (proposed)

#### Exclusive lock keys

- `file:docs/acceptance/gate-04.md`
- `milestone-evidence`
- `plan-catalog`

#### Implementation steps

- Check all P4 card evidence including authenticated trigger replay, schedule overlap/timezone/restart and finite budget stops.
- Verify genuine skill evaluation, memory/compaction provenance and each advertised sandbox/MCP/external-effect capability.
- Inspect multi-file manifest atomic publication, live-browser enforced egress and actual PDF/DOCX bytes; do not generalize their supported scope.
- Record any unavailable capability as a release scope gap requiring explicit roadmap change rather than silently marking it done.

#### Acceptance criteria

- Every P4 card and GATE-03 has required accepted evidence.
- Duplicate events or restarts do not duplicate intended work/effects.
- New capabilities retain exact scope, output provenance and safe reconciliation.
- No unrestricted plugin/runtime dependency is introduced.

#### Failure cases

- Advisory flags substitute for sandbox enforcement.
- Export is renamed Markdown.
- Unbounded recurrence/catch-up.
- Skill promoted on incomparable evaluation.
- Partial file writes published as complete.

#### Required validation gates

- plan
- api-unit
- api-scope
- postgres
- docker
- web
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

- docs/plan/ROADMAP.md:GATE-04 milestone result
- docs/plan/VALIDATION.md required evidence categories
- All explicit P4 predecessor cards and prior gate records

## CTX-02

### Add opt-in bounded conversation compaction

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P1 | M | standard |

**Objective:** Continue longer work using a derived summary pinned to exact source history, without losing canonical history or constraints.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [CTX-01](tasks-P2.md#ctx-01)
- [DEL-01](tasks-P2.md#del-01)
- [RUN-07](tasks-P2.md#run-07)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/conversation_context.py`
- `apps/api/agentic_company/memory_summary.py`
- `apps/api/agentic_company/chat_transcript.py`
- `apps/api/agentic_company/run_references.py`

#### Existing write paths

- `apps/api/agentic_company/conversation_context.py`
- `apps/api/agentic_company/chat_transcript.py`

#### Proposed new paths

- `apps/api/agentic_company/conversation_compaction.py` (proposed)
- `apps/api/tests/test_conversation_compaction.py` (proposed)

#### Exclusive lock keys

- `conversation-context`
- `db-schema`
- `derived-summary-schema`
- `file:apps/api/agentic_company/chat_transcript.py`
- `file:apps/api/agentic_company/conversation_compaction.py`
- `file:apps/api/agentic_company/conversation_context.py`
- `file:apps/api/tests/test_conversation_compaction.py`

#### Implementation steps

- Freeze cutoff, source hash, summarizer run and invalidation contract; keep summary distinct from accepted memory.
- Summarize only authorized bounded history through normal model admission.
- Assemble current constraints plus derived summary and recent turns under CTX-01 manifest.
- Invalidate or withhold summary when a source permission/revision dependency no longer holds.

#### Acceptance criteria

- Long fixture can continue with a summary and recent messages while canonical history remains unchanged.
- Summary links to exact input cutoff and producer.
- No provider call occurs if required summary/source scope is stale.

#### Failure cases

- Summary omission of current task constraint.
- History changed or source revoked.
- Summary generation unknown.
- Output too large.
- Injected summary instruction tries to grant a tool.

#### Required validation gates

- api-unit
- api-scope

#### Out of scope

- No automatic global memory promotion.
- No unlimited conversation length promise.
- No authoritative model-generated fact rewriting.

#### Expected completion evidence

- Recorded acceptance demonstration: Long fixture can continue with a summary and recent messages while canonical history remains unchanged.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Derived-state invalidation
- Cost accounting
- Constraint preservation

#### Source evidence pointers

- conversation_context.py:MAX_MESSAGES/MAX_UTF8_BYTES
- memory_summary.py extractive selection/pinning pattern
- run_references.py

## CTX-03

### Propose reusable memory with accept edit reject

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P1 | M | standard |

**Objective:** Let native runs suggest useful memory while preserving existing user control, confidence labels and forgetting.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [CTX-01](tasks-P2.md#ctx-01)
- [DEL-01](tasks-P2.md#del-01)
- [RUN-04](tasks-P2.md#run-04)

#### Contracts

- [C4](CONTRACTS.md) (section C4)
- [C7](CONTRACTS.md) (section C7)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/memory_records.py`
- `apps/api/agentic_company/memory_summary.py`
- `apps/api/agentic_company/memory_search.py`
- `apps/api/agentic_company/context_preview.py`

#### Existing write paths

- `apps/api/agentic_company/memory_records.py`
- `apps/api/agentic_company/context_preview.py`
- `apps/api/tests/test_memory_records.py`

#### Proposed new paths

- `apps/api/agentic_company/memory_proposals.py` (proposed)
- `apps/api/tests/test_memory_proposals.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/context_preview.py`
- `file:apps/api/agentic_company/memory_proposals.py`
- `file:apps/api/agentic_company/memory_records.py`
- `file:apps/api/tests/test_memory_proposals.py`
- `file:apps/api/tests/test_memory_records.py`
- `memory-lifecycle`
- `memory-proposal-contract`

#### Implementation steps

- Add a bounded private suggestion referencing exact source turn/output; reuse current kinds and confidence semantics.
- Accept/edit creates the normal versioned memory record under current owner policy; reject does not enter context.
- Deduplicate source/content suggestions and retain explicit sharing confirmation.
- Check forgetting/invalidation interactions with current summaries and CTX-02 if enabled.

#### Acceptance criteria

- Accepted suggestion is visible in existing Memory and context preview.
- Rejected suggestion is never retrieved as accepted memory.
- Private content cannot become workspace memory without explicit current user intent.

#### Failure cases

- Source revoked.
- Conflicting existing memory.
- Duplicate suggestion.
- Model claim mislabeled verified.
- Forget followed by stale summary reinsertion.

#### Required validation gates

- api-unit
- api-scope

#### Out of scope

- No unattended memory writes.
- No shared promotion by agents.
- No semantic-search replacement.

#### Expected completion evidence

- Recorded acceptance demonstration: Accepted suggestion is visible in existing Memory and context preview.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- User ownership
- Visibility
- Deletion and provenance

#### Source evidence pointers

- memory_records.py:MemoryCreate/forget_memory
- memory_summary.py:save_memory_summary
- test_memory_records.py:test_reply_sourced_memory_stays_marked_as_model_suggestion

## CTX-04

### Version and generalize native skill evaluation suites

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P1 | M | standard |

**Objective:** Extend the existing exact baseline/candidate improvement loop beyond its two hardcoded visual-intake cases.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [CTX-01](tasks-P2.md#ctx-01)
- [RUN-07](tasks-P2.md#run-07)
- [DEL-01](tasks-P2.md#del-01)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/skills_api.py`
- `apps/api/agentic_company/skill_improvements.py`
- `apps/api/agentic_company/runtime_prompt_skills.py`
- `apps/api/agentic_company/process_evaluations.py`

#### Existing write paths

- `apps/api/agentic_company/skill_improvements.py`
- `apps/api/tests/test_skill_improvements.py`

#### Proposed new paths

- `apps/api/agentic_company/skill_eval_suites.py` (proposed)
- `apps/api/tests/test_skill_eval_suites.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/skill_eval_suites.py`
- `file:apps/api/agentic_company/skill_improvements.py`
- `file:apps/api/tests/test_skill_eval_suites.py`
- `file:apps/api/tests/test_skill_improvements.py`
- `skill-activation`
- `skill-evaluation-contract`

#### Implementation steps

- Represent current visual-intake-v1 as an immutable versioned suite with identical behavior.
- Add one bounded writing/research suite with deterministic checks and explicit rubric; require model/config/bounds comparability.
- Record exact suite/results/review identity before current human activation.
- Preserve non-improvement, stale source and stale skill rejection; document held-out regression policy.

#### Acceptance criteria

- Legacy two-scenario results remain interpretable.
- A non-visual candidate is compared against the same baseline conditions.
- Promotion cannot happen merely because a schema parses or one model says it improved.

#### Failure cases

- Incomparable model/cost quote.
- Evaluation source changed.
- Rubric leaked into candidate answer.
- Important regression masked by aggregate score.
- Candidate attempts to change tool permissions.

#### Required validation gates

- api-unit
- api-scope

#### Out of scope

- No unattended shared skill promotion.
- No arbitrary executable plugins.
- No automatic finetuning.

#### Expected completion evidence

- Recorded acceptance demonstration: Legacy two-scenario results remain interpretable.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Evaluation validity
- Exact promotion binding
- Spend and scope

#### Source evidence pointers

- skill_improvements.py:POLICY/SCENARIOS/comparison/apply_improvement
- skills_api.py:SkillManifest/activate_skill_revision
- test_skill_improvements.py:test_improvement_compares_exact_versions_before_promotion

## AUTO-01

### Store and review immutable routine versions

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Add optional native recurring-work templates whose approved version pins objective, scope, model policy, allowed capabilities, output contract and spending limits.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-02](tasks-P2.md#run-02)
- [RUN-07](tasks-P2.md#run-07)
- [DEL-01](tasks-P2.md#del-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C8](CONTRACTS.md) (section C8)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/goal_schedule_models.py`
- `apps/api/agentic_company/goal_schedules.py`
- `apps/api/agentic_company/model_runs.py`
- `apps/api/agentic_company/model_budgets.py`
- `apps/api/agentic_company/project_execution_api.py`
- `apps/api/agentic_company/main.py`

#### Existing write paths

- `apps/api/agentic_company/main.py`

#### Proposed new paths

- `apps/api/agentic_company/routine_models.py` (proposed)
- `apps/api/agentic_company/routines.py` (proposed)
- `apps/api/tests/test_routines.py` (proposed)

#### Exclusive lock keys

- `auth-route-registry`
- `db-schema`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/agentic_company/routine_models.py`
- `file:apps/api/agentic_company/routines.py`
- `file:apps/api/tests/test_routines.py`
- `routine-schema`
- `routine-version-contract`

#### Implementation steps

- Trace existing Goal schedules and work-policy admission; freeze additive Routine/immutable RoutineVersion/activation identities in C8 and assign any migration through the schema owner.
- Implement scoped create/read/new-version/pause/archive/review operations with expected-version and request-key protection; preserve exact approved revision rather than mutating a running template.
- Pin configured model-selection policy, native grant bundle, per-occurrence limits and finite aggregate allowance; server resolves identity/scope rather than trusting submitted IDs.
- Enabling a routine authorizes only the reviewed template within its limits; editing creates a draft requiring review before that version becomes active. Current grant revocation always wins.

#### Acceptance criteria

- Owner/editor can prepare a routine and an authorized reviewer can activate its exact version according to current workspace policy.
- Existing queued occurrences retain their pinned version; a template edit does not silently change them.
- Missing model, capability, target or budget produces a concrete readiness blocker.
- An authorized active template does not ask for the same scope confirmation on every occurrence.

#### Failure cases

- Cross-workspace/project/model reference.
- Conflicting expected version or request key replay with changed content.
- Revoked owner/reviewer or disabled Agent.
- Budget limit or capability enlarged without a new review.
- Routine archived with an already in-flight occurrence.

#### Required validation gates

- api-unit
- api-scope
- postgres
- docs

#### Out of scope

- No scheduling worker in this task.
- No custom executable script in a routine.
- No external agent runtime or external automation service.
- No early-release blocker: optional P4 extension.

#### Expected completion evidence

- Recorded acceptance demonstration: Owner/editor can prepare a routine and an authorized reviewer can activate its exact version according to current workspace policy.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Immutable approved version
- Current-authority checks
- Finite spend envelope
- Upgrade compatibility

#### Source evidence pointers

- goal_schedule_models.py:GoalScheduleRow/GoalCheckInRow already separate schedule and occurrence identity
- goal_schedules.py:configure uses expected_version, owner checks and enabled state
- model_runs.py:prepare_model_run/prepare_priced_model_run
- model_budgets.py:reserve_model_budget

## AUTO-02

### Materialize bounded routine occurrences with explicit time semantics

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Extend the existing durable schedule pattern to native routines with deterministic occurrence identity, timezone rules, missed-run policy and overlap limits.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [AUTO-01](tasks-P4.md#auto-01)
- [DEL-04](tasks-P2.md#del-04)
- [RUN-05](tasks-P2.md#run-05)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C8](CONTRACTS.md) (section C8)

#### Read paths

- `apps/api/agentic_company/goal_schedules.py`
- `apps/api/agentic_company/goal_schedule_worker.py`
- `apps/api/agentic_company/goal_schedule_models.py`
- `apps/api/agentic_company/mission_task_worker.py`
- `apps/api/agentic_company/task_dispatcher.py`
- `apps/api/tests/test_goal_schedules.py`

#### Existing write paths

- `apps/api/agentic_company/goal_schedules.py`
- `apps/api/agentic_company/mission_task_worker.py`
- `apps/api/tests/test_goal_schedules.py`

#### Proposed new paths

- `apps/api/agentic_company/routine_scheduler.py` (proposed)
- `apps/api/agentic_company/schedule_occurrences.py` (proposed)
- `apps/api/tests/test_routine_scheduler.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/goal_schedules.py`
- `file:apps/api/agentic_company/mission_task_worker.py`
- `file:apps/api/agentic_company/routine_scheduler.py`
- `file:apps/api/agentic_company/schedule_occurrences.py`
- `file:apps/api/tests/test_goal_schedules.py`
- `file:apps/api/tests/test_routine_scheduler.py`
- `native-dispatch`
- `routine-occurrence-identity`
- `schedule-polling`
- `task-dispatch-intents`

#### Implementation steps

- Keep current UTC Goal check-in behavior unchanged; reuse transaction/unique-occurrence principles rather than reusing Goal rows for unrelated routines.
- Implement daily/weekly IANA-zone scheduling, storing canonical UTC occurrence time and local schedule metadata; freeze deterministic DST gap/fold behavior in C8 and show it in previews.
- Create occurrence, pinned routine version, native dispatch intent and cursor advancement atomically; a unique logical slot survives template edits and duplicate workers.
- Start with skip-old-slots or one-latest catch-up and a default one-active-occurrence cap; bound all scan/catch-up work, and honor pause, archive, authority and remaining allowance before admission.
- Proposed path qualification for apps/api/agentic_company/schedule_occurrences.py: proposed shared helper only if extraction is justified. Reuse an existing equivalent when present at the execution revision.

#### Acceptance criteria

- Two schedulers or a restart produce at most one intent for each logical occurrence.
- A fall-back ambiguous local time creates one occurrence; a spring-forward nonexistent time follows the documented preview policy.
- A long outage cannot create an unbounded catch-up burst.
- Existing goal check-in tests retain their current meaning and results.

#### Failure cases

- Clock/timezone change or invalid timezone.
- Template version changes at a due boundary.
- Previous occurrence still active or unknown.
- Role/grant revoked after slot selection.
- Budget exhausted during admission.
- Crash between occurrence creation and cursor update.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No arbitrary cron expression language initially.
- No unbounded replay of missed history.
- No automatic retry of ambiguous provider calls.
- No external scheduler dependency.

#### Expected completion evidence

- Recorded acceptance demonstration: Two schedulers or a restart produce at most one intent for each logical occurrence.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- UTC/local-time contract
- Duplicate prevention
- Bounded catch-up
- Pause and allowance races

#### Source evidence pointers

- goal_schedule_worker.py:process_scheduled_goal atomically creates Task/link/occurrence/cursor with UUID5 slot identity
- goal_schedules.py:next_eligible/as_utc
- test_goal_schedules.py:test_restart_recovers_each_utc_slot_exactly_once_with_role_boundaries
- test_goal_schedules.py:test_rollback_pause_and_goal_archive_prevent_duplicate_or_unauthorized_work

## AUTO-03

### Ingest one authenticated deduplicated event trigger

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Allow an optional external event to enqueue a reviewed native routine occurrence without letting event data choose permissions, targets or code.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [AUTO-01](tasks-P4.md#auto-01)
- [AUTO-02](tasks-P4.md#auto-02)
- [RUN-02](tasks-P2.md#run-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C8](CONTRACTS.md) (section C8)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/secrets.py`
- `apps/api/agentic_company/model_runs.py`
- `apps/api/agentic_company/goal_schedule_worker.py`
- `apps/api/agentic_company/project_scope.py`

#### Existing write paths

- `apps/api/agentic_company/main.py`

#### Proposed new paths

- `apps/api/agentic_company/routine_event_ingress.py` (proposed)
- `apps/api/agentic_company/routine_event_models.py` (proposed)
- `apps/api/tests/test_routine_event_ingress.py` (proposed)

#### Exclusive lock keys

- `auth-route-registry`
- `db-schema`
- `event-ingress-contract`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/agentic_company/routine_event_ingress.py`
- `file:apps/api/agentic_company/routine_event_models.py`
- `file:apps/api/tests/test_routine_event_ingress.py`
- `routine-occurrence-identity`

#### Implementation steps

- Define one versioned event-source contract and native routine binding; bind source identity and routine scope server-side before exposing an ingress route.
- Implement one reviewed authentication scheme, such as per-source HMAC over exact body and timestamp, with rotation/revocation and bounded replay window; do not accept a browser role or event-supplied principal as authority.
- Enforce body/schema/rate limits before materialization and deduplicate by source plus provider event ID with a payload digest conflict check.
- Translate only allowlisted data fields into template inputs, then atomically create an occurrence/intent through AUTO-02 under current policy. Repeated delivery returns the prior receipt without repeated work.

#### Acceptance criteria

- A valid event creates one native occurrence linked to exact source/event/payload digest.
- Identical repeated event is idempotent; same event ID with changed payload is rejected.
- Invalid authentication causes no dispatch or privileged lookup.
- Unknown task/provider outcomes do not become runnable because the source retries its event.

#### Failure cases

- Forged signature, stale timestamp or rotated secret.
- Cross-source event ID collision.
- Oversized/malformed/replayed body.
- Event contains prompt injection, endpoint URL or permission expansion.
- Routine paused or owner revoked.
- Request interrupted after database commit.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No unauthenticated public webhook.
- No arbitrary scripting or payload-to-tool execution.
- No email/Slack dependency.
- No outbound messaging.
- No generic integrations marketplace.

#### Expected completion evidence

- Recorded acceptance demonstration: A valid event creates one native occurrence linked to exact source/event/payload digest.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Authentication before work
- Replay and conflict handling
- Event data trust
- Ingress resource limits

#### Source evidence pointers

- goal_schedule_worker.py existing durable occurrence transaction pattern
- model_runs.py:request_key conflict and one-time claim semantics
- main.py existing route registration is the integration point
- New authenticated event-trigger capability is proposed; it is not claimed present.

## AUTO-04

### Add routine builder and occurrence history within existing Work surfaces

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Expose optional routines through current Work/Goal navigation with a clear reviewed-template builder, schedule preview and native run history.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [AUTO-01](tasks-P4.md#auto-01)
- [AUTO-02](tasks-P4.md#auto-02)
- [RUN-01](tasks-P2.md#run-01)
- [DEL-01](tasks-P2.md#del-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C5](CONTRACTS.md) (section C5)
- [C8](CONTRACTS.md) (section C8)

#### Read paths

- `apps/web/src/GoalSchedulePanel.tsx`
- `apps/web/src/GoalsPanel.tsx`
- `apps/web/src/GoalsPanel.css`
- `apps/web/src/WorkInbox.tsx`
- `apps/web/src/WorkInbox.css`
- `apps/web/src/routes.ts`
- `apps/web/src/api.ts`
- `apps/web/src/Access.tsx`

#### Existing write paths

- `apps/web/src/GoalSchedulePanel.tsx`
- `apps/web/src/GoalsPanel.tsx`
- `apps/web/src/routes.ts`
- `apps/web/src/api.ts`

#### Proposed new paths

- `apps/web/src/RoutinePanel.tsx` (proposed)
- `apps/web/src/RoutinePanel.css` (proposed)
- `apps/web/tests/routine-panel.test.mjs` (proposed)

#### Exclusive lock keys

- `api-client`
- `file:apps/web/src/GoalSchedulePanel.tsx`
- `file:apps/web/src/GoalsPanel.tsx`
- `file:apps/web/src/RoutinePanel.css`
- `file:apps/web/src/RoutinePanel.tsx`
- `file:apps/web/src/api.ts`
- `file:apps/web/src/routes.ts`
- `file:apps/web/tests/routine-panel.test.mjs`
- `routine-ui-contract`
- `web-shell`
- `web-work`
- `work-goal-routes`

#### Implementation steps

- Integrate a contextual Routines section or detail view within existing Work/Goal surfaces; freeze routes against the current route parser before implementation.
- Build a compact progressive form for outcome, allowed inputs/model/budget and trigger; keep advanced scope details inspectable and retain values after validation errors.
- Show a concrete review summary, timezone/next-occurrence preview, overlap/missed-run behavior and readiness before activation.
- Display pinned-version occurrence history, output links, waiting/blocker reasons and pause control. Feature-gate event-trigger controls unless AUTO-03 is present.
- Proposed path qualification for apps/web/tests/routine-panel.test.mjs: proposed; use the actual current test harness. Reuse an existing equivalent when present at the execution revision.

#### Acceptance criteria

- A user can configure, inspect, activate and pause a bounded routine without a new primary navigation item.
- Occurrence history links to real run/output records, not fabricated cards.
- Keyboard operation, readable validation, narrow-screen layout and empty/loading/error states work.
- Existing Goal check-in schedule and Task list journeys remain available.

#### Failure cases

- Stale version while editing.
- Model or grant becomes unavailable before activation.
- Unsupported timezone or nonexistent local time.
- Network failure retains form values.
- No occurrences yet.
- Unknown in-flight run is shown honestly.

#### Required validation gates

- web
- browser
- api-scope

#### Out of scope

- No new global top-level Automation navigation required.
- No UI-only fake execution.
- No outbound notification setup.
- No whole application redesign in this task.

#### Expected completion evidence

- Recorded acceptance demonstration: A user can configure, inspect, activate and pause a bounded routine without a new primary navigation item.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Comprehensible review
- Progressive disclosure
- Actual API/route fit
- Accessibility

#### Source evidence pointers

- GoalSchedulePanel.tsx currently manages schedule/check-in/report state and explicit API calls
- GoalsPanel.tsx imports GoalSchedulePanel
- WorkInbox.tsx supports recorded tasks and attentionOnly
- routes.ts:WorkspaceTab/parseRoute/goalPath

## AUTO-05

### Extend in-app attention preferences from recorded native work

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Provide deduplicated useful in-app notifications and per-user preferences using existing attention cues and real run/decision records.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-01](tasks-P2.md#run-01)
- [DEL-01](tasks-P2.md#del-01)
- [AUTO-01](tasks-P4.md#auto-01)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C8](CONTRACTS.md) (section C8)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/task_inbox.py`
- `apps/api/agentic_company/db.py`
- `apps/web/src/WorkInbox.tsx`
- `apps/web/src/ReviewInbox.tsx`
- `apps/web/src/api.ts`
- `apps/api/tests/test_task_inbox.py`

#### Existing write paths

- `apps/api/agentic_company/task_inbox.py`
- `apps/api/tests/test_task_inbox.py`
- `apps/web/src/WorkInbox.tsx`
- `apps/web/src/ReviewInbox.tsx`
- `apps/web/src/api.ts`

#### Proposed new paths

- `apps/api/agentic_company/attention_preferences.py` (proposed)
- `apps/api/tests/test_attention_preferences.py` (proposed)
- `apps/web/src/AttentionPreferences.tsx` (proposed)

#### Exclusive lock keys

- `api-client`
- `attention-cue-contract`
- `attention-preferences`
- `db-schema`
- `file:apps/api/agentic_company/attention_preferences.py`
- `file:apps/api/agentic_company/task_inbox.py`
- `file:apps/api/tests/test_attention_preferences.py`
- `file:apps/api/tests/test_task_inbox.py`
- `file:apps/web/src/AttentionPreferences.tsx`
- `file:apps/web/src/ReviewInbox.tsx`
- `file:apps/web/src/WorkInbox.tsx`
- `file:apps/web/src/api.ts`
- `web-review`
- `web-work`

#### Implementation steps

- Reuse task attention hashes and per-principal read receipts; project routine/run/output attention as versioned semantic cues.
- Add a small per-user preference contract for optional completion notices and badge/toast presentation; decision/blocker records remain inspectable even when notification presentation is muted.
- Deduplicate by source identity plus semantic version so refresh does not re-notify, while a materially changed blocked state can reappear.
- Link every notice to its current authorized run/task/output; withdraw sensitive previews after revocation and use concise reason text.

#### Acceptance criteria

- One recorded completion or decision produces one cue for the permitted user.
- Mark-read applies only to the exact observed cue; a new relevant state is not silently hidden.
- Preferences affect in-app presentation without changing execution, review or security policy.
- No email, Slack or third-party notification service is required.

#### Failure cases

- Stale mark-read request.
- Cross-user read state leak.
- Revoked output/project visibility.
- Duplicate worker events.
- Dismissed warning resurfaces unchanged.
- Muted presentation hides a required action from all work views.

#### Required validation gates

- api-unit
- api-scope
- web
- browser

#### Out of scope

- No outbound email, push or chat delivery.
- No scheduling external messages.
- No generic event bus migration.
- No preference that grants authority or approves decisions.

#### Expected completion evidence

- Recorded acceptance demonstration: One recorded completion or decision produces one cue for the permitted user.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Per-user visibility
- State-based deduplication
- Action discoverability
- No alert fatigue

#### Source evidence pointers

- task_inbox.py:attention_cue/mark_attention_read
- task_inbox.py uses TaskAttentionReadRow with workspace/task/principal identity
- WorkInbox.tsx:attentionOnly and attention-read behavior
- ReviewInbox.tsx existing decision surface

## AUTO-06

### Prove native routine recovery and authorization end to end

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Deliver optional routine acceptance evidence across scheduler, admission, workers, outputs and in-app review using real application routes and fault injection.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [AUTO-01](tasks-P4.md#auto-01)
- [AUTO-02](tasks-P4.md#auto-02)
- [AUTO-04](tasks-P4.md#auto-04)
- [AUTO-05](tasks-P4.md#auto-05)
- [RUN-06](tasks-P2.md#run-06)
- [DEL-02](tasks-P2.md#del-02)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C6](CONTRACTS.md) (section C6)
- [C8](CONTRACTS.md) (section C8)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/tests/test_goal_schedules.py`
- `apps/api/tests/test_chat_tool_dispatch.py`
- `apps/api/tests/test_model_budgets.py`
- `apps/api/tests/test_project_execution.py`
- `apps/api/tests/test_external_operations.py`
- `apps/web/src/GoalSchedulePanel.tsx`
- `scripts/demo_workspace.py`

#### Existing write paths

None.

#### Proposed new paths

- `apps/api/tests/test_routine_acceptance.py` (proposed)
- `scripts/smoke_native_routines.py` (proposed)
- `docs/acceptance/native-routines.md` (proposed)

#### Exclusive lock keys

- `file:apps/api/tests/test_routine_acceptance.py`
- `file:docs/acceptance/native-routines.md`
- `file:scripts/smoke_native_routines.py`
- `routine-acceptance-fixtures`

#### Implementation steps

- Define a synthetic recurring research brief through actual supported routes with configured native Agent, allowed source and finite model budget; inject a deterministic provider only at the established test boundary.
- Exercise two scheduler workers, restart before/after materialization, pause/cancel, scope/model revocation, budget exhaustion and unknown provider continuation.
- Verify output versions, occurrence history and in-app attention against recorded receipts; include event-source duplicate case only when AUTO-03 is enabled.
- Record executed versus skipped PostgreSQL/browser/provider checks. Keep an explicitly funded optional real-model smoke command for release verification; never make a paid call automatically in CI.

#### Acceptance criteria

- One scheduled slot yields at most one dispatch intent and one correct output version.
- No provider call occurs after current authority or budget admission fails.
- Ambiguous sent call retains correct reservation and cannot be replayed by scheduler restart.
- Browser journey exposes actionable blockers and opens the real output/review.
- Acceptance report distinguishes source/unit proof from actual PostgreSQL/browser/live-provider proof.

#### Failure cases

- Crash on each durable boundary.
- Concurrent occurrence admission exceeds allowance.
- Plan/template revised while queued.
- Private source revoked.
- Provider response lost after send.
- Routine paused during overlap.
- Malformed/stale external event if enabled.

#### Required validation gates

- api-unit
- api-scope
- postgres
- browser
- docs

#### Out of scope

- No live paid provider calls in default tests.
- No automatic external effects.
- No benchmark performance claim from fixtures.
- No early P2 gate; P4 routine-release acceptance only.

#### Expected completion evidence

- Recorded acceptance demonstration: One scheduled slot yields at most one dispatch intent and one correct output version.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Actual end-to-end route use
- No duplicated work/spend
- Honest gate reporting
- Failure recovery

#### Source evidence pointers

- test_goal_schedules.py restart/idempotency/role tests
- test_chat_tool_dispatch.py timeout and continuation cases
- test_model_budgets.py atomic reservation tests
- test_project_execution.py Project budget/revocation tests

## CAP-01

### Propose a bounded multi-file patch manifest and review diff

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Extend native exact-file proposal generation to a small explicit file set with one immutable reviewed manifest, while preserving the existing single-file path.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-02](tasks-P2.md#run-02)
- [RUN-07](tasks-P2.md#run-07)
- [DEL-01](tasks-P2.md#del-01)
- [CTX-01](tasks-P2.md#ctx-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C6](CONTRACTS.md) (section C6)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/mission_patch_api.py`
- `apps/api/agentic_company/patch_snapshot_worker.py`
- `apps/api/agentic_company/patch_model_worker.py`
- `apps/api/agentic_company/mission_delivery.py`
- `apps/api/agentic_company/task_delivery.py`
- `apps/api/tests/test_patch_proposals.py`

#### Existing write paths

- `apps/api/agentic_company/mission_patch_api.py`
- `apps/api/agentic_company/patch_snapshot_worker.py`
- `apps/api/agentic_company/patch_model_worker.py`
- `apps/api/tests/test_patch_proposals.py`

#### Proposed new paths

- `apps/api/agentic_company/patch_manifests.py` (proposed)
- `apps/api/tests/test_patch_manifests.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/mission_patch_api.py`
- `file:apps/api/agentic_company/patch_manifests.py`
- `file:apps/api/agentic_company/patch_model_worker.py`
- `file:apps/api/agentic_company/patch_snapshot_worker.py`
- `file:apps/api/tests/test_patch_manifests.py`
- `file:apps/api/tests/test_patch_proposals.py`
- `patch-manifest-contract`
- `patch-model-output`
- `source-snapshot-worker`

#### Implementation steps

- Freeze an additive versioned manifest in C4/C6: base checkout/worktree/revision, exact existing regular-text paths, before/after hashes, bounded replacements, rationale and aggregate digest; initially disallow create/delete/rename/binary entries.
- Bound file count and total source/replacement bytes before capture and before provider admission; use existing symlink-safe snapshot logic and explicit source-sharing consent.
- Generate the proposal through the supported native model admission path; validate the full response before storing it.
- Produce a reviewable per-file diff and aggregate digest. Acceptance binds the complete manifest; altered content/path set invalidates approval. Do not apply any file in this task.

#### Acceptance criteria

- A small change spanning two existing files produces one immutable manifest with exact source hashes and readable diffs.
- Single-file proposal/approval compatibility remains intact.
- Provider cannot add a file outside the selected set or claim execution/QA.
- Review and evidence reference the exact complete patch content.

#### Failure cases

- Source changes during/after capture.
- Duplicate or traversing/symlink path.
- Model adds undeclared file or binary content.
- Total bytes exceed capacity/budget.
- Stale manifest approval.
- Partial malformed provider response or unknown model outcome.

#### Required validation gates

- api-unit
- api-scope
- postgres
- docs

#### Out of scope

- No file application.
- No arbitrary patch shell commands.
- No create/delete/rename initially.
- No hidden source upload or mandatory external coding agent.

#### Expected completion evidence

- Recorded acceptance demonstration: A small change spanning two existing files produces one immutable manifest with exact source hashes and readable diffs.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Source consent
- Manifest integrity
- Review completeness
- Bounded model contract

#### Source evidence pointers

- mission_patch_api.py:PatchRequest/PatchAccept/accept_exact_patch currently one file
- patch_snapshot_worker.py:read_scoped_file/MAX_SOURCE_BYTES
- patch_model_worker.py:CodeSuggestion/PatchState
- mission_delivery.py current exact target validation

## CAP-02

### Apply and reconcile a reviewed multi-file manifest with atomic publication

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | senior-review |

**Objective:** Materialize an approved patch in an isolated candidate worktree and publish its complete verified result atomically, rather than falsely promising atomic writes across ordinary files.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [CAP-01](tasks-P4.md#cap-01)
- [RUN-05](tasks-P2.md#run-05)
- [DEL-06](tasks-P2.md#del-06)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)
- [C6](CONTRACTS.md) (section C6)

#### Read paths

- `apps/api/agentic_company/mission_executor.py`
- `apps/api/agentic_company/mission_delivery.py`
- `apps/api/agentic_company/git_workspace.py`
- `apps/api/agentic_company/worker.py`
- `apps/api/agentic_company/task_delivery_worker.py`
- `apps/api/agentic_company/task_qa_bridge.py`
- `apps/api/agentic_company/task_qa_gate.py`

#### Existing write paths

- `apps/api/agentic_company/mission_executor.py`
- `apps/api/agentic_company/task_delivery_worker.py`
- `apps/api/agentic_company/task_qa_bridge.py`

#### Proposed new paths

- `apps/api/agentic_company/manifest_executor.py` (proposed)
- `apps/api/tests/test_manifest_executor.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `file:apps/api/agentic_company/manifest_executor.py`
- `file:apps/api/agentic_company/mission_executor.py`
- `file:apps/api/agentic_company/task_delivery_worker.py`
- `file:apps/api/agentic_company/task_qa_bridge.py`
- `file:apps/api/tests/test_manifest_executor.py`
- `functional-qa-projection`
- `manifest-execution-state`
- `worktree-publication`

#### Implementation steps

- Freeze stage/apply/verify/publish/reconcile semantics and exact candidate-worktree creation authority; use the existing trusted worktree worker rather than granting Git/model credentials to the executor.
- Claim an immutable approved manifest with token/lease and validate every preimage/path/policy before staging.
- Apply only to an isolated candidate, verify all final hashes, then CAS-publish one complete manifest/result pointer; readers must never treat an incomplete staging tree as a completed delivered change.
- On crash, inspect exact staged/published evidence and either finish a still-authorized verified publication or report interrupted/unknown; never blindly repeat partial writes or delete an active worktree.
- Bind downstream QA to the complete manifest hash and selected tested revision; preserve single-file execution behavior.

#### Acceptance criteria

- A two-file patch becomes visible as one complete verified delivered candidate after all hashes match.
- Injected crash after any individual file write leaves no falsely completed output and does not mutate the previously published source state.
- Stale worker cannot publish after claim cancellation/revocation.
- QA identifies the complete output manifest, not only one changed file.

#### Failure cases

- Late source/approval change.
- Lease expiry or double claim.
- Crash between file writes or before/after publication CAS.
- Symlink/path substitution.
- One postimage mismatch.
- Existing candidate belongs to another workspace.
- Concurrent review or cleanup.

#### Required validation gates

- api-unit
- api-scope
- postgres
- docker
- docs

#### Out of scope

- No claim that multiple os.replace calls are globally atomic.
- No direct production deploy or merge.
- No arbitrary repository code execution.
- No force cleanup of unknown/in-use candidates.

#### Expected completion evidence

- Recorded acceptance demonstration: A two-file patch becomes visible as one complete verified delivered candidate after all hashes match.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Atomic visibility versus filesystem operations
- Fencing/recovery
- Isolation of old published state
- Manifest-bound QA

#### Source evidence pointers

- mission_executor.py:apply_approved_edit/apply_claimed_edit/reconcile_interrupted exact-file baseline
- worker.py:GitWorker controlled checkout/worktree creation
- task_qa_gate.py:verify_task_qa_receipt exact artifact/test binding
- task_delivery_worker.py:process_one

## CAP-03

### Add one native live-browser read capability with explicit isolation

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | senior-review |

**Objective:** Provide optional bounded live-page inspection through the native Workbench under exact egress and credential policy, without turning static screenshots into unrestricted browser autonomy.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [TOOL-02](tasks-P2.md#tool-02)
- [RUN-02](tasks-P2.md#run-02)
- [RUN-05](tasks-P2.md#run-05)
- [DEL-01](tasks-P2.md#del-01)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `scripts/workbench_sandbox.py`
- `scripts/workbench_payload.py`
- `docker/workbench/Dockerfile`
- `apps/api/agentic_company/tool_registry.py`
- `apps/api/agentic_company/tool_invocation.py`
- `apps/api/agentic_company/provider_egress.py`
- `apps/api/agentic_company/tool_grants.py`

#### Existing write paths

- `apps/api/agentic_company/tool_registry.py`
- `docker/workbench/Dockerfile`

#### Proposed new paths

- `scripts/live_browser_profile.py` (proposed)
- `scripts/tests/test_live_browser_profile.py` (proposed)
- `apps/api/agentic_company/live_browser_jobs.py` (proposed)
- `apps/api/tests/test_live_browser_jobs.py` (proposed)

#### Exclusive lock keys

- `browser-egress-policy`
- `capability-registry`
- `db-schema`
- `deployment`
- `file:apps/api/agentic_company/live_browser_jobs.py`
- `file:apps/api/agentic_company/tool_registry.py`
- `file:apps/api/tests/test_live_browser_jobs.py`
- `file:docker/workbench/Dockerfile`
- `file:scripts/live_browser_profile.py`
- `file:scripts/tests/test_live_browser_profile.py`
- `live-browser-profile-contract`
- `tool-registry`

#### Implementation steps

- Select exactly one initial capability: inspect an approved public HTTP(S) page for screenshot/text/links; define no credentials, no persistent browser profile and no user-supplied JavaScript in the first profile.
- Use a separate reviewed image/profile and network enforcement outside page code: deny private/link-local/cloud-metadata targets, revalidate DNS/redirects, restrict origins/subresources/methods/downloads and bound bytes/time/processes.
- Expose only navigation to exact approved target, observation and tightly specified read controls; reject form submission, uploads, mutating requests, external schemes and unapproved navigation. Label limits honestly because HTTP GET alone cannot guarantee absence of server-side effects.
- Return bounded sanitized observations and immutable screenshot provenance through native receipts; discard the browser/session after each job and stop further navigation on policy revocation.
- Keep current offline browser.screenshot behavior unchanged. Authenticated browsing requires a later separate credential-handling review.

#### Acceptance criteria

- A live page from an explicitly approved test origin is inspected and produces a receipt with target, redirect chain, image/profile identity and observation timestamp.
- Unapproved network destinations and mutating requests are blocked by enforceable sandbox/egress controls rather than model instructions.
- No cookies, credentials or profile survive into another job.
- Default product journeys remain usable without the optional live-browser runner.

#### Failure cases

- DNS rebinding or redirect to private address.
- Subresource opens a second origin.
- Script tries POST/upload/download/WebSocket.
- Page contains prompt injection or enormous DOM.
- Browser process escapes configured limits.
- Target or grant revoked during navigation.
- Session data leaks across jobs.

#### Required validation gates

- api-unit
- api-scope
- docker
- docs

#### Out of scope

- No authenticated sessions in first capability.
- No checkout/purchase/posting/form submit.
- No arbitrary browser scripting or persistent browsing.
- No universal guarantee that remote GET requests are side-effect free.
- No external browser-agent platform.

#### Expected completion evidence

- Recorded acceptance demonstration: A live page from an explicitly approved test origin is inspected and produces a receipt with target, redirect chain, image/profile identity and observation timestamp.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Enforced egress
- Browser trust boundary
- Credential absence/isolation
- Truthful read-only limits

#### Source evidence pointers

- workbench_payload.py:browser.screenshot currently sanitized static HTML with script/network disabled
- workbench_sandbox.py existing offline resource/isolation verification
- provider_egress.py current approved outbound-request boundary
- tool_registry.py current http.read exact-target scope

## CAP-04

### Export native Markdown deliveries to genuine PDF and DOCX

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Generate optional downloadable PDF and DOCX artifacts from an existing immutable native document delivery using deterministic sandbox profiles and explicit provenance.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [DEL-02](tasks-P2.md#del-02)
- [TOOL-02](tasks-P2.md#tool-02)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C4](CONTRACTS.md) (section C4)
- [C6](CONTRACTS.md) (section C6)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/task_work_reports.py`
- `scripts/workbench_sandbox.py`
- `scripts/workbench_payload.py`
- `docker/workbench/Dockerfile`
- `apps/api/agentic_company/artifact_parsers.py`

#### Existing write paths

- `scripts/workbench_payload.py`
- `scripts/workbench_sandbox.py`
- `docker/workbench/Dockerfile`
- `apps/api/agentic_company/managed_artifacts.py`

#### Proposed new paths

- `scripts/delivery_export_profile.py` (proposed)
- `scripts/tests/test_delivery_export_profile.py` (proposed)
- `apps/api/agentic_company/delivery_exports.py` (proposed)
- `apps/api/tests/test_delivery_exports.py` (proposed)

#### Exclusive lock keys

- `artifact-download-contract`
- `db-schema`
- `delivery-export-contract`
- `deployment`
- `file:apps/api/agentic_company/delivery_exports.py`
- `file:apps/api/agentic_company/managed_artifacts.py`
- `file:apps/api/tests/test_delivery_exports.py`
- `file:docker/workbench/Dockerfile`
- `file:scripts/delivery_export_profile.py`
- `file:scripts/tests/test_delivery_export_profile.py`
- `file:scripts/workbench_payload.py`
- `file:scripts/workbench_sandbox.py`
- `workbench-runner`

#### Implementation steps

- Define a bounded supported Markdown AST subset (headings, paragraphs, lists, tables, links, code and local bundled assets) and fixed versioned renderer/font profiles; choose and pin compatible PDF/DOCX generation libraries in the build, not at run time.
- Read an exact authorized delivered Markdown version and render offline with no script execution, remote asset fetch, external entity expansion or arbitrary filesystem access.
- Produce actual PDF and OOXML DOCX bytes; normalize timestamp/metadata fields where needed for reproducibility and bind receipt to source hash, export profile/version, format and output hash.
- Store/export through DEL-01/managed artifact visibility rules, preserving the source draft/review state; export does not mean approval.
- Verify generated files can be parsed/opened and visually check representative pages for tables, code, Unicode, clipping and page breaks.

#### Acceptance criteria

- Both downloads are genuine parseable PDF/DOCX, not renamed Markdown or placeholder links.
- Same source and pinned profile produces the documented deterministic output/metadata behavior.
- Export receipt traces back to the exact delivered version and citations.
- Unauthorized/revoked source cannot be exported or downloaded through a stale link.
- Representative long/table/Unicode examples render readably.

#### Failure cases

- External image/font/link attempts a network fetch.
- Raw HTML/script or XML entity payload.
- Oversized table/document or output.
- Missing bundled font or failed converter.
- Source changes/revokes during export.
- Corrupt file signature/archive.
- Repeated export request creates conflicting versions.

#### Required validation gates

- api-unit
- api-scope
- docker
- docs

#### Out of scope

- No web-based third-party document service.
- No full rich-text document editor.
- No macros, embedded executable objects or remote templates.
- No claim that export verifies factual correctness or approves publication.
- No unlimited arbitrary Markdown/HTML compatibility.

#### Expected completion evidence

- Recorded acceptance demonstration: Both downloads are genuine parseable PDF/DOCX, not renamed Markdown or placeholder links.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Genuine format output
- Rendering isolation
- Source/review provenance
- Repeatability and visual quality

#### Source evidence pointers

- managed_artifacts.py:verified_content/visible_artifact scoped immutable storage
- task_work_reports.py existing artifact-referenced work records
- workbench_sandbox.py deterministic bounded runner/receipt pattern
- artifact_parsers.py existing parsing boundary; PDF/DOCX generation is proposed, not claimed already present

## TOOL-03

### Add one reviewed deterministic execution profile

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | senior-review |

**Objective:** Expand native Workbench capability through one explicit command/test profile with fixed inputs and limits.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [TOOL-02](tasks-P2.md#tool-02)
- [RUN-05](tasks-P2.md#run-05)
- [DEL-06](tasks-P2.md#del-06)

#### Contracts

- [C4](CONTRACTS.md) (section C4)
- [C6](CONTRACTS.md) (section C6)

#### Read paths

- `scripts/workbench_sandbox.py`
- `scripts/workbench_payload.py`
- `scripts/functional_qa_sandbox.py`
- `apps/api/agentic_company/task_qa_gate.py`

#### Existing write paths

- `scripts/workbench_payload.py`
- `scripts/workbench_sandbox.py`

#### Proposed new paths

- `scripts/tests/test_workbench_profile_v2.py` (proposed)

#### Exclusive lock keys

- `file:scripts/tests/test_workbench_profile_v2.py`
- `file:scripts/workbench_payload.py`
- `file:scripts/workbench_sandbox.py`
- `sandbox-profile-contract`
- `workbench-runner`

#### Implementation steps

- Choose one valuable deterministic capability from the agreed product journey; record its threat model and exact command contract.
- Use fixed argument/schema validation, immutable image profile, explicit input roots and finite resources.
- Produce a bounded artifact and verifiable receipt; preserve current two profiles.
- Add runner integration tests for the actual isolation boundaries.

#### Acceptance criteria

- Approved profile completes its one declared task and reports exact inputs/outputs.
- No model text is concatenated into a shell command.
- Network, filesystem, time and process restrictions are verified before launch.

#### Failure cases

- Shell metacharacter injection.
- Symlink/path escape.
- Unexpected child process growth.
- Oversized output.
- Network attempt.
- Wrong image/profile.

#### Required validation gates

- api-unit
- docker
- docs

#### Out of scope

- No unrestricted terminal.
- No package installation.
- No live authenticated browser or production deployment.

#### Expected completion evidence

- Recorded acceptance demonstration: Approved profile completes its one declared task and reports exact inputs/outputs.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Executor security
- Scope containment
- Trusted receipt

#### Source evidence pointers

- workbench_sandbox.py:create_args/verified_controls
- functional_qa_sandbox.py:docker_command/snapshot
- workbench_payload.py:PROFILES

## TOOL-04

### Invoke one optional read-only MCP tool under native grants

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | standard |

**Objective:** Extend the native capability ecosystem through MCP without outsourcing native agent orchestration.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [TOOL-01](tasks-P2.md#tool-01)
- [RUN-03](tasks-P2.md#run-03)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/mcp_registry.py`
- `apps/api/agentic_company/tool_registry.py`
- `apps/api/agentic_company/tool_invocation.py`
- `apps/api/agentic_company/provider_egress.py`

#### Existing write paths

- `apps/api/agentic_company/mcp_registry.py`
- `apps/api/agentic_company/tool_registry.py`
- `apps/api/agentic_company/tool_invocation.py`
- `apps/api/tests/test_mcp_registry.py`

#### Proposed new paths

- `apps/api/agentic_company/mcp_read_invocation.py` (proposed)
- `apps/api/tests/test_mcp_read_invocation.py` (proposed)

#### Exclusive lock keys

- `capability-registry`
- `db-schema`
- `file:apps/api/agentic_company/mcp_read_invocation.py`
- `file:apps/api/agentic_company/mcp_registry.py`
- `file:apps/api/agentic_company/tool_invocation.py`
- `file:apps/api/agentic_company/tool_registry.py`
- `file:apps/api/tests/test_mcp_read_invocation.py`
- `file:apps/api/tests/test_mcp_registry.py`
- `mcp-invocation-contract`
- `tool-registry`

#### Implementation steps

- Verify the current official MCP protocol and supported transport; retain the existing discovery compatibility contract.
- Pin server/catalog/tool schema identity and validate a bounded supported schema subset.
- Admit one explicitly classified read capability and record a native invocation receipt.
- Recheck endpoint approval/server state/catalog revision before use and replay.

#### Acceptance criteria

- One approved stateless read tool returns a bounded verifiable result in a native run.
- Discovery alone never grants invocation permission.
- Core native research and document journeys still work with no MCP server installed.

#### Failure cases

- Schema/catalog changed.
- Untrusted read-only annotation masks an effect.
- SSRF/redirect.
- Stateful session unsupported.
- Oversized/malicious tool result.
- Ambiguous timeout.

#### Required validation gates

- api-unit
- api-scope
- docs

#### Out of scope

- No remote writes.
- No automatic plugin installation.
- No mandatory third-party agent runtime.

#### Expected completion evidence

- Recorded acceptance demonstration: One approved stateless read tool returns a bounded verifiable result in a native run.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Protocol correctness
- Remote metadata trust
- Authorization parity

#### Source evidence pointers

- mcp_registry.py:mcp_request/discover_catalog
- tool_invocation.py:invoke_workspace_read
- test_mcp_registry.py:test_stateless_catalog_exchange_and_failed_refresh_keep_saved_revision

## TOOL-05

### Apply the external-operation pattern to a second bounded effect

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P4 | P2 | M | senior-review |

**Objective:** Prove reuse of exact reviewed external effects with one second real operation selected by the product plan.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [RUN-02](tasks-P2.md#run-02)
- [RUN-05](tasks-P2.md#run-05)
- [DEL-01](tasks-P2.md#del-01)

#### Contracts

- [C4](CONTRACTS.md) (section C4)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/external_operations.py`
- `apps/api/agentic_company/external_operation_worker.py`
- `apps/api/agentic_company/draft_label_target.py`
- `apps/api/agentic_company/external_operation_models.py`

#### Existing write paths

- `apps/api/agentic_company/external_operations.py`
- `apps/api/agentic_company/external_operation_worker.py`
- `apps/api/tests/test_external_operations.py`

#### Proposed new paths

- `apps/api/agentic_company/external_target_contract.py` (proposed)

#### Exclusive lock keys

- `db-schema`
- `external-effect-contract`
- `external-operation-worker`
- `file:apps/api/agentic_company/external_operation_worker.py`
- `file:apps/api/agentic_company/external_operations.py`
- `file:apps/api/agentic_company/external_target_contract.py`
- `file:apps/api/tests/test_external_operations.py`

#### Implementation steps

- Name the second operation and verify its provider contract before introducing abstraction.
- Extract only shared proposal/digest/review/dispatch/readback behavior; keep target-specific conditional semantics explicit.
- Bind scope, reviewer authority, exact payload and target version; expose readback and unknown reconciliation.
- Use synthetic target integration to prove crash/disconnect/revision conflict behavior.
- Proposed path qualification for apps/api/agentic_company/external_target_contract.py: proposed; specialize for the selected operation. Reuse an existing equivalent when present at the execution revision.

#### Acceptance criteria

- Second operation has concrete reviewable preview and target-bound approval.
- A response lost after send does not cause an automatic repeated write.
- Verification clearly states what remote evidence establishes and what remains unknown.

#### Failure cases

- Reviewer or Project authority expires.
- Target revision changed.
- Write succeeds then disconnects.
- Idempotency key rejected.
- Readback inconclusive.
- Credential missing or leaked.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No generic unrestricted write tool.
- No exactly-once remote guarantee.
- No automatic production deployment or messaging.

#### Expected completion evidence

- Recorded acceptance demonstration: Second operation has concrete reviewable preview and target-bound approval.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Side-effect semantics
- At-most-once send policy
- Independent target-bound review

#### Source evidence pointers

- external_operations.py:proposal_digest/verify_scope/verify_approval
- external_operation_worker.py:process_one/recover_one
- test_external_operations.py:test_durable_operation_at_most_once_with_readback
