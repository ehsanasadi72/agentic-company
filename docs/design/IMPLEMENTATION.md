# Redesign implementation record

> Historical implementation/evidence record. The [2026-12-07 design program](next/README.md) separately tracks future redesign work and does not change any acceptance recorded below.

**Current integration status:** the workspace recovery and M0/M1 implementation batches are integrated into develop. The implementation branch is not an active base. The M0/M1 code-completion pass now closes the remaining project-scoped Work summary, session-safe draft, archived command-action and readiness-remediation gaps. The same-fixture visual review and evidence required by FND-05 remain open; source integration does not close that gate.

The [ecosystem reference record](ECOSYSTEM.md) and [branch integration checkpoint](../plan/INTEGRATION.md) preserve the design-only research alongside the subsequent recovery evidence. These records are distinct from production runtime and same-fixture visual acceptance.

For the current production correction, start at [Workspace recovery batch](#workspace-recovery-batch). Earlier evidence below remains historical and applies only to its stated source and fixture.

## Scope of the original reference change

This pass establishes a stronger visual and interaction reference and upgrades the project-local design workflow. It contains:

- An updated repository-root `DESIGN.md` that separates current production tokens from the proposed target.
- A [specific redesign contract](REDESIGN.md) for screen priorities, journeys, visual treatment, state semantics and acceptance.
- Updated journey, build and review skills, connected through the repository-root `AGENTS.md`.
- An [interactive reference](prototype/index.html) with synthetic records and local browser behavior.

The reference change was limited to design documentation and synthetic interactions. Production migration evidence is recorded below as each slice is implemented.

Source baseline reviewed: `3d65962a99948d625937e0b346e6c3de0ea47ba2` from `docs/ui-ux-guidance`. This keeps the pre-existing design work reviewable and avoids overwriting concurrent changes to the application.

## Reference use

The 2026-11-30 ecosystem research follow-up at [a91815f](https://github.com/ehsanasadi72/agentic-company/commit/a91815fffd0259341eccabc9c007e3706dfc2cb8) added source-backed product comparisons, ambiguous reference identities and design priorities. It repaired repository-source links for strict documentation navigation; it did not alter the reference prototype or production runtime. Preserve its historical evidence separately from subsequent production recovery. The integrated [ecosystem record](ECOSYSTEM.md) applies the later native-first product decision.

Serve `docs/design/prototype/` as a static directory, then open its index page. The reference is independent of the application services. Its sample records and simulated actions must remain visibly identified as design-preview data. Do not enter credentials or installation-specific records.

Use the reference to discuss hierarchy, composition, feature visibility and interaction. Use the production Local/fixture environment to validate authorization, dispatch, artifact identity, persistent records and external effects. A successful local demo action is not evidence of a backend operation.

## Migration sequence

| Phase | Implement as a complete change | Acceptance |
| --- | --- | --- |
| 1. Shared foundations | Semantic token migration, readable typography, navigation presentation, page headers, button variants and form actions | Current routes and permissions work; both themes, keyboard focus and laptop/narrow layouts remain usable |
| 2. Start work | Home, shared request entry, Assistant handoff and contextual readiness | Request/files/context survive; users understand what is saved or invoked; manual work remains available |
| 3. Follow work | Work views, filters, row/detail transitions and Mission composition | Real status precedence is preserved; return restores queue context; actual output and sources are inspectable |
| 4. Review | Inbox, artifact/revision presentation and decision feedback | The action binds to the exact target; stale/restricted cases are handled; confirmed decisions return coherently |
| 5. Prepare and support | Team role/readiness, Knowledge inspection and purpose-based Settings | Capability, provenance and setup state are clear without promising unavailable execution |

Build production changes with shared primitives and focused regression coverage for changed behavior. Keep each phase reviewable; do not require a whole-application rewrite before improving a complete user journey.

## Verification record

Record concrete evidence here as validation is completed. Use separate labels for static inspection, browser observation, service checks and user research. Include the environment and viewport for browser findings. Do not mark the implementation complete from an attractive screenshot or from successful syntax checks.

### Documentation and contract checks

- Current production color frontmatter retained separately from the proposed visual target.
- Production state labels and precedence reviewed against `taskStatus.ts` and `workBoard.ts` at the source baseline.
- Project-local skills retain their names and concise triggering descriptions; references point to shared specifications rather than duplicate them.
- Existing authority, identity, approval, data-migration and synthetic-data rules retained in AGENTS.

### Prototype and browser checks

Browser checks used Chrome through the managed preview. The observed desktop viewport was `1363 x 936` CSS pixels, with a `1348px` content width when the scrollbar was present. Home, Mission and Work screenshots were inspected. Source inspection and `node --check` also passed.

The following local prototype behavior was observed:

- Empty task submission exposes required-field validation. Creating a task saves a local record; literal `<sample>` input is displayed as text rather than interpreted as markup.
- Search, List and Board use the same task collection. Board focus survives a rerender.
- Task details support Escape and browser Back with return focus. The durable detail route `#/work?task=release-draft` was observed.
- A scoped request-changes review updates the Inbox count from two to one and preserves focus. Reset restores the baseline of six tasks and two decisions.
- The skip link preserves `#/work` and focuses the main content.
- An Assistant proposal displays its three tasks after clearing a previously selected Writer filter.
- A newly added source does not acquire a false relationship to existing work. Long, unbroken input does not produce horizontal page overflow on desktop.

Responsive checks loaded the exact app in an iframe harness at `390px` and `320px` viewport widths. Content widths were `375px` and `305px` when scrollbars were present. Home, Work and Mission had no horizontal overflow. The narrow navigation menu opened and navigated to Knowledge, and a custom source with a long title and text remained within the `305px` content width. This is responsive iframe verification, not a physical mobile-device test.

Review capture paths:

- [Home, light theme](screenshots/home-light.jpg)
- [Work board, light theme](screenshots/work-board-light.jpg)
- [Mission, light theme](screenshots/mission-light.jpg)
- [Home, dark theme](screenshots/home-dark.jpg)
- [Responsive layout at 390px](screenshots/responsive-390.jpg)

Final browser retests:

| Observed issue or change | Verification state |
| --- | --- |
| A vertical tab scrollbar appeared on narrow layouts | Corrected overflow axes; the final 390px capture shows clean Work and Mission tab strips |
| The mobile Review action appeared below the document | A primary header shortcut is visible before the output; it opens the scoped review and returns focus to the same header action when closed |
| Assistant proposal focus | Submitting a request focuses the new proposal heading and brings the result into view |
| Global new-work default | The empty form opened from Work shows Workspace only rather than attaching the task to a sample project |

The light and dark Home compositions were visually inspected. The responsive harness was temporary QA support and is not part of the published reference. The full viewport matrix in REDESIGN.md remains a production-migration acceptance target; this pass did not cover every device, browser or viewport.

Keyboard checks covered the interactions listed above. They do not constitute a complete keyboard or screen-reader audit, WCAG conformance evaluation, or representative-user study. All mutations and review counts in this section concern synthetic browser-local data.

### Production and user acceptance

#### Start work slice

Home shows an actionable next step above the request composer and recent work. The composer offers direct manual task creation and keeps the private request draft in tab memory during navigation. Home and Assistant share the draft text, attachments and optional Project context. Opening Assistant carries these values without uploading or saving them.

Saving an Assistant request records its text, attachments and selected Project in the conversation. The API validates that the selected Project is active in the current Workspace. The recorded Project is request context. Approval, work links and execution permissions continue to use their existing operations. A priced model response is a later action.

An empty Team directory gives a concrete setup link in Assistant. Manual task creation remains available from Home and Assistant. The first-work slice uses the current production shell and theme tokens. Further shell, Work, Mission, Inbox, Team, Knowledge and Settings migration is tracked above.

Verification used the built React app, an isolated Local API and a fresh SQLite database with fictional projects. At 1440 and 390 CSS pixels, an operator moved text, a file and Project context into Assistant, saved them, reloaded the saved conversation and created a manual task with an owner. A separate browser check used the system clipboard to transfer a screenshot and verified the draft after returning to Home. The Assistant API tests exercised duplicate and changed-request handling, archived and out-of-Workspace Project rejection, and grounded provider input using a fixture. The live browser run saved real records without invoking a model. Representative-user acceptance remains open.

#### Workspace shell and Home visual migration

The React workspace now uses the reference's dark 218px navigation, workspace breadcrumb, warm page surfaces and teal or mint first-work actions. The compact desktop rail remembers its selection. The top navigation menu opens an accessible drawer at narrow widths. Project shortcuts use the active Workspace's Project list.

Home uses the reference's request panel, next-action strip, work cards and team and work summary. The app populates them from Workspace records, including actual Project links, agent profiles and task states. Manual task creation and the text, attachment and Project handoff remain connected to the application. The reference artwork and original design guidance remain available for comparison. The new shared shell and palette apply across the Workspace. Page-specific migration for Work, Mission and Inbox has its own acceptance work.


## Workspace recovery batch

Source base: `55fdb1c4629b6f0fc5b1eb37fd926e4d67e6d10e`. Design authority: `a91815fffd0259341eccabc9c007e3706dfc2cb8` and the latest supplied target screenshot. Branch: `feat/workspace-design-recovery`. See [RECOVERY.md](RECOVERY.md) for the scenario, drift findings and content substitutions.

The React implementation restores the outcome heading and compact Home composer, moves the next-action strip below it, exposes actual linked work and participant metadata, and removes repeated task rows masquerading as activity. Work receives quick views and optional filters while preserving its server/pagination/return behavior. Mission detail now previews current-plan advisory evidence and recorded work reports before technical setup, using the existing task decision links. The generic immutable-delivery feature remains planned.

Source review corrected access-refresh snapshot retention in Home, Work and the new result surface. Mission previews distinguish unresolved evidence from known empty state, bind to the current plan and capability context, and resolve contributor metadata within the workspace. Project context remains saved background for Assistant intake, not implied task placement or execution grants.

The implementation mirror contains the complete frontend source and lockfile plus the relevant API delta and documentation. It is not a complete Git clone. Tests of frontend modules and its production build do not imply full API/worker integration. The broader planning catalog was validated against the pinned source index; its evidence records initially mark all future cards unstarted.

| Evidence | Current result | Limit |
| --- | --- | --- |
| Frontend regression suite | 127 passed; 0 failed; 0 skipped | Controlled module tests, not browser interaction |
| Production TypeScript/Vite build | Passed on the submitted frontend source | Compiles the full frontend; does not certify UX |
| Plan CLI regression tests | 17 passed, no failures or skips | Validates catalog/evidence metadata, not external report authenticity |
| Browser fixture and visual comparison | BLOCKED before page execution | No runnable Chromium in this executor; browser download blocked |
| API/PostgreSQL/native workers/provider/OIDC/restore | NOT_RUN for this recovery batch | Use the Local acceptance handoff and later phase gates |
| Representative-user acceptance | NOT_RUN | Internal source checks are not user acceptance |

The new `scripts/smoke_workspace_recovery_browser.py` is supplied for the test-only Local run. Its scenario was not executed here. The previous prototype screenshots remain design references; no new production screenshot is claimed by this batch.

Machine-readable results and changed frontend SHA-256 hashes: [recovery-checks.json](recovery-checks.json). The containing commit identifies the submitted source; no self-referential result SHA is fabricated inside the file.

## Assistant readiness follow-up (REC-06)

Implementation continues on `feat/native-platform-foundation`, based on recovery `0979e820eb7c64723a76a2dd3a3608054b3e7c1b`; the intervening foundation commits contain source/contract documentation. This maintenance slice uses the existing conversation readiness and start endpoints. It does not complete API-01 or UX-09.

Conversation setup and Assistant quotes now retire a preceding positive result before refresh or retry. Results are bound to the exact workspace, conversation, saved turn, output limit, resolved access object and read-context version. An unresolved or refreshed access context hides retained details immediately; late responses cannot repopulate them. Start checks freshness at click time and has a synchronous in-flight guard. Failed starts retire their positive quote while preserving the saved request identity. Revision, context, image, reference, consent and reservation fields in the existing confirmation payload are unchanged.

Independent review found no blocking defect and checked the unchanged start payload and non-admin redaction against the pinned recovery source. The nine new regressions test the shared guard helper; they are not component/browser acceptance. The full frontend suite has 136 passes, no failures or skips, and the TypeScript/Vite production build passes. A separate local API fixture run of `test_assistant_intake.py` has 13 passes, no failures or skips, against the unchanged API source; it is not live-provider acceptance.

The app does not currently emit a model-configuration change event. Changes observed through navigation/remount, the selected output limit, explicit refresh or access/session events are covered. Unobserved changes in another tab or on the server remain subject to the existing exact server revision checks at confirmation. The legacy direct-conversation `StartTurnControl` is outside this focused patch.

Local browser execution remains blocked by the previously recorded Chromium prerequisite. Production browser fixtures and human visual review remain separate pending evidence. See [the source-hash check record](assistant-readiness-checks.json).

## Production browser capture in CI (UX-01 subset)

The foundation branch adds an independent `Production React browser fixture` job to the existing CI workflow. It builds the committed React frontend with Node 24 and the existing npm lockfile, installs Python Playwright 1.62.0 and Chromium through the standard Playwright installer on a disposable Ubuntu 24.04 runner, and serves the build only on loopback. Its read-only capture stage does not require an API service or model credentials. The later Local journey stage starts its own disposable API and uses a synthetic credential with a deterministic transport. Neither stage requires the Docker installation job, an existing external service, real model credentials or a deployment.

`scripts/smoke_workspace_recovery_browser.py` now uses Playwright's installed Chromium unless an explicit local `--chrome` path is supplied. Before dependency installation, `--initialize-only` writes a NOT_RUN report with actual checkout provenance. The harness distinguishes the submitted head from the tested PR merge, records the tested tree and requires unchanged tracked source. A submitted SHA must be the tested commit or an actual parent of the tested merge; shallow-checkout parent headers are read from the commit object.

The synthetic scenario retains the accepted Home, Work and Mission data. It captures both themes at 1366×768, 1440×900, 390×900 and 320×900. Initial Home and Home after request/context/file navigation have separate captures. Work verifies the exact server ownership-filter request. Mission verifies current-plan advice, the recorded report version and the existing task-version link. A capabilities 403 removes the result preview and produces a separate failure-state screenshot. This is a synthetic access-response check, not proof of server authorization.

The request guard admits only the exact preview origin, configured workspace/API paths, expected query values and GET requests. It delegates allowed reads to the existing fixtures, rejects writes and external requests, blocks WebSockets and disables service workers. Unexpected requests or page errors fail the scenario, including after the access-failure check. Each context is isolated. No screenshot snapshots are compared, updated or committed automatically.

The harness writes completed checks and capture hashes as it proceeds. An assertion failure retains a diagnostic screenshot when available, writes a FAIL report and rethrows. A prerequisite failure leaves a NOT_RUN report. The CI artifact upload runs after success or failure and retains the dedicated evidence directory for 14 days. Artifact names contain the tested event SHA and run attempt; `report.json` records the actual submitted/tested/tree SHAs, fixture identity, role, runtime, named case outcomes and each screenshot's route, viewport, theme and hash. Counts describe named browser checks, not individual assertions; infrastructure errors are identified separately.

| Evidence | Result before the first CI capture | Boundary |
| --- | --- | --- |
| Harness guard/provenance/report regressions | 19 passed, no failures or skips | Standard-library unit tests; no browser is launched |
| Python syntax and workflow structure | Passed locally | Includes pinned actions, read-only workflow permission, independent job and bounded artifact retention |
| Production browser execution | Pending CI | No browser capture is claimed from the local environment |
| Human comparison with the accepted design | NOT_RUN | Requires opening the actual CI screenshots |
| Persisted manual creation, configured native conversation and real services | NOT_RUN | This fixture does not complete the full UX-01 journey acceptance |

Retrieve the named artifact from the corresponding GitHub Actions run, verify its report against the run's submitted head and tested checkout, then inspect the images against the accepted reference. A browser fixture pass does not complete UX-01 by itself: persisted keyless manual-task creation, configured native conversation, real API behavior, real browser zoom and representative-user acceptance remain separate checks. The artifact is evidence for review, not a replacement for the accepted design or a silent new baseline.

### Verified read-only capture receipt

GitHub Actions run [46499537908](https://github.com/ehsanasadi72/agentic-company/actions/runs/46499537908) executed the read-only recovery harness for submitted head `e5adbf34368b3dd19c4ca0ff72706b587fe56139` against tested merge `1a1192d2526c372626975f37af87cdf6a3934493`, tree `2a227ef069a230335411242eaefd00c7adf1eb18`. All 56 named browser checks passed; the downloaded artifact contains 40 PNG captures whose hashes were verified against its report. Artifact `15417425990` has archive SHA-256 `ada0186ea05b63870f8820c98d33311252986b18620cbf5badb86de664bf388e`. This supersedes the earlier local browser prerequisite blockage for this exact CI source and read-only scenario. It does not establish persistence, a configured conversation, live-provider behavior or representative-user acceptance.

Automated-agent visual inspection covered six representative frames: `home-dark-1440x900.png`, `home-light-390x900.png`, `work-light-1366x768.png`, `work-dark-320x900.png`, `mission-dark-1440x900.png` and `mission-access-unavailable-light-320x900.png`. The observed Home, sidebar and composer preserve the accepted hierarchy; Work controls/cards wrap at 320 pixels; the light appearance remains readable; and revoked access is explicit. Mission still uses its established nested navigation and actual advisory preview. Richer deliverable semantics belong to the planned delivery work. No blocking visual issue was observed in these six frames. This is automated-agent inspection, not human or representative-user acceptance.

### Real Local API journey capture

`scripts/smoke_workspace_journeys_browser.py` adds a separate result manifest and artifact to the browser job. It runs the built React application through Vite's existing API proxy, a loopback `create_app` service, and a fresh disposable SQLite database. At 1366×768 in dark appearance and 390×844 in light appearance, the same browser context follows `/` → workspace creation → Home → `/tasks/new` → human-owned task detail. It reloads the record, restarts the API against the same database, and reopens the exact task. No Agent or model connection exists during this part of the journey.

For the configured conversation, setup uses the existing public Local API to create a native Agent, model binding, capacity, price, budget and Assistant selection. The browser carries a Home request into Assistant, saves it, inspects the current quote, selects Reply only, and confirms that exact request. The native `ChatModelWorker.run_once` receives an explicitly injected deterministic response at the provider transport boundary. The capture checks one invocation, no duplicate dispatch, a stored reply, no automatically created Mission or additional task, and readback after browser reload and a second API restart. This exercises real native records and a one-shot worker; it does not exercise the PostgreSQL worker service loop or a live model provider.

The browser guard permits only the generated workspace/conversation/task scope, specified reads, and four deliberate writes. These writes are forwarded to the actual loopback API and their unchanged responses are returned to the browser; no API response fixture supplies the persisted records. Redirects, other writes, external browser requests, popups, workers and WebSockets fail the run. Python API and worker network resolution/connections are restricted to loopback. The runtime receives a fresh home/configuration and temporary encryption key, with no inherited installation credentials or proxy settings. The database and key are deleted after the run; only synthetic captures, bounded preview logs and reports are uploaded.

The report records 14 named checks, source/submitted/tested/tree identity, runtime versions, viewport/theme/role, screenshot hashes, generated record IDs, observed browser writes, API restart count and deterministic provider invocation count. It is initialized as NOT_RUN before dependency installation. Errors retain partial evidence and propagate to CI. The separate `workspace-local-journeys-<tested-event-sha>-<attempt>` artifact is uploaded on success or failure and retained for 14 days. Its executed CI result is recorded below; the local integration regression separately verifies the API/SQLite/worker contract without claiming browser acceptance.

### Verified production journey baseline (UX-01)

GitHub Actions run [46504186666](https://github.com/ehsanasadi72/agentic-company/actions/runs/46504186666) completed on submitted source `49bda7f792c94aa3c103bd663e639f45766b4eb1`. The tested PR merge is `c188808ba99a16f535f1df8526508bb4183fb13d`. Both commits have tree `a94c4a78d81d263d57144539207f21e580938a28`; the reports record unchanged tracked source. The earlier Local journey run at `836c794` stopped at an overly strict accessible-label selector after two successful checks. The result was retained as a failure. Commit `49bda7f` corrects the two wrapping-label selectors without changing product code or widening the request guard.

| Executed evidence | Result | Scope |
| --- | --- | --- |
| Read-only production browser | 56 passed; 0 failed; 0 skipped; 40 captures | Home, request handoff, Work, Mission and revoked-access response; four viewports in both themes; intercepted synthetic GET data |
| Persisted Local browser journeys | 14 passed; 0 failed; 0 skipped; 14 captures | Normal `/` entry, workspace creation, keyless manual task, API restart/readback, saved Assistant request, exact confirmation, native worker reply and conversation restart/readback |
| Frontend tests and production build | 136 passed; 0 failed; 0 skipped; build passed | Actual committed frontend in CI |
| Full API fixture suite | 1040 passed; 176 skipped | Skipped environment-dependent cases remain unexecuted; this is not an all-services pass |
| Script suite | 257 passed; 1 skipped; 88 subtests passed | Separate top-level and subtest counts; the skipped case is not a pass |
| Clean Local installation | Passed | Disposable CI installation and seed; no user installation or public deployment |
| Documentation review bundle | Passed in [run 46504186521](https://github.com/ehsanasadi72/agentic-company/actions/runs/46504186521) | Exact source checkout; `review_bundle.py` invokes strict MkDocs on its source archive; deployment steps were skipped |

The downloaded [read-only artifact](https://github.com/ehsanasadi72/agentic-company/actions/runs/46504186666/artifacts/15419843427) has archive SHA-256 `1c8b673c6b4395ca0a786ed7846badb78e4e691c47906d7904943dd313033f06`. The [Local journey artifact](https://github.com/ehsanasadi72/agentic-company/actions/runs/46504186666/artifacts/15419449990) has archive SHA-256 `bcc98c5162f81eca3783e8e410e990e179a79be3e1e3589e94b5c5564a1ad54b`. Both archive hashes, the extracted reports, all 54 PNG hashes and their dimensions were checked. The typed receipts in [plan progress](../plan/progress.json) bind each capture to its actual entry route, current route, role, fixture, viewport, theme and source. URL fragments identify members of the downloadable archive; they are not direct PNG endpoints.

The Local journey uses the real public API, disposable SQLite and the platform's native `ChatModelWorker.run_once`. Its only model response comes from an explicitly injected deterministic transport. The keyless task is saved before Agent/model setup. Each scenario observes the exact four allowed browser writes, a single provider invocation and no automatically added Mission or task. The API restart recreates the service thread, application and database engine against the same SQLite file; it does not restart the host or prove PostgreSQL service-worker recovery. Read-only route interception and real Local persistence remain distinct modes within the browser fixture evidence.

Automated-agent visual inspection additionally covered six Local frames: desktop Home; desktop and narrow task details after API restart; desktop native reply; and desktop and narrow conversation readback after API restart. Task ownership, saved content and primary controls are legible in the inspected captures. The narrow conversation shows the persisted formatted reply and composer. At 1366x768, the existing conversation header/status/composer consume substantial vertical space and the post-restart reply requires internal scrolling. The immediate desktop reply capture also shows an unformatted Markdown heading. These are recorded baseline observations for the planned Assistant work, not silently accepted new design rules or resolved UX issues.

This completes the reproducible baseline-capture card UX-01. It does not complete the broader redesign, a milestone acceptance gate or human comparison with the approved design. Live model providers, PostgreSQL, real OIDC, host restore, real browser zoom and representative-user acceptance are not claimed by these captures. The accepted design branch remains the authority for subsequent product work.

