# P3 — Complete the daily workspace

Generated from [backlog.json](backlog.json). See the [task index](TASKS.md) and [handoff](HANDOFF.md).

## GATE-03

### Verify the coherent daily collaborative workspace

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P0 | M | senior-review |

**Objective:** Team, Agent Studio, human membership, scoped discussion, Knowledge/Memory and review work together through ordinary routes.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-02](tasks-P2.md#gate-02)
- [UX-17](tasks-P3.md#ux-17)
- [UX-18](tasks-P3.md#ux-18)
- [UX-19](tasks-P3.md#ux-19)
- [UX-20](tasks-P3.md#ux-20)
- [UX-21](tasks-P3.md#ux-21)
- [UX-22](tasks-P3.md#ux-22)
- [ORG-02](tasks-P3.md#org-02)
- [ORG-03](tasks-P3.md#org-03)
- [ORG-04](tasks-P3.md#org-04)
- [ORG-05](tasks-P3.md#org-05)
- [ORG-06](tasks-P3.md#org-06)
- [KNW-01](tasks-P3.md#knw-01)
- [KNW-02](tasks-P3.md#knw-02)
- [KNW-03](tasks-P3.md#knw-03)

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

- `docs/acceptance/gate-03.md` (proposed)

#### Exclusive lock keys

- `file:docs/acceptance/gate-03.md`
- `milestone-evidence`
- `plan-catalog`

#### Implementation steps

- Exercise native preset/setup/test, human invite/member controls, task discussion and work/source/output search with appropriate roles.
- Verify privacy, revocation, source lifecycle and citations across navigation and return flows.
- Inspect full populated/error/empty/denied journeys against the fixed visual target; keep fixture identity coverage distinct from real IdP acceptance.

#### Acceptance criteria

- All P3 cards and GATE-02 have accepted evidence.
- People, Agent profiles and execution states are distinguishable.
- Shared work does not expose private Assistant content.
- Search/citations/downloads recheck current visibility.

#### Failure cases

- Cross-user workspace leakage.
- Invitation accepted by wrong identity.
- Source revoked but old snippet still visible.
- Independent screens look correct but composition loses context.

#### Required validation gates

- plan
- api-unit
- api-scope
- postgres
- web
- browser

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

- docs/plan/ROADMAP.md:GATE-03 milestone result
- docs/plan/VALIDATION.md required evidence categories
- All explicit P3 predecessor cards and prior gate records

## UX-18

### Create native Agent Studio on existing scoped route

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P0 | M | standard |

**Objective:** Organize native Role/Model/Skills/Knowledge/Tools/Test using current saved binding/grant contracts. Reproducible test receipts depend on native evaluation owner; do not claim a test exists from configuration alone.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-17](tasks-P3.md#ux-17)
- [UX-08](tasks-P2.md#ux-08)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C5](CONTRACTS.md) (section C5)
- [C6](CONTRACTS.md) (section C6)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/AgentDetail.tsx`
- `apps/web/src/AgentConfiguration.tsx`
- `apps/web/src/AgentModelAssignment.tsx`
- `apps/web/src/AgentKnowledgePolicyPanel.tsx`
- `apps/web/src/ToolGrantsPanel.tsx`
- `apps/web/src/routes.ts`
- `docs/design/REDESIGN.md`
- `apps/web/src/AgentDetail.css`
- `apps/web/src/OrganizationPanel.css`

#### Existing write paths

- `apps/web/src/AgentDetail.tsx`
- `apps/web/src/AgentConfiguration.tsx`
- `apps/web/src/AgentModelAssignment.tsx`
- `apps/web/src/AgentKnowledgePolicyPanel.tsx`
- `apps/web/src/ToolGrantsPanel.tsx`
- `apps/web/src/AgentDetail.css`
- `apps/web/src/OrganizationPanel.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/AgentConfiguration.tsx`
- `file:apps/web/src/AgentDetail.css`
- `file:apps/web/src/AgentDetail.tsx`
- `file:apps/web/src/AgentKnowledgePolicyPanel.tsx`
- `file:apps/web/src/AgentModelAssignment.tsx`
- `file:apps/web/src/OrganizationPanel.css`
- `file:apps/web/src/ToolGrantsPanel.tsx`
- `web-team`

#### Implementation steps

- Expose purpose-based sections and saved/unsaved state in the agent profile.
- Reuse model assignment, policy and grants with current revision checks.
- Open a bounded real native test conversation with recipient, cost and source scope stated.

#### Acceptance criteria

- Disabled agent cannot appear execution-ready.
- Redacted user sees actionable setup explanation.
- Revoked grant affects next preflight; test identifies actual model/skill/context/tool versions when recorded.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Unsaved edit during navigation
- Model binding removed
- Expired grant
- No budget
- Readiness unavailable

#### Required validation gates

- web
- browser
- api-unit

#### Out of scope

- Second agent configuration store
- External runtime selection
- Claiming universal competence from one test

#### Expected completion evidence

- Normal path: /workspaces/{wid}/team -> /team/agents/{aid} -> /team/agents/{aid}/configuration -> bounded native test conversation.
- Model assignment smoke
- Tool-grant payload tests
- Bounded native test conversation receipt
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Configuration versus execution
- Action-specific capability
- Version identity

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/AgentDetail.tsx
- Audited source entry point: apps/web/src/AgentConfiguration.tsx

## UX-22

### Verify coherent native journey and visual acceptance

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P0 | M | senior-review |

**Objective:** Verify normal production-React journeys and distinguish visual/fixture evidence from live native service proof. Live model, Docker and real worker cases depend on backend release gates and an explicitly configured test environment.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-03](tasks-P1.md#ux-03)
- [UX-05](tasks-P1.md#ux-05)
- [UX-06](tasks-P1.md#ux-06)
- [UX-07](tasks-P1.md#ux-07)
- [UX-08](tasks-P2.md#ux-08)
- [UX-09](tasks-P1.md#ux-09)
- [UX-10](tasks-P2.md#ux-10)
- [UX-11](tasks-P2.md#ux-11)
- [UX-12](tasks-P2.md#ux-12)
- [UX-13](tasks-P2.md#ux-13)
- [UX-14](tasks-P2.md#ux-14)
- [UX-15](tasks-P2.md#ux-15)
- [UX-16](tasks-P2.md#ux-16)
- [UX-17](tasks-P3.md#ux-17)
- [UX-18](tasks-P3.md#ux-18)
- [UX-19](tasks-P3.md#ux-19)
- [UX-20](tasks-P3.md#ux-20)
- [UX-21](tasks-P3.md#ux-21)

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

- `AGENTS.md`
- `DESIGN.md`
- `scripts/ux1_acceptance_suite.py`
- `scripts/ux1_fixture_catalog.py`
- `docs/design/IMPLEMENTATION.md`
- `docs/design/REDESIGN.md`

#### Existing write paths

- `docs/design/IMPLEMENTATION.md`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:docs/design/IMPLEMENTATION.md`
- `release-ux-evidence`

#### Implementation steps

- Run keyless task, native Assistant, Mission output/review, specialist setup, source revocation and unknown-run recovery paths.
- Capture matching populated/failure fixtures in both themes and laptop/narrow widths; review keyboard/zoom/mixed content.
- Record complete suite results plus genuine provider/tool/restart evidence separately and observe representative users without inventing metrics.

#### Acceptance criteria

- Users can identify next action, complete the assigned task and explain its actual result.
- All required release cases are executed or explicitly block release; skipped cases are not pass.
- Visual attractiveness and task completion are evaluated separately.

#### Failure cases

- Provider unavailable
- Worker missing
- Partial suite run
- Design-only preview mistaken for production
- User cannot find next step

#### Required validation gates

- web
- browser
- api-unit
- api-scope
- postgres
- docker
- live-model
- docs
- plan

#### Out of scope

- Full-suite rerun on every trivial style edit
- Unsubstantiated usability percentages
- Calling fake fixtures native integration

#### Expected completion evidence

- Exact revision and environment
- Full suite report with mode
- Same-fixture screenshot set
- Real provider/tool receipts
- User-observation notes
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Product coherence
- Evidence boundaries
- Native completeness

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: scripts/ux1_acceptance_suite.py
- Audited source entry point: scripts/ux1_fixture_catalog.py

## KNW-01

### Expand the existing retrieval quality benchmark

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Measure authorized source retrieval and citation quality before changing search architecture.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [CTX-01](tasks-P2.md#ctx-01)

#### Contracts

- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `scripts/knowledge_benchmark.py`
- `scripts/evaluations/knowledge_lexical_v1.json`
- `scripts/tests/test_knowledge_benchmark.py`
- `apps/api/agentic_company/knowledge_search.py`
- `apps/api/agentic_company/knowledge_citations.py`
- `apps/api/tests/test_knowledge_search.py`

#### Existing write paths

- `scripts/knowledge_benchmark.py`
- `scripts/evaluations/knowledge_lexical_v1.json`
- `scripts/tests/test_knowledge_benchmark.py`

#### Proposed new paths

- `scripts/evaluations/knowledge_retrieval_v2.json` (proposed)

#### Exclusive lock keys

- `file:scripts/evaluations/knowledge_lexical_v1.json`
- `file:scripts/evaluations/knowledge_retrieval_v2.json`
- `file:scripts/knowledge_benchmark.py`
- `file:scripts/tests/test_knowledge_benchmark.py`
- `retrieval-evaluation-suite`

#### Implementation steps

- Preserve current lexical benchmark and add versioned synthetic cases for exact identifiers, paraphrases, multi-source requests, stale revisions and denied scope.
- Define relevance/citation-span/authorized-recall metrics and explicit corpus/query versions; separate retrieval mechanics from model-answer quality.
- Report executed/skipped cases and bounded query cost/latency with no fabricated scale claim.
- Use results to choose targeted lexical/index improvements; require a measured benefit before proposing embeddings or a new database.

#### Acceptance criteria

- Benchmark catches unauthorized, stale or incorrect citation results even if their text is relevant.
- Same source/query version gives reproducible mechanics scores.
- Current baseline and proposed change can be compared without replacing the corpus silently.

#### Failure cases

- Hidden/private hit boosts recall score.
- Exact identifier boundary lost.
- Old source revision returned.
- All-skipped run labeled pass.
- Fixture answer leakage.

#### Required validation gates

- api-unit
- api-scope
- docs

#### Out of scope

- No vector database by default.
- No live private corpus in public fixtures.
- No benchmark claiming general model intelligence.

#### Expected completion evidence

- Recorded acceptance demonstration: Benchmark catches unauthorized, stale or incorrect citation results even if their text is relevant.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Meaningful evaluation
- Scope-first quality
- Reproducibility

#### Source evidence pointers

- knowledge_benchmark.py and knowledge_lexical_v1.json already exist
- knowledge_search.py bounded lexical/fallback retrieval
- knowledge_citations.py exact citation checks

## KNW-02

### Complete bounded ingestion and source lifecycle behavior

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Connect existing import jobs, immutable revisions, indexing and revocation into a clear bounded lifecycle with durable failure recovery.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [KNW-01](tasks-P3.md#knw-01)
- [CTX-01](tasks-P2.md#ctx-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C7](CONTRACTS.md) (section C7)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/knowledge_import_jobs.py`
- `apps/api/agentic_company/knowledge_sources.py`
- `apps/api/agentic_company/knowledge_index.py`
- `apps/api/agentic_company/knowledge_lifecycle.py`
- `apps/api/agentic_company/artifact_parsers.py`
- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/tests/test_knowledge_import_jobs.py`
- `apps/api/tests/test_knowledge_lifecycle.py`

#### Existing write paths

- `apps/api/agentic_company/knowledge_import_jobs.py`
- `apps/api/agentic_company/knowledge_lifecycle.py`
- `apps/api/agentic_company/knowledge_index.py`
- `apps/api/tests/test_knowledge_import_jobs.py`
- `apps/api/tests/test_knowledge_lifecycle.py`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/api/agentic_company/knowledge_import_jobs.py`
- `file:apps/api/agentic_company/knowledge_index.py`
- `file:apps/api/agentic_company/knowledge_lifecycle.py`
- `file:apps/api/tests/test_knowledge_import_jobs.py`
- `file:apps/api/tests/test_knowledge_lifecycle.py`
- `knowledge-derived-index`
- `knowledge-ingestion`

#### Implementation steps

- Trace current upload/import/parse/index/current-revision boundaries; implement only missing progress/recovery behavior established by the card preflight.
- Enforce per-file/job/workspace input limits and supported MIME/parser profiles before expensive processing.
- Commit successful revision and derived index coherently; keep prior valid revision if replacement import fails.
- Recheck owner/project access before finish and remove revoked sources from future search/context, with exact lifecycle evidence.

#### Acceptance criteria

- Import exposes queued/running/ready/failed/cancelled states tied to real jobs.
- Failed replacement preserves the prior valid source.
- Duplicate job/restart does not invent duplicate current revisions.
- Revoked content is unavailable to later search and context assembly.

#### Failure cases

- Malformed/decompression-bomb file.
- Parser timeout or oversized output.
- Worker crashes before/after index finalize.
- Access revoked mid-import.
- Source revision changed concurrently.
- Stale derived chunks.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No arbitrary crawler.
- No unsupported document formats by extension alone.
- No unbounded extraction or silent auto-sharing.

#### Expected completion evidence

- Recorded acceptance demonstration: Import exposes queued/running/ready/failed/cancelled states tied to real jobs.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Lifecycle durability
- Parser resource bounds
- Index-authority consistency

#### Source evidence pointers

- knowledge_import_jobs.py:_claim/_finish/process_one_import
- knowledge_index.py:replace_current_chunks
- knowledge_lifecycle.py current revision/revocation logic

## KNW-03

### Search permitted work outputs and knowledge through one bounded query

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Provide an authorized federated search projection over existing work/source/output services without widening visibility or inventing global totals.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [KNW-01](tasks-P3.md#knw-01)
- [KNW-02](tasks-P3.md#knw-02)
- [DEL-01](tasks-P2.md#del-01)
- [API-02](tasks-P1.md#api-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C4](CONTRACTS.md) (section C4)
- [C7](CONTRACTS.md) (section C7)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/knowledge_search.py`
- `apps/api/agentic_company/memory_search.py`
- `apps/api/agentic_company/task_inbox.py`
- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/project_scope.py`
- `apps/api/agentic_company/authorized_routes.py`

#### Existing write paths

- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/authorized_routes.py`

#### Proposed new paths

- `apps/api/agentic_company/workspace_search.py` (proposed)
- `apps/api/tests/test_workspace_search.py` (proposed)

#### Exclusive lock keys

- `auth-route-registry`
- `federated-search-contract`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/agentic_company/workspace_search.py`
- `file:apps/api/tests/test_workspace_search.py`

#### Implementation steps

- Freeze allowlisted result kinds and stable typed reference shape; initially use current Tasks, Knowledge and delivered output services.
- Apply each service's actor/project/private access rules before ranking, snippets or counts.
- Bound query/candidate/result sizes and pagination; expose partial coverage and unavailable indexes honestly.
- Resolve result references through current safe routes and reauthorize detail/download; private conversation search remains out unless explicitly added under owner policy.

#### Acceptance criteria

- One query finds authorized work and exact source/output revisions with clear type labels.
- No inaccessible title/count/snippet is exposed.
- Result navigation rechecks current access and handles revoked/deleted records.
- Existing search semantics remain usable independently.

#### Failure cases

- Cross-workspace result injection.
- Private memory/conversation surfaced to workspace member.
- Stale index citation.
- Pagination cursor reused under another scope.
- Query expands to unbounded scans.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No global cross-account search.
- No new external search service.
- No vector database requirement.
- No arbitrary redirect URLs in results.

#### Expected completion evidence

- Recorded acceptance demonstration: One query finds authorized work and exact source/output revisions with clear type labels.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- ACL before ranking
- Bounded coverage
- Exact result identity

#### Source evidence pointers

- knowledge_search.py:search_visible_knowledge
- memory_search.py:search_visible_memory exact owner filtering
- task_inbox.py scoped work projection
- managed_artifacts.py:visible_artifact

## ORG-02

### Add scoped discussion records linked to work

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Support human collaboration on Tasks/Missions with durable comments and authorized output references, without converting private Assistant threads into shared discussion.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [DEL-01](tasks-P2.md#del-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C4](CONTRACTS.md) (section C4)
- [C7](CONTRACTS.md) (section C7)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/mission_tasks.py`
- `apps/api/agentic_company/project_scope.py`
- `apps/api/agentic_company/conversations.py`
- `apps/api/agentic_company/managed_artifacts.py`
- `apps/api/agentic_company/authorized_routes.py`

#### Existing write paths

- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/web/src/TaskDiscussion.tsx`

#### Proposed new paths

- `apps/api/agentic_company/work_discussion.py` (proposed)
- `apps/api/agentic_company/work_discussion_models.py` (proposed)
- `apps/api/tests/test_work_discussions.py` (proposed)
- `scripts/smoke_work_discussion_browser.py` (proposed)

#### Exclusive lock keys

- `auth-route-registry`
- `db-schema`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/agentic_company/work_discussion_models.py`
- `file:apps/api/agentic_company/work_discussion.py`
- `file:apps/api/tests/test_work_discussions.py`
- `work-discussion-contract`
- `file:scripts/smoke_work_discussion_browser.py`
- `file:apps/web/src/TaskDiscussion.tsx`

#### Implementation steps

- Define workspace/work-scoped human discussion identity, stable cursor and comment version/idempotency semantics.
- Implement bounded comment create/read/edit or tombstone lifecycle with actor/current work visibility checks.
- Validate referenced artifacts/outputs at write and read; keep private conversation content inaccessible unless separately shared through supported operation.
- Record comment provenance and edit/tombstone history without giving comments execution or approval authority.

#### Acceptance criteria

- Authorized collaborators can discuss one work item and open permitted linked outputs.
- Private Assistant history is not copied or made visible automatically.
- Repeated submit creates one comment; changed body under same identity conflicts.

#### Failure cases

- Cross-workspace work/artifact link.
- Membership/project access revoked.
- Unbounded or active HTML content.
- Edit somebody else's comment.
- Deleted work or stale comment version.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No social chat platform.
- No external Slack/email integration.
- No model run triggered by an ordinary comment.

#### Expected completion evidence

- Recorded acceptance demonstration: Authorized collaborators can discuss one work item and open permitted linked outputs.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Shared versus private boundary
- Comment ownership
- Linked-content ACL

#### Source evidence pointers

- conversations.py existing private ownership boundary
- project_scope.py current scope validation
- managed_artifacts.py authorized artifact references

## ORG-03

### Show work discussion beside its task or mission

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Make scoped human discussion usable inside existing work inspectors with clear authorship, retained drafts and linked evidence.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [ORG-02](tasks-P3.md#org-02)
- [UX-12](tasks-P2.md#ux-12)
- [UX-14](tasks-P2.md#ux-14)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/web/src/ManualTasks.tsx`
- `apps/web/src/MissionTaskBoard.tsx`
- `apps/web/src/MissionsPanel.tsx`
- `apps/web/src/api.ts`
- `apps/web/src/routes.ts`
- `apps/web/src/Access.tsx`

#### Existing write paths

- `apps/web/src/ManualTasks.tsx`
- `apps/web/src/MissionTaskBoard.tsx`
- `apps/web/src/MissionsPanel.tsx`
- `apps/web/src/api.ts`

#### Proposed new paths

- `apps/web/src/WorkDiscussionPanel.tsx` (proposed)
- `apps/web/src/WorkDiscussionPanel.css` (proposed)
- `apps/web/tests/work-discussion.test.mjs` (proposed)

#### Exclusive lock keys

- `api-client`
- `file:apps/web/src/ManualTasks.tsx`
- `file:apps/web/src/MissionTaskBoard.tsx`
- `file:apps/web/src/MissionsPanel.tsx`
- `file:apps/web/src/WorkDiscussionPanel.css`
- `file:apps/web/src/WorkDiscussionPanel.tsx`
- `file:apps/web/src/api.ts`
- `file:apps/web/tests/work-discussion.test.mjs`
- `web-mission`
- `web-work`

#### Implementation steps

- Integrate ORG-02 within task/mission detail rather than a new primary destination.
- Render author/time/edited state and safe linked output references; paginate with stable cursor.
- Preserve unsent draft on retry/navigation as allowed by scope; use clear shared-work visibility copy.
- Cover empty/loading/error/denied/stale edit states and keyboard/focus return.

#### Acceptance criteria

- User posts and follows a comment from actual work route without losing inspector context.
- Comment cannot look like an Agent execution result or review approval.
- Permission revocation removes unavailable content promptly.
- Narrow layout and keyboard interactions remain usable.

#### Failure cases

- Double submit.
- Workspace switch leaves previous comment/draft visible.
- Fetch completes after route changes.
- Output link becomes unavailable.
- Stale edit conflict.

#### Required validation gates

- web
- browser
- api-scope

#### Out of scope

- No new top-level chat navigation.
- No fake activity messages.
- No external communication sending.

#### Expected completion evidence

- Recorded acceptance demonstration: User posts and follows a comment from actual work route without losing inspector context.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Context retention
- Authorship clarity
- Actual backend use

#### Source evidence pointers

- ManualTasks.tsx/MissionTaskBoard.tsx existing work surfaces
- MissionsPanel.tsx current mission detail
- ORG-02 scoped discussion contract

## ORG-04

### Implement an authenticated invitation lifecycle

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | senior-review |

**Objective:** Extend current OIDC workspace grants with finite, revocable, single-use invitations while retaining existing administrator membership controls.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/security.py`
- `apps/api/agentic_company/security_models.py`
- `apps/api/agentic_company/oidc.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/tests/test_security.py`

#### Existing write paths

- `apps/api/agentic_company/security.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/workspace_lifecycle.py`
- `apps/api/agentic_company/db_role_policy.py`
- `apps/api/migrations/env.py`

#### Proposed new paths

- `apps/api/agentic_company/workspace_invitations.py` (proposed)
- `apps/api/agentic_company/workspace_invitation_models.py` (proposed)
- `apps/api/tests/test_workspace_invitations.py` (proposed)
- `apps/api/migrations/versions/0105_workspace_invitations.py` (proposed)

#### Exclusive lock keys

- `auth-route-registry`
- `db-schema`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/security.py`
- `file:apps/api/agentic_company/workspace_invitation_models.py`
- `file:apps/api/agentic_company/workspace_invitations.py`
- `file:apps/api/tests/test_workspace_invitations.py`
- `membership-authority`
- `file:apps/api/agentic_company/workspace_lifecycle.py`
- `file:apps/api/agentic_company/db_role_policy.py`
- `file:apps/api/migrations/env.py`
- `file:apps/api/migrations/versions/0105_workspace_invitations.py`

#### Implementation steps

- Freeze invitation target identity, allowed role, expiry, hashed token and idempotency/acceptance policy against existing issuer-subject membership model.
- Create/revoke invitation under administrator authority; return a shareable link without sending any message.
- Require authenticated intended identity at acceptance and atomically consume invitation plus create current role grant; email matching is allowed only when identity policy provides a trusted verified claim.
- Preserve direct member administration and local mode; audit create/revoke/accept without exposing token secrets.

#### Acceptance criteria

- One valid invitation grants only its reviewed workspace/role to the intended authenticated identity.
- Expired/revoked/used invitation cannot be accepted again.
- Duplicate accept race results in one membership transition.
- No outbound email/Slack service is necessary.

#### Failure cases

- Token theft by different authenticated subject.
- Unverified email treated as identity proof.
- Admin revoked before acceptance.
- Role escalation or foreign workspace.
- Token/replay leak in logs.
- Platform-admin versus workspace-admin edge.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No public SaaS signup.
- No enterprise directory sync.
- No sending invitations through external tools.
- No bypass of OIDC login or existing role restrictions.

#### Expected completion evidence

- Recorded acceptance demonstration: One valid invitation grants only its reviewed workspace/role to the intended authenticated identity.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Identity binding
- Single-use transaction
- Audit secrecy
- Revocation

#### Source evidence pointers

- security.py:principal_id/allowed/role and existing members routes
- security_models.py:WorkspaceMemberRow/SecurityAuditRow
- authorized_routes.py explicit members admin policy

## ORG-05

### Present member and invitation management in the current workspace UI

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Make human access management comprehensible beside native Agent configuration without conflating humans and Agent profiles.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [ORG-04](tasks-P3.md#org-04)
- [UX-17](tasks-P3.md#ux-17)
- [UX-21](tasks-P3.md#ux-21)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C5](CONTRACTS.md) (section C5)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/web/src/WorkspaceAdministration.tsx`
- `apps/web/src/WorkspaceAdministration.css`
- `apps/web/src/OrganizationPanel.tsx`
- `apps/web/src/api.ts`
- `apps/web/src/Access.tsx`

#### Existing write paths

- `apps/web/src/WorkspaceAdministration.tsx`
- `apps/web/src/WorkspaceAdministration.css`
- `apps/web/src/api.ts`
- `apps/web/src/main.tsx`

#### Proposed new paths

- `apps/web/src/WorkspaceInvitations.tsx` (proposed)
- `apps/web/tests/workspace-membership.test.mjs` (proposed)

#### Exclusive lock keys

- `api-client`
- `file:apps/web/src/WorkspaceAdministration.css`
- `file:apps/web/src/WorkspaceAdministration.tsx`
- `file:apps/web/src/WorkspaceInvitations.tsx`
- `file:apps/web/src/api.ts`
- `file:apps/web/tests/workspace-membership.test.mjs`
- `web-settings`
- `web-team`
- `file:apps/web/src/main.tsx`

#### Implementation steps

- Reuse existing member role descriptions and administrator entry point; distinguish people from native Agent profiles.
- Add invitation create/copy/revoke and pending/expired/accepted states using ORG-04.
- Explain role effects and current access; never expose invitation tokens in general member listings.
- Cover local-mode explanation, admin denial, stale grant and changed-session states.

#### Acceptance criteria

- Administrator can review current members and prepare/copy/revoke a precise invitation.
- Non-admin users cannot manipulate hidden controls or see private invitation details.
- Role change feedback comes from server result and remains accurate after refresh.
- Keyboard and narrow-layout behavior are verified.

#### Failure cases

- Admin permission removed while form open.
- Role update conflict.
- Expired invitation link.
- User confuses Agent role with human permission.
- Sensitive invitation URL persists in broad UI state.

#### Required validation gates

- web
- browser
- api-scope

#### Out of scope

- No external send action.
- No new identity provider.
- No misleading local-mode multi-user control.

#### Expected completion evidence

- Recorded acceptance demonstration: Administrator can review current members and prepare/copy/revoke a precise invitation.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Human versus Agent identity
- Role clarity
- Secret exposure

#### Source evidence pointers

- WorkspaceAdministration.tsx existing members/admin UI
- Access.tsx existing authority-based action wrappers
- ORG-04 invitation contract

## ORG-06

### Run a bounded native Agent test session

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Let an owner test configured native behavior against a small synthetic prompt and see actual cost/context/result without granting production effects.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [API-01](tasks-P1.md#api-01)
- [RUN-02](tasks-P2.md#run-02)
- [RUN-07](tasks-P2.md#run-07)
- [CTX-01](tasks-P2.md#ctx-01)
- [UX-18](tasks-P3.md#ux-18)

#### Contracts

- [C3](CONTRACTS.md) (section C3)
- [C5](CONTRACTS.md) (section C5)
- [C6](CONTRACTS.md) (section C6)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `apps/api/agentic_company/conversation_turns.py`
- `apps/api/agentic_company/chat_run_preparation.py`
- `apps/api/agentic_company/run_inspection.py`
- `apps/web/src/OrganizationPanel.tsx`
- `apps/web/src/ConversationReadiness.tsx`
- `apps/web/src/api.ts`

#### Existing write paths

- `apps/web/src/OrganizationPanel.tsx`
- `apps/web/src/api.ts`

#### Proposed new paths

- `apps/api/agentic_company/agent_test_sessions.py` (proposed)
- `apps/api/tests/test_agent_test_sessions.py` (proposed)
- `apps/web/src/AgentTestSession.tsx` (proposed)

#### Exclusive lock keys

- `agent-test-session`
- `api-client`
- `file:apps/api/agentic_company/agent_test_sessions.py`
- `file:apps/api/tests/test_agent_test_sessions.py`
- `file:apps/web/src/AgentTestSession.tsx`
- `file:apps/web/src/OrganizationPanel.tsx`
- `file:apps/web/src/api.ts`
- `web-team`

#### Implementation steps

- Reuse private native conversation admission and inspection under a labeled test-session link to the Agent profile version.
- Show exact readiness and finite quote/context before a paid test; default to no external-effect capabilities.
- Run one bounded synthetic request and display actual response, receipts, scope and recorded/reserved/unknown usage.
- Keep test evidence distinct from general behavioral certification or production-run readiness.
- Proposed path qualification for apps/api/agentic_company/agent_test_sessions.py: proposed adapter only if existing conversation flow is insufficient. Reuse an existing equivalent when present at the execution revision.

#### Acceptance criteria

- An enabled configured Agent can produce a real inspected test result through the existing native path.
- Missing configuration blocks clearly without a fake response.
- Test session cannot gain new Project/tool authority.
- Response from one model test is not presented as universal capability validation.

#### Failure cases

- Agent/model changed after preflight.
- Budget exhausted.
- Provider timeout/unknown.
- Private prompt leaked to other administrators.
- Unsupported tool/vision capability.

#### Required validation gates

- api-unit
- api-scope
- web
- browser

#### Out of scope

- No automatic unrestricted test actions.
- No background paid probe.
- No replacing full skill evaluation or REL-01 compatibility evidence.

#### Expected completion evidence

- Recorded acceptance demonstration: An enabled configured Agent can produce a real inspected test result through the existing native path.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Bounded spend
- Reuse versus parallel runtime
- Honest test interpretation

#### Source evidence pointers

- chat_run_preparation.py native scoped admission
- run_inspection.py owner-scoped events/usage
- ConversationReadiness.tsx current exact readiness surface

## UX-17

### Make Team directory and template setup understandable

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Show native specialists by useful roles/capabilities and expose Add agent and digest-bound team templates directly.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-09](tasks-P1.md#ux-09)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C5](CONTRACTS.md) (section C5)
- [C8](CONTRACTS.md) (section C8)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/OrganizationPanel.tsx`
- `apps/web/src/TeamCollaboration.tsx`
- `apps/web/src/TeamStructureExplorer.tsx`
- `apps/web/src/TeamTemplateFiles.tsx`
- `apps/web/src/api.ts`
- `docs/design/REDESIGN.md`
- `apps/web/src/OrganizationPanel.css`
- `apps/web/src/TeamCollaboration.css`
- `apps/web/src/TeamStructureExplorer.css`

#### Existing write paths

- `apps/web/src/OrganizationPanel.tsx`
- `apps/web/src/TeamCollaboration.tsx`
- `apps/web/src/TeamStructureExplorer.tsx`
- `apps/web/src/OrganizationPanel.css`
- `apps/web/src/TeamCollaboration.css`
- `apps/web/src/TeamStructureExplorer.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/OrganizationPanel.css`
- `file:apps/web/src/OrganizationPanel.tsx`
- `file:apps/web/src/TeamCollaboration.css`
- `file:apps/web/src/TeamCollaboration.tsx`
- `file:apps/web/src/TeamStructureExplorer.css`
- `file:apps/web/src/TeamStructureExplorer.tsx`
- `web-team`

#### Implementation steps

- Lead profile cards with role/capability/actual readiness/next action.
- Preview template profiles and relationships plus remaining configuration.
- Make relationship graph secondary and distinguish it from recorded collaboration.

#### Acceptance criteria

- No-agent state offers useful manual work and optional setup.
- Apply uses reviewed template digest and does not imply a model was assigned.
- Profile count is never operational capacity.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Stale template preview
- Disabled profile
- No collaboration records
- Viewer/editor redaction

#### Required validation gates

- web
- browser

#### Out of scope

- External agent import runtime
- Fabricated active-agent indicators
- Automatic model configuration

#### Expected completion evidence

- Normal path: /workspaces/{wid}/team -> preview template -> digest-bound apply -> actual profile.
- Template preview/apply API test
- Populated/empty Team screenshots
- Graph and roster fixture
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Role clarity
- Template scope
- No invented activity

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/OrganizationPanel.tsx
- Audited source entry point: apps/web/src/TeamCollaboration.tsx

## UX-19

### Improve Knowledge browse and exact source inspection

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Make authorized sources/revisions searchable, readable and usable in the work that cites them.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-02](tasks-P1.md#ux-02)
- [UX-12](tasks-P2.md#ux-12)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/KnowledgePanel.tsx`
- `apps/web/src/KnowledgeImprovements.tsx`
- `apps/web/src/ResponseEvidence.tsx`
- `apps/web/src/routes.ts`
- `apps/web/src/ui/EntityInspector.tsx`
- `docs/design/REDESIGN.md`
- `apps/web/src/KnowledgePanel.css`

#### Existing write paths

- `apps/web/src/KnowledgePanel.tsx`
- `apps/web/src/KnowledgeImprovements.tsx`
- `apps/web/src/KnowledgePanel.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/KnowledgeImprovements.tsx`
- `file:apps/web/src/KnowledgePanel.css`
- `file:apps/web/src/KnowledgePanel.tsx`
- `web-knowledge`

#### Implementation steps

- Compose a useful source list, readable content area and visible origin/access/revision.
- Keep import/create forms local and move advanced rebuild/export operations into detail actions.
- Open pinned citation revisions and retain unsaved text on conflict.

#### Acceptance criteria

- Source identity/revision survives direct URL and return.
- Revoked file/import is hidden from unauthorized preview/replay per API.
- No fabricated used-by relationships are displayed.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Filtered empty results
- Import failed
- Source forbidden
- Revision conflict
- Stale search hit

#### Required validation gates

- web
- browser
- api-scope

#### Out of scope

- New vector database
- Invented relationship graph
- Overwriting immutable source revision

#### Expected completion evidence

- Normal path: /workspaces/{wid}/knowledge -> /knowledge/{sid}/{revision} -> citation/work return context.
- references-and-memory
- revoked-source
- stale-private-lists
- Import lifecycle smoke
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Provenance visibility
- Revision fidelity
- Readable content

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/KnowledgePanel.tsx
- Audited source entry point: apps/web/src/KnowledgeImprovements.tsx

## UX-20

### Make Memory and Skills discoverable without false evaluation claims

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Explain memory kind/scope/provenance/expiry and skill immutable guidance, activation and actual evaluation status.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-18](tasks-P3.md#ux-18)
- [UX-19](tasks-P3.md#ux-19)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/MemoryPanel.tsx`
- `apps/web/src/ConversationSummary.tsx`
- `apps/web/src/SkillBuilderPanel.tsx`
- `apps/web/src/SkillImprovements.tsx`
- `apps/web/src/AgentConfiguration.tsx`
- `apps/web/src/OrganizationPanel.tsx`
- `docs/design/REDESIGN.md`
- `apps/web/src/MemoryPanel.css`
- `apps/web/src/SkillBuilderPanel.css`
- `apps/web/src/SkillImprovements.css`
- `apps/web/src/OrganizationPanel.css`

#### Existing write paths

- `apps/web/src/MemoryPanel.tsx`
- `apps/web/src/SkillBuilderPanel.tsx`
- `apps/web/src/SkillImprovements.tsx`
- `apps/web/src/AgentConfiguration.tsx`
- `apps/web/src/OrganizationPanel.tsx`
- `apps/web/src/MemoryPanel.css`
- `apps/web/src/SkillBuilderPanel.css`
- `apps/web/src/SkillImprovements.css`
- `apps/web/src/OrganizationPanel.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/AgentConfiguration.tsx`
- `file:apps/web/src/MemoryPanel.css`
- `file:apps/web/src/MemoryPanel.tsx`
- `file:apps/web/src/OrganizationPanel.css`
- `file:apps/web/src/OrganizationPanel.tsx`
- `file:apps/web/src/SkillBuilderPanel.css`
- `file:apps/web/src/SkillBuilderPanel.tsx`
- `file:apps/web/src/SkillImprovements.css`
- `file:apps/web/src/SkillImprovements.tsx`
- `skill-ui`
- `web-knowledge`
- `web-team`

#### Implementation steps

- Show understandable memory types with explicit revise/forget and source inspection.
- Expose skill library through Team/Agent Studio and compare active versus selected revision.
- Keep schema/hash check distinct from later native behavior evaluation.

#### Acceptance criteria

- Private memory is not implicitly shared.
- Restore uses correct generation/revision and schema-valid does not say behavior-tested.
- Forget confirmation names the scoped consequence and keyboard return is stable.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Source unavailable
- Memory expired
- Concurrent skill activation
- Missing active revision
- Forget failure

#### Required validation gates

- web
- browser
- api-unit

#### Out of scope

- Automatic self-modifying skills
- Treating all knowledge as memory
- Invented evaluation scores

#### Expected completion evidence

- Normal path: Knowledge -> Memory detail/revision, and Team -> Skills -> compare/review/activate -> Agent configuration.
- Memory revision/revocation case
- Skill generation conflict tests
- Version compare screenshot
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Source and instruction distinctions
- Privacy
- Evaluation honesty

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/MemoryPanel.tsx
- Audited source entry point: apps/web/src/ConversationSummary.tsx

## UX-21

### Group Settings by purpose and expose native operational recovery

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P3 | P1 | M | standard |

**Objective:** Organize Models/spending, Tools/connections, Members/access, Repositories, Operations and Workspace without hiding required native controls.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-09](tasks-P1.md#ux-09)
- [UX-18](tasks-P3.md#ux-18)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C5](CONTRACTS.md) (section C5)
- [C6](CONTRACTS.md) (section C6)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/WorkspaceView.tsx`
- `apps/web/src/WorkspaceAdministration.tsx`
- `apps/web/src/SetupGuide.tsx`
- `apps/web/src/ModelConnections.tsx`
- `apps/web/src/ModelProfiles.tsx`
- `apps/web/src/McpServers.tsx`
- `apps/web/src/UnknownModelRuns.tsx`
- `apps/web/src/SourcesPanel.tsx`
- `apps/web/src/WorkspaceLifecycle.tsx`
- `docs/design/REDESIGN.md`
- `apps/web/src/WorkspaceFlow.css`
- `apps/web/src/WorkspaceAdministration.css`

#### Existing write paths

- `apps/web/src/WorkspaceView.tsx`
- `apps/web/src/WorkspaceAdministration.tsx`
- `apps/web/src/SetupGuide.tsx`
- `apps/web/src/McpServers.tsx`
- `apps/web/src/UnknownModelRuns.tsx`
- `apps/web/src/WorkspaceFlow.css`
- `apps/web/src/WorkspaceAdministration.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/McpServers.tsx`
- `file:apps/web/src/SetupGuide.tsx`
- `file:apps/web/src/UnknownModelRuns.tsx`
- `file:apps/web/src/WorkspaceAdministration.css`
- `file:apps/web/src/WorkspaceAdministration.tsx`
- `file:apps/web/src/WorkspaceFlow.css`
- `file:apps/web/src/WorkspaceView.tsx`
- `web-settings`
- `web-shell`

#### Implementation steps

- Move current panels into clear purpose groups with compatible deep-link anchors.
- Keep run/queue/heartbeat observations and unknown recovery under Operations.
- Expose model/tool scope and actual supported availability, including discovery-only MCP until invocation exists.

#### Acceptance criteria

- Remediation deep link opens and focuses correct group.
- Non-admin cannot read privileged configuration.
- Stale heartbeat remains stale and budget currency/revision are accurate.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- 403 configuration read
- Stale worker observation
- Unknown model outcome
- Archived workspace
- Unsupported tool invocation

#### Required validation gates

- web
- browser
- api-scope

#### Out of scope

- Fake operational health score
- Implicit release readiness
- Removing model-boundary controls

#### Expected completion evidence

- Normal path: action readiness remedy -> /workspaces/{wid}/settings with existing #model-settings, #model-budget or #repository-setup anchor -> originating work.
- Settings deep-link trace
- Unknown-run and administration smoke
- scope-and-account
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Operator discoverability
- Permission boundaries
- Native operational truth

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/WorkspaceView.tsx
- Audited source entry point: apps/web/src/WorkspaceAdministration.tsx
