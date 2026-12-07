# FND-05 visual target checkpoint

> Historical FND-05 reference and acceptance record. The owner's [2026-12-07 redesign program](../design/next/README.md) addresses broader dissatisfaction tracked in #114. This record remains evidence for its exact source and limited scope, not final acceptance of the new product-wide design.

The project owner accepted the current desktop and mobile Work layout. FND-05 records that decision, the production mapping and the plan and documentation checks.

## Authority

The [recovery contract](../design/RECOVERY.md) identifies the accepted `design/workspace-experience-v2` reference at `a91815fffd0259341eccabc9c007e3706dfc2cb8` and the latest owner-supplied target composition. Use the [reference prototype](../design/prototype/index.html) and its [implementation record](../design/IMPLEMENTATION.md) for precise layout and reference captures. Earlier conceptual imagery is context only. Source checkpoint: `adc97082b846919f7d88b317b47c02d799e61336`. The actual React baseline and evidence remain separate.

## Reference to production checklist

| Surface | Required reference fidelity and production mapping |
| --- | --- |
| Shell | Keep the established 218px expanded navigation, compact persisted mode, workspace breadcrumb, semantic light/dark palette and responsive drawer. Do not add a competing theme. |
| Home | Outcome heading "Let's move work forward.", compact request composer, disclosed optional context/files, next-action strip and useful work cards. Keep actual accessible task/review counts and no fake activity. |
| Assistant | Preserve draft, file and background Project context; distinguish save, quote, admission and response. Compact header and composer at laptop height; use safe Markdown rendering for actual content. |
| Work | Quick views, applied filter chips, List/Board, selected row and return/focus restoration; counts reflect actual query scope and loaded depth. |
| Mission | Lead with actual result and exact task/report/plan revision, or the real blocker/next step. No synthetic deliverable or generic approval. |
| Inbox, Team, Knowledge, Settings | Keep ordinary navigation, readable evidence and actual permission/readiness. Unimplemented functionality remains unavailable. |

## Production capture review

A visual inspection of the retained production browser artifacts from [CI run 46504186666](https://github.com/ehsanasadi72/agentic-company/actions/runs/46504186666) was performed against the accepted reference screenshots at design commit a91815ff.

- **Home:** the production composition retains the outcome heading, compact request composer, next-action strip, work focus and workspace/team context. The 320px source correction now applies a 62px minimum textarea height before paint and remeasures on responsive container changes. The fresh integrated browser matrix below rechecked this correction.
- **Work:** the production List view is readable at 320px, with filters and status labels contained. The earlier browser matrix did not capture the production Board view even though the accepted reference includes it; the current review adds a separate Board capture and column assertion.
- **Mission:** the production surface presents the actual recorded advice, task-version reference and work report. It does not claim a generic immutable document or a universal approval action; this is an intentional current-data substitution pending the native delivery milestones.
- **Access failure:** the protected result is hidden after access is revoked and the operator is offered an explicit retry-access action.

These are model-assisted observations of synthetic fixtures. The Work comparison and the owner's decision are recorded separately below.


## Current implementation mapping

Source checkpoint: `eac338aecd831322da29cca4bcfe77c968e29977` on `feat/m0-m1-code-completion`. This table records implemented production ownership; it does not claim that a browser, API or human-visual gate ran on this exact source.

| Target surface | Production implementation |
| --- | --- |
| Shell and workspace navigation | `apps/web/src/App.tsx`, `apps/web/src/shell/WorkspaceShell.css`, `apps/web/src/shell/MobileWorkspaceNav.tsx`, `apps/web/src/shell/WorkspaceSwitcher.tsx` |
| Home and first-use/returning focus | `apps/web/src/WorkspaceDashboard.tsx`, `apps/web/src/overviewModel.ts`, `apps/web/src/homeOverview.ts`, `apps/web/src/ui/WorkSummary.tsx` |
| Assistant request and private draft continuity | `apps/web/src/WorkspaceView.tsx`, `apps/web/src/ConversationsPanel.tsx`, `apps/web/src/ConversationAttachments.tsx`, `apps/web/src/assistantThreadDrafts.ts`, `apps/web/src/ui/RequestComposer.tsx` |
| Work List/Board and scoped summary | `apps/web/src/WorkInbox.tsx`, `apps/web/src/workInboxPresentation.ts`, `apps/api/agentic_company/task_inbox.py`, `apps/api/agentic_company/workspace_work_summary.py` |
| Team and per-Agent work | `apps/web/src/OrganizationPanel.tsx`, `apps/web/src/ui/WorkSummary.tsx` |
| Server-authoritative readiness and remediation | `apps/api/agentic_company/action_readiness.py`, `apps/web/src/ui/ActionReadiness.tsx`, `apps/web/src/useActionReadiness.ts` |
| Shared visual system | `apps/web/src/ui/tokens.css`, `apps/web/src/ui/Primitives.tsx`, `apps/web/src/ui/ComponentSheet.tsx`, `DESIGN.md` |
| Company authority foundation | `apps/api/agentic_company/company_constitution.py`, `apps/api/agentic_company/security.py`, `apps/api/agentic_company/project_scope.py` |

The Work summary applies the active actor's private-conversation boundary and, when a Project filter is selected, joins project-conversation membership before aggregating model-run states. Home now settles the mission source generation on both success and failure, allowing a real error state to appear instead of an indefinite loading state. Assistant drafts survive same-identity session/permission refreshes but remain scoped to identity and workspace. Action readiness remediation uses server-provided route keys and validated object IDs to link to a known in-workspace destination; it never embeds an arbitrary server URL.

## Implementation versus acceptance

The M0/M1 coding and contract deliverables are implemented. The following remain acceptance work and must not be inferred from this source map: GATE-00 plan/API/scope evidence; GATE-01 integrated usability evidence; API-02 API/scope/PostgreSQL evidence; and UX-02/03/04/05/06/07/09 browser, keyboard, role, archive and narrow-layout checks. Codex owns those runs in the current workflow.

## Required acceptance matrix

Compare the same populated fixture on reference and production, recording exact capture/source IDs. Include 1366x768, 1440 desktop, 1024 medium, 390 and 320 CSS pixels, both themes, keyboard and 200% zoom where applicable. Record populated, empty, loading, error, stale and forbidden states. Document a necessary real-data substitution separately from a layout mismatch. Reject clipped primary actions, lost focus, misleading success, broken contrast and whole-page horizontal overflow. A matching palette is not enough.

Review the historical production captures from [CI run 46506749565](https://github.com/ehsanasadi72/agentic-company/actions/runs/46506749565), including its read-only and Local journey artifacts, against the accepted reference. Those tests are source-bound historical evidence, not a new screenshot review of this commit. No live model, real IdP or representative-user acceptance is implied. Record exact observed discrepancies, relevant screenshots, correction decisions and current check results before completing FND-05. Do not invent a new screenshot or claim the matrix passed from a source-only checklist.

The latest 320px correction applies a top-level max-width 360px rule with a 62px minimum textarea height; the browser assertion verifies at least 60px of rendered field height as well as a non-overlapping submit action.


The 320px browser failure on the exact candidate measured a 44px textarea despite the narrow CSS rule. The current correction uses a layout effect to set the responsive minimum height before paint and observes subsequent composer resizes; the browser check asserts computed and inline 62px minimum height as well as actual geometry. Re-run the exact browser matrix before accepting FND-05.


The M1 local command menu is part of the production navigation acceptance: it opens with Ctrl/Cmd+K, searches only current-workspace pages and active project records, filters create actions by live workspace capabilities and suppresses them for archived workspaces, supports arrow/Enter navigation and Escape focus return, and is exercised at the existing viewport/theme matrix. The command menu is a local route/action index; it does not search arbitrary private records or bypass page authorization.


The shared design-system evidence includes a synthetic component sheet at `/__design/components`, captured at the browser viewport/theme matrix. The same browser check verifies mixed-direction Persian/Latin content and a 200% zoom layout. Semantic text/status token contrast is computed from the actual light/dark `light-dark()` source pairs by the appearance test; the current measured pairs are recorded in [design-system contrast record](../design/DESIGN_SYSTEM.md). These checks do not replace manual focus/keyboard inspection.


The responsive navigation matrix now asserts all seven primary workspace areas and the Projects/Missions/Goals secondary destinations. Desktop checks the persistent area rail and direct Knowledge route/back navigation; narrow widths open the modal workspace drawer, select Team, verify it closes, and preserve the active workspace URL.


The Home partial-failure fixture deliberately returns HTTP 500 for the review queue while keeping the current workspace tasks/projects available. Acceptance verifies that Home explains the review count is unknown, continues to show recorded work, and never substitutes a false zero. The normal review source is restored before the next check.


The Home empty-state fixture clears the scoped synthetic missions, review queue, inbox and project preview, then verifies that Home presents the first-outcome empty card and a manual Create a task destination. The separate Local journey exercises the persisted create/read path; this visual fixture remains read-only and does not fabricate a saved task.


The command-menu browser scenario injects a synthetic foreign-workspace Project into the read fixture and verifies it never appears in search. It then changes the fixture principal to a read-only viewer and verifies Create task, Settings and Review decisions are absent; restoring editor capabilities restores the permitted action set. No command in the menu bypasses the route's own server authorization.

## December 6 Work comparison

The accepted prototype was byte-identical to `a91815fffd0259341eccabc9c007e3706dfc2cb8` under `docs/design/prototype/`. The production Work captures use the built frontend at `fceed996f64184d9e4ba035a55cee7cd3ed26ef7`. Both sides show Sample studio, Preview service release, Community workshop and the same focal work items. The prototype contains six illustrative rows. The production API fixture contains three scoped records with separate authority and workflow state, so the portfolio comparison does not imply identical state or row counts. [Capture hashes and exact checks](../acceptance/assets/fnd05-20261206/report.json)

| Check | Reference | Production |
| --- | --- | --- |
| Desktop 1366x768 | [Work capture](../acceptance/assets/fnd05-20261206/reference-work-1366.png) | [Work capture](../acceptance/assets/fnd05-20261206/production-work-1366.png) |
| Mobile 390x900 | [Work capture](../acceptance/assets/fnd05-20261206/reference-work-390.png) | [Work capture](../acceptance/assets/fnd05-20261206/production-work-390.png) |
| Mobile 320x900 | [Work capture](../acceptance/assets/fnd05-20261206/reference-work-320.png) | [Work capture](../acceptance/assets/fnd05-20261206/production-work-320.png) |
| Chromium page zoom at 200% | [Work capture](../acceptance/assets/fnd05-20261206/reference-work-actual-200.png) | [Work capture](../acceptance/assets/fnd05-20261206/production-work-actual-200.png) |

Both Work surfaces kept the focal row visible without whole-page horizontal overflow at the three widths and at Chromium's actual 200% page zoom. Keyboard Enter and Escape opened and dismissed the prototype's task dialog. Enter switched between production's My tasks and All tasks quick views. The 130-check read-only production matrix additionally exercised both themes, the Board view, the Home-to-Assistant draft handoff, the command menu, and empty, partial-failure and access-failure views on the same starting revision.

The shell rail, breadcrumb, palette, and Work quick-view and list hierarchy carry across both designs. Production moves category tabs into its navigation strip and adds scoped cross-object search, a refresh control and a summary for the current result. The first mobile row begins lower as a result. Production preserves the owner and review state on mobile, while the reference omits the owner column there. Review states and counts reflect each fixture's actual records. The project owner accepted the current Work layout after reviewing the desktop and mobile comparison. The acceptance includes the disclosed difference in mobile row placement and preserves owner and review-state visibility.

The provisional decision applies to the present visual target. Further refinement of the 390px mobile search hierarchy and other owner-identified areas remains tracked in [UI/UX refinement issue #114](https://github.com/ehsanasadi72/agentic-company/issues/114).

### Integrated verification

The built React application at [c43fbe3](https://github.com/ehsanasadi72/agentic-company/commit/c43fbe321d9cb126eba2954fce0b882a184301fa) passed all 130 production browser fixture checks across five viewports and both themes. The hosted receipt uses the identical source tree and fixture. A supplemental Work run also passed eight checks at 1366x768 light and 390x900 dark. It showed pending loading, populated rows, a read failure with clearly labeled previous rows, and a confirmed empty result after a successful retry. [Integrated verification record](../acceptance/assets/fnd05-20261206/integrated-work-verification.json)

The paired comparison identifies the same workspace and focal work items on both sides. Counts and workflow statuses follow each fixture's recorded state. The retained prototype hash, visual differences, keyboard and actual 200% zoom checks, exact integrated browser run and scoped owner approval form the FND-05 evidence. Broader workspace usability and real-service acceptance retain their separate cards.

