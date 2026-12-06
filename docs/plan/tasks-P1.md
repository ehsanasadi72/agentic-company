# P1 — Make current capabilities usable

Generated from [backlog.json](backlog.json). See the [task index](TASKS.md) and [handoff](HANDOFF.md).

## API-01

### Project action-specific readiness from existing preflight services

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | standard |

**Objective:** Give Home and Agent Studio a small redacted readiness view while keeping existing admission and execution services authoritative.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C5](CONTRACTS.md) (section C5)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `apps/api/agentic_company/conversation_turns.py`
- `apps/api/agentic_company/chat_admission.py`
- `apps/api/agentic_company/chat_run_preparation.py`
- `apps/api/agentic_company/mission_plan_model.py`
- `apps/api/agentic_company/task_work_status.py`
- `apps/api/agentic_company/authorized_routes.py`

#### Existing write paths

- `apps/api/agentic_company/main.py`
- `apps/api/agentic_company/authorized_routes.py`
- `apps/api/agentic_company/missions_api.py`

#### Proposed new paths

- `apps/api/agentic_company/action_readiness.py` (proposed)
- `apps/api/tests/test_action_readiness.py` (proposed)

#### Exclusive lock keys

- `action-readiness-contract`
- `auth-route-registry`
- `file:apps/api/agentic_company/action_readiness.py`
- `file:apps/api/agentic_company/authorized_routes.py`
- `file:apps/api/agentic_company/main.py`
- `file:apps/api/tests/test_action_readiness.py`
- `file:apps/api/agentic_company/missions_api.py`
- `mission-planning-admission`

#### Implementation steps

- Use FND-04 mappings to implement C5 for the finite initial action set; reject unsupported scope/action combinations.
- Delegate checks to current permission/configuration/budget/prerequisite logic without reserving money or changing state. Extract the unchanged pure new-attempt guard from missions_api.py so existing start/readiness routes and the projection share it.
- Return supported, authorized and ready dimensions separately with safe reason/remediation keys and observed/stale times.
- Add role/scope/current-config tests and verify actual admission rechecks a formerly ready response.

#### Acceptance criteria

- Manual task save can be ready without a model.
- Enabled Agent or worker heartbeat alone cannot produce a universal Ready badge.
- Non-admin caller gets useful redacted blockers without credentials/provider internals.
- Readiness cannot be used as dispatch authorization.

#### Failure cases

- Workspace switch or stale cached scope.
- Grant/model/config changes after check.
- Unauthorized target existence leak.
- Missing price/capacity versus missing permission.
- Unexpected provider call during readiness read.

#### Required validation gates

- api-unit
- api-scope

#### Out of scope

- No new policy engine.
- No automatic model configuration.
- No replacement of exact quote/preflight.

#### Expected completion evidence

- Readiness response fixtures and observed action-to-remedy round trips, including keyless manual work and redacted denied cases.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Projection purity
- Redaction
- Action-specific semantics

#### Source evidence pointers

- chat_admission.py:admission_for_agent
- chat_run_preparation.py:prepare_linked_chat_run
- docs/plan/CONTRACTS.md:C5

## API-02

### Return truthful scoped Agent and work summaries

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | standard |

**Objective:** Provide consistent activity/count projections for Home, Team and Work without conflating configured agents, active runs and business completion.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [API-01](tasks-P1.md#api-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C5](CONTRACTS.md) (section C5)

#### Read paths

- `apps/api/agentic_company/organization.py`
- `apps/api/agentic_company/task_inbox.py`
- `apps/api/agentic_company/task_work_status.py`
- `apps/api/agentic_company/run_inspection.py`
- `apps/api/agentic_company/worker_observation.py`

#### Existing write paths

- `apps/api/agentic_company/organization.py`
- `apps/api/agentic_company/task_inbox.py`
- `apps/api/tests/test_workspace_work_summary_postgres.py`

#### Proposed new paths

- `apps/api/agentic_company/workspace_work_summary.py` (proposed)
- `apps/api/tests/test_workspace_work_summary.py` (proposed)

#### Exclusive lock keys

- `file:apps/api/agentic_company/organization.py`
- `file:apps/api/agentic_company/task_inbox.py`
- `file:apps/api/agentic_company/workspace_work_summary.py`
- `file:apps/api/tests/test_workspace_work_summary.py`
- `file:apps/api/tests/test_workspace_work_summary_postgres.py`
- `task-readiness-contract`
- `work-summary-contract`

#### Implementation steps

- Reuse canonical state/evidence predicates for counts and Agent current-work indicators.
- Apply actor/project/visibility filters before aggregation; define precise count scope and observed time.
- Separate Agent profiles, admitted/running requests, waiting decisions, blocked work and unverified reports; mark bounded/partial scans explicitly.
- Keep pagination totals and Home/Work labels consistent through shared read projection tests.

#### Acceptance criteria

- Same filter/scope produces matching list and summary classifications.
- Configured-but-idle profiles are not called running agents.
- Unverified completion report is not shown as verified success.
- Counts do not reveal inaccessible work.

#### Failure cases

- Pagination mistaken for entire workspace total.
- Unknown run counted complete.
- Cross-project/private counts leak.
- Stale worker heartbeat used as work evidence.
- Concurrent transition produces impossible count categories.

#### Required validation gates

- api-unit
- api-scope
- postgres

#### Out of scope

- No invented productivity metrics.
- No arbitrary progress percentages.
- No broad analytics warehouse.

#### Expected completion evidence

- Same-scope/filter list-versus-summary results with pagination, inactive profiles, partial failure, and independently classified state cases.
- A criterion-to-check mapping for every acceptance and failure case, with exact result commit, commands or reviewed artifact references, and executed/failed/skipped counts for each required gate.
- A reviewed diff and compatibility, scope, recovery, and migration notes where applicable; fixture, real-service, live-model, and human-review evidence remain separate.

#### Reviewer focus

- Count semantics
- Query authorization
- State honesty

#### Source evidence pointers

- organization.py docstring: registry profiles are not running agents
- task_inbox.py canonical work/readiness/QA projection
- task_work_status.py existing state predicates

## GATE-01

### Verify usability of current native capabilities

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | senior-review |

**Objective:** The production redesign makes supported manual and configured entry paths easier to start and inspect while retaining user input.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [GATE-00](tasks-P0.md#gate-00)
- [UX-01](tasks-P1.md#ux-01)
- [UX-02](tasks-P1.md#ux-02)
- [UX-03](tasks-P1.md#ux-03)
- [UX-04](tasks-P1.md#ux-04)
- [UX-05](tasks-P1.md#ux-05)
- [UX-06](tasks-P1.md#ux-06)
- [UX-07](tasks-P1.md#ux-07)
- [UX-09](tasks-P1.md#ux-09)
- [API-01](tasks-P1.md#api-01)
- [API-02](tasks-P1.md#api-02)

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

- `docs/acceptance/gate-01.md` (proposed)

#### Exclusive lock keys

- `file:docs/acceptance/gate-01.md`
- `milestone-evidence`
- `plan-catalog`

#### Implementation steps

- Follow ordinary workspace/Home/manual task/Assistant entry with synthetic seeded work.
- Verify server-derived readiness, truthful counts, retained request/attachments and navigation in laptop/narrow/keyboard states.
- Compare actual production captures to FND-05 target; label keyless, fixture and real-service evidence separately.

#### Acceptance criteria

- All P1 cards and GATE-00 have accepted evidence.
- Manual useful work does not require model setup.
- Configured entry preserves request context and shows actionable blockers.
- Screenshots belong to production routes and exact integrated revision.

#### Failure cases

- Only static prototype screenshot supplied.
- Request lost during setup.
- False Ready/count badges.
- Keyboard/mobile path broken.

#### Required validation gates

- plan
- api-unit
- api-scope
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

- docs/plan/ROADMAP.md:GATE-01 milestone result
- docs/plan/VALIDATION.md required evidence categories
- All explicit P1 predecessor cards and prior gate records

## UX-01

### Capture production journey baseline

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | S | economy |

**Objective:** Record a reproducible production-React baseline for the keyless manual journey and configured native conversation. Maintain the existing capture and CI plumbing needed to collect that evidence; do not change product behavior in this card.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `scripts/ux1_acceptance_suite.py`
- `scripts/ux1_fixture_catalog.py`
- `apps/web/tests/fixtures/ux1-starter.mjs`
- `docs/design/IMPLEMENTATION.md`
- `docs/design/REDESIGN.md`
- `.github/workflows/ci.yml`
- `scripts/smoke_workspace_recovery_browser.py`
- `scripts/ux1_responsive_fixtures.py`

#### Existing write paths

- `docs/design/IMPLEMENTATION.md`
- `.github/workflows/ci.yml`
- `scripts/smoke_workspace_recovery_browser.py`

#### Proposed new paths

- `scripts/tests/test_workspace_recovery_browser.py` (proposed)
- `scripts/smoke_workspace_journeys_browser.py` (proposed)
- `scripts/tests/test_workspace_journeys_browser.py` (proposed)

#### Exclusive lock keys

- `design-evidence`
- `file:docs/design/IMPLEMENTATION.md`
- `ux-fixtures`
- `ci`
- `browser-fixture-evidence`
- `file:.github/workflows/ci.yml`
- `file:scripts/smoke_workspace_recovery_browser.py`
- `file:scripts/tests/test_workspace_recovery_browser.py`
- `file:scripts/smoke_workspace_journeys_browser.py`
- `file:scripts/tests/test_workspace_journeys_browser.py`
- `local-browser-journey`

#### Implementation steps

- Select the existing synthetic workspace fixtures and record role, scope, application SHA and interception mode.
- Capture Home, Work, Mission and one failure state at 1366x768 with the same data in both themes.
- Record the exact normal entry path, observed result and all NOT_RUN service/provider cases.
- Run the existing normal-route synthetic recovery scenario in a disposable CI browser when the implementation executor has no browser. Pin standard actions/browser tooling, reject unexpected API requests and writes, capture current source/tested SHA and both-theme laptop/narrow states, upload bounded screenshot/report artifacts, and record failure or missing checks explicitly. Do not fetch a browser back through artifacts or silently change product acceptance.
- Complete the normal keyless manual-task and configured native-conversation journeys through the production UI and a fresh disposable Local API/SQLite database. Use public API setup and the existing native worker with an explicit deterministic provider transport fixture. Verify reload/persistence, bind reports to source and roles, and distinguish real Local service/worker behavior from unrun live-provider, OIDC and PostgreSQL gates. Reuse the existing Playwright tooling and CI browser; do not change product behavior.

#### Acceptance criteria

- Fixtures enter through real application routes.
- Before/after captures use identical data, role and viewport.
- A browser fixture pass is labelled separately from live worker/provider evidence.

#### Failure cases

- No local browser or API available: record NOT_RUN.
- Missing provider cannot be counted as a successful native run.

#### Required validation gates

- web
- browser
- docs

#### Out of scope

- New testing framework
- Changing application behavior
- Generating marketing statistics

#### Expected completion evidence

- Normal path: / -> /workspaces/{wid}/overview -> /workspaces/{wid}/tasks/new -> persisted task detail.
- Source SHA and fixture ID
- Named route sequence
- Baseline screenshots with viewport/theme
- Command and exit status
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Evidence fidelity
- Normal entry rather than isolated component

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: scripts/ux1_acceptance_suite.py
- Audited source entry point: scripts/ux1_fixture_catalog.py

## UX-02

### Migrate semantic tokens and shared primitives

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | standard |

**Objective:** Convert the reference visual direction into shared production React/CSS primitives, retaining existing architecture.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-01](tasks-P1.md#ux-01)
- [FND-05](tasks-P0.md#fnd-05)

#### Contracts

- [C2](CONTRACTS.md) (section C2)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/ui/tokens.css`
- `apps/web/src/ui/Primitives.tsx`
- `apps/web/src/ui/ComponentSheet.tsx`
- `docs/design/REDESIGN.md`
- `apps/web/src/style.css`
- `apps/web/src/ui/ComponentSheet.css`

#### Existing write paths

- `apps/web/src/ui/tokens.css`
- `apps/web/src/ui/Primitives.tsx`
- `apps/web/src/ui/ComponentSheet.tsx`
- `DESIGN.md`
- `apps/web/src/style.css`
- `apps/web/src/ui/ComponentSheet.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `design-tokens`
- `file:DESIGN.md`
- `file:apps/web/src/style.css`
- `file:apps/web/src/ui/ComponentSheet.css`
- `file:apps/web/src/ui/ComponentSheet.tsx`
- `file:apps/web/src/ui/Primitives.tsx`
- `file:apps/web/src/ui/tokens.css`
- `ui-primitives`
- `web-shell`

#### Implementation steps

- Inventory current button, section state, panel and typography primitives.
- Implement semantic page/surface/action/selection/status tokens and local form action/header patterns.
- Update ComponentSheet with normal, focused, disabled, pending, error and dark-theme states.

#### Acceptance criteria

- Actual light/dark surfaces pass measured contrast requirements.
- Body text remains readable at 14-16px and the laptop canvas is usable.
- Recorded claims have neutral tone; positive QA is explicitly scoped.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Unavailable state displayed as success
- Focus hidden by overlay
- Long title or 200% zoom causes page overflow

#### Required validation gates

- web
- browser

#### Out of scope

- Router or design-library replacement
- Restyling every screen in the same PR

#### Expected completion evidence

- Component sheet screenshot in both themes
- Measured contrast values
- Keyboard and 320px reflow observation
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Semantic color roles
- Readable hierarchy
- Shared rather than duplicate styling

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/ui/tokens.css
- Audited source entry point: apps/web/src/ui/Primitives.tsx

## UX-03

### Make shell readable and navigation persistent

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | standard |

**Objective:** Use an expanded text-and-icon desktop sidebar with persistent compact preference and retain every valid scoped direct route.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-02](tasks-P1.md#ux-02)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/App.tsx`
- `apps/web/src/workspaceNavigation.ts`
- `apps/web/src/routes.ts`
- `apps/web/src/useRoute.ts`
- `apps/web/src/shell/MobileWorkspaceNav.tsx`
- `apps/web/src/shell/WorkspaceSwitcher.tsx`
- `docs/design/REDESIGN.md`
- `apps/web/src/style.css`
- `apps/web/src/WorkspaceFlow.css`

#### Existing write paths

- `apps/web/src/App.tsx`
- `apps/web/src/workspaceNavigation.ts`
- `apps/web/src/shell/MobileWorkspaceNav.tsx`
- `apps/web/src/shell/WorkspaceSwitcher.tsx`
- `apps/web/src/style.css`
- `apps/web/src/WorkspaceFlow.css`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/App.tsx`
- `file:apps/web/src/WorkspaceFlow.css`
- `file:apps/web/src/shell/MobileWorkspaceNav.tsx`
- `file:apps/web/src/shell/WorkspaceSwitcher.tsx`
- `file:apps/web/src/style.css`
- `file:apps/web/src/workspaceNavigation.ts`
- `web-shell`

#### Implementation steps

- Default desktop navigation to readable labels, preserving an explicit compact option.
- Persist cosmetic navigation preference without persisting private records.
- Consolidate duplicate visual navigation layers and implement narrow menu focus/close behavior.

#### Acceptance criteria

- All seven areas and secondary entity destinations remain reachable.
- Refresh, browser Back, direct URL and open-in-new-tab preserve scope and identity.
- 390px menu closes after choosing a destination and focus is appropriate.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Malformed route falls back to a different object
- Workspace switch shows previous private data
- Hidden mobile menu traps keyboard

#### Required validation gates

- web
- browser

#### Out of scope

- New routing framework
- Changing authorization
- Deleting existing URLs

#### Expected completion evidence

- Normal path: select workspace from /, visit every primary area, open an existing nested task URL, then use browser Back.
- workspace-navigation and route test results
- Laptop and narrow screenshots
- scope-and-account browser case
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Route compatibility
- Identity isolation
- Navigation density

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/App.tsx
- Audited source entry point: apps/web/src/workspaceNavigation.ts

## UX-05

### Design first-use Home and starter task

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | standard |

**Objective:** Let a fresh self-hosted workspace reach a useful manual outcome while showing relevant native-agent setup only where needed.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-02](tasks-P1.md#ux-02)
- [UX-03](tasks-P1.md#ux-03)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C2](CONTRACTS.md) (section C2)
- [C5](CONTRACTS.md) (section C5)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/WorkspaceDashboard.tsx`
- `apps/web/src/WorkspaceDashboard.css`
- `apps/web/src/UX1Dashboard.css`
- `apps/web/src/overviewModel.ts`
- `apps/web/src/SetupGuide.tsx`
- `apps/web/src/App.tsx`
- `docs/design/REDESIGN.md`

#### Existing write paths

- `apps/web/src/WorkspaceDashboard.tsx`
- `apps/web/src/WorkspaceDashboard.css`
- `apps/web/src/UX1Dashboard.css`
- `apps/web/src/overviewModel.ts`
- `apps/web/src/App.tsx`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/App.tsx`
- `file:apps/web/src/UX1Dashboard.css`
- `file:apps/web/src/WorkspaceDashboard.css`
- `file:apps/web/src/WorkspaceDashboard.tsx`
- `file:apps/web/src/overviewModel.ts`
- `web-home`
- `web-shell`
- `workspace-directory`

#### Implementation steps

- Lead with one outcome request and a small set of meaningful examples.
- Keep create-task and enter-existing-workspace actions immediately understandable.
- Show only the relevant prerequisite for an agent-based path; preserve the typed request.

#### Acceptance criteria

- A no-model workspace can create a task with an expected result and find it in Work.
- Project, Goal and repository are not mandatory for manual work.
- Empty workspace offers purposeful actions without zero metric cards.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Workspace creation outcome unknown
- Viewer lacks create permission
- No agents or missing model setup

#### Required validation gates

- web
- browser

#### Out of scope

- Mandatory setup wizard
- Automatic model invocation
- Fake sample activity in production

#### Expected completion evidence

- Normal path: / -> create or enter workspace -> /workspaces/{wid}/overview -> /workspaces/{wid}/tasks/new -> /workspaces/{wid}/tasks/{tid}.
- Keyless workshop journey recording
- Home screenshots both themes
- Observed first task ID
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- First useful action
- No irrelevant blockers
- Copy clarity

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/WorkspaceDashboard.tsx
- Audited source entry point: apps/web/src/WorkspaceDashboard.css

## UX-06

### Prioritize returning Home decisions and continuation

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | standard |

**Objective:** Give returning users a clear next action based on recorded decisions, blocked work and current progress.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-05](tasks-P1.md#ux-05)

#### Contracts

- [C2](CONTRACTS.md) (section C2)
- [C4](CONTRACTS.md) (section C4)
- [C5](CONTRACTS.md) (section C5)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/WorkspaceDashboard.tsx`
- `apps/web/src/overviewModel.ts`
- `apps/web/src/workBoard.ts`
- `apps/web/src/ReviewInbox.tsx`
- `docs/design/REDESIGN.md`

#### Existing write paths

- `apps/web/src/WorkspaceDashboard.tsx`
- `apps/web/src/WorkspaceDashboard.css`
- `apps/web/src/UX1Dashboard.css`
- `apps/web/src/overviewModel.ts`

#### Proposed new paths

None.

#### Exclusive lock keys

- `file:apps/web/src/UX1Dashboard.css`
- `file:apps/web/src/WorkspaceDashboard.css`
- `file:apps/web/src/WorkspaceDashboard.tsx`
- `file:apps/web/src/overviewModel.ts`
- `web-home`

#### Implementation steps

- Compose actionable decisions and continuation before secondary architecture views.
- Replace unhelpful metrics with concise scoped summaries or omit them.
- Preserve independently loaded data sections and current status precedence.

#### Acceptance criteria

- Unavailable source count is not shown as zero.
- Loaded/recent count is labelled and not claimed as workspace total.
- Task state and functional QA state remain distinct and lead to the right target.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Partial Home API failure
- Forbidden reviews
- Stale refresh while other data remains useful

#### Required validation gates

- web
- browser

#### Out of scope

- Invented completion percentage
- Fabricated live team activity
- New aggregate counts without backend contract

#### Expected completion evidence

- Normal path: /workspaces/{wid}/overview -> actual next-action target -> browser Back to Home.
- Populated and partial-failure screenshot pair
- Overview helper regression results
- Correct next-action route observation
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Information hierarchy
- Count semantics
- Partial loading

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/WorkspaceDashboard.tsx
- Audited source entry point: apps/web/src/overviewModel.ts

## UX-07

### Preserve request and attachments across entry paths

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | standard |

**Objective:** Share composer presentation while preserving existing draft ownership, files, request identity and private scope.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-05](tasks-P1.md#ux-05)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C3](CONTRACTS.md) (section C3)
- [C7](CONTRACTS.md) (section C7)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/WorkspaceView.tsx`
- `apps/web/src/WorkspaceDashboard.tsx`
- `apps/web/src/ConversationsPanel.tsx`
- `apps/web/src/ConversationAttachments.tsx`
- `apps/web/src/assistantThreadDrafts.ts`
- `apps/web/src/SessionRecovery.tsx`
- `docs/design/REDESIGN.md`
- `apps/web/src/ConversationAttachments.css`

#### Existing write paths

- `apps/web/src/WorkspaceView.tsx`
- `apps/web/src/WorkspaceDashboard.tsx`
- `apps/web/src/ConversationsPanel.tsx`
- `apps/web/src/ConversationAttachments.tsx`
- `apps/web/src/assistantThreadDrafts.ts`
- `apps/web/src/ConversationAttachments.css`

#### Proposed new paths

- `apps/web/src/ui/RequestComposer.tsx` (proposed)

#### Exclusive lock keys

- `file:apps/web/src/ConversationAttachments.css`
- `file:apps/web/src/ConversationAttachments.tsx`
- `file:apps/web/src/ConversationsPanel.tsx`
- `file:apps/web/src/WorkspaceDashboard.tsx`
- `file:apps/web/src/WorkspaceView.tsx`
- `file:apps/web/src/assistantThreadDrafts.ts`
- `file:apps/web/src/ui/RequestComposer.tsx`
- `web-assistant`
- `web-shell`

#### Implementation steps

- Extract presentation only for request field and attachments.
- Keep existing Home-to-Assistant state owner and accurate Continue in Assistant action.
- Handle setup detour, failed upload and same-session recovery without dropping draft context.

#### Acceptance criteria

- Text/files/context survive Home to Assistant and allowed setup return.
- A different workspace or identity never inherits the private draft.
- Retry after ambiguous response uses the original supported request identity.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- One of multiple file uploads fails
- Session expires with unsent draft
- Delayed write finishes after route switch

#### Required validation gates

- web
- browser

#### Out of scope

- Server draft storage service
- Rewriting all conversation networking
- Automatic sharing of private files

#### Expected completion evidence

- Normal path: type and attach on /workspaces/{wid}/overview -> /workspaces/{wid}/assistant -> relevant setup -> same draft.
- assistant-thread-drafts tests
- session-and-draft case
- Clipboard attachment failure recording
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Draft continuity
- Request idempotency
- Privacy

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/WorkspaceView.tsx
- Audited source entry point: apps/web/src/WorkspaceDashboard.tsx

## UX-09

### Compose uniform action readiness from server authority

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P0 | M | senior-review |

**Objective:** Consume C5 native ActionReadinessView aggregate with separate supported, authorization and readiness axes. Backend owner must first implement C5 by composing existing preflight policies; frontend may not invent readiness or authorize execution.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-02](tasks-P1.md#ux-02)
- [API-01](tasks-P1.md#api-01)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C5](CONTRACTS.md) (section C5)
- [C6](CONTRACTS.md) (section C6)
- [C7](CONTRACTS.md) (section C7)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/api.ts`
- `apps/web/src/ConversationReadiness.tsx`
- `apps/web/src/AgentConfiguration.tsx`
- `apps/web/src/SetupGuide.tsx`
- `apps/web/src/AssistantFlow.tsx`
- `apps/api/agentic_company/model_preflight.py`
- `apps/api/agentic_company/agent_model_bindings.py`
- `docs/design/REDESIGN.md`

#### Existing write paths

- `apps/web/src/api.ts`
- `apps/web/src/ConversationReadiness.tsx`
- `apps/web/src/AgentConfiguration.tsx`
- `apps/web/src/SetupGuide.tsx`
- `apps/web/src/AssistantFlow.tsx`

#### Proposed new paths

- `apps/web/src/ui/ActionReadiness.tsx` (proposed)
- `apps/web/src/useActionReadiness.ts` (proposed)
- `apps/web/src/ui/ActionReadiness.css` (proposed)

#### Exclusive lock keys

- `action-readiness-contract`
- `api-client`
- `file:apps/web/src/AgentConfiguration.tsx`
- `file:apps/web/src/AssistantFlow.tsx`
- `file:apps/web/src/ConversationReadiness.tsx`
- `file:apps/web/src/SetupGuide.tsx`
- `file:apps/web/src/api.ts`
- `file:apps/web/src/ui/ActionReadiness.css`
- `file:apps/web/src/ui/ActionReadiness.tsx`
- `file:apps/web/src/useActionReadiness.ts`
- `readiness-ui`
- `web-assistant`
- `web-settings`
- `web-team`

#### Implementation steps

- Finalize action/scope/checks/observed_at/stale_after/redacted remediation fields in C5.
- Create scoped UI hook with stale response rejection and a short blocker/next-action component.
- Retain existing action-specific confirmed price/context/version preflight before mutation.

#### Acceptance criteria

- Manual task is ready independently of model/Git setup.
- A viewer gets a useful redacted reason without secret model or budget configuration.
- Price/grant/context change invalidates the old preflight; a Ready summary is never an execution token.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- Unsupported capability
- Unknown worker observation
- Revoked grant
- Archived workspace
- Delayed old workspace response
- Stale price

#### Required validation gates

- web
- browser
- api-unit
- api-scope

#### Out of scope

- Trusting heartbeat as health
- Replacing exact preflights
- Embedding arbitrary server URLs as remediations

#### Expected completion evidence

- C5 schema and redaction contract tests
- Ready/blocked/forbidden/stale UI fixtures
- Existing exact preflight request payload
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Authorization versus readiness
- Backend truth
- Cache identity and freshness

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/api.ts
- Audited source entry point: apps/web/src/ConversationReadiness.tsx

## UX-04

### Add local page and action command menu

| Phase | Priority | Size | Executor |
| --- | --- | --- | --- |
| P1 | P2 | S | economy |

**Objective:** Provide fast navigation over known routes and permitted actions; this is not global record search.

#### Dependencies

- [FND-02](tasks-P0.md#fnd-02)
- [UX-03](tasks-P1.md#ux-03)

#### Contracts

- [C1](CONTRACTS.md) (section C1)
- [C9](CONTRACTS.md) (section C9)

#### Read paths

- `AGENTS.md`
- `DESIGN.md`
- `apps/web/src/App.tsx`
- `apps/web/src/workspaceNavigation.ts`
- `apps/web/src/routes.ts`
- `apps/web/src/Access.tsx`
- `apps/web/src/ui/Primitives.tsx`
- `docs/design/REDESIGN.md`

#### Existing write paths

- `apps/web/src/App.tsx`

#### Proposed new paths

- `apps/web/src/ui/CommandMenu.tsx` (proposed)
- `apps/web/src/ui/CommandMenu.css` (proposed)

#### Exclusive lock keys

- `command-menu`
- `file:apps/web/src/App.tsx`
- `file:apps/web/src/ui/CommandMenu.css`
- `file:apps/web/src/ui/CommandMenu.tsx`
- `web-shell`

#### Implementation steps

- Index current workspace route labels and supported create actions.
- Build an accessible searchable dialog with keyboard shortcut and visible entry.
- Filter unavailable actions and restore focus on close.

#### Acceptance criteria

- Search is labelled Find a page or action.
- No inaccessible action or record from another workspace appears.
- Keyboard-only open/search/select/Escape works at laptop and mobile widths.
- Validate the changed populated and failure views with identical fixtures at 1366x768 and 390/320px; contain intentional board/diff overflow within its own region.
- Keyboard access, meaningful focus/return, labels and async feedback work; long and mixed-direction authored content remains readable.
- Both themes and the relevant role/archived states preserve the same semantics; screenshots are not backend execution proof.

#### Failure cases

- No search match
- Workspace changed while menu open
- Permission removed before selection

#### Required validation gates

- web
- browser

#### Out of scope

- Federated record search
- External service search
- Model calls

#### Expected completion evidence

- Action filtering unit case
- Keyboard normal-flow recording
- Completion evidence identifies the result commit and exact executed/failed/skipped counts for every required gate; named scenarios or entry points above are not evidence until run.

#### Reviewer focus

- Honest search scope
- Focus containment
- Permission checks

#### Source evidence pointers

- Audited source entry point: AGENTS.md
- Audited source entry point: DESIGN.md
- Audited source entry point: apps/web/src/App.tsx
- Audited source entry point: apps/web/src/workspaceNavigation.ts
