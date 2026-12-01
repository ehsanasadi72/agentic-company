# FND-05 visual target checkpoint

Status: source mapping prepared; acceptance remains open pending same-fixture visual review and required plan/docs evidence. This document does not approve an alternate visual design or mark FND-05 done.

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

- **Home:** the production composition retains the outcome heading, compact request composer, next-action strip, work focus and workspace/team context. At 390px it remains readable. At 320px in both light and dark themes, the request textarea can shrink beside the primary action and its placeholder is clipped; the current review adds a full-width rule and geometry assertion; the first CI run caught that the placeholder still needed a larger minimum height, so that correction is included in the latest revision.
- **Work:** the production List view is readable at 320px, with filters and status labels contained. The earlier browser matrix did not capture the production Board view even though the accepted reference includes it; the current review adds a separate Board capture and column assertion.
- **Mission:** the production surface presents the actual recorded advice, task-version reference and work report. It does not claim a generic immutable document or a universal approval action; this is an intentional current-data substitution pending the native delivery milestones.
- **Access failure:** the protected result is hidden after access is revoked and the operator is offered an explicit retry-access action.

These observations are model-assisted visual inspection of synthetic browser evidence, not human or representative-user acceptance. The same-fixture reference/production comparison, keyboard and zoom review, and user acceptance remain open. FND-05 must not be marked done from the screenshots alone.

## Required acceptance matrix

Compare the same populated fixture on reference and production, recording exact capture/source IDs. Include 1366x768, 1440 desktop, 1024 medium, 390 and 320 CSS pixels, both themes, keyboard and 200% zoom where applicable. Record populated, empty, loading, error, stale and forbidden states. Document a necessary real-data substitution separately from a layout mismatch. Reject clipped primary actions, lost focus, misleading success, broken contrast and whole-page horizontal overflow. A matching palette is not enough.

Review the historical production captures from [CI run 46506749565](https://github.com/ehsanasadi72/agentic-company/actions/runs/46506749565), including its read-only and Local journey artifacts, against the accepted reference. Those tests are source-bound historical evidence, not a new screenshot review of this commit. No live model, real IdP or representative-user acceptance is implied. Record exact observed discrepancies, relevant screenshots, correction decisions and current check results before completing FND-05. Do not invent a new screenshot or claim the matrix passed from a source-only checklist.

The latest 320px correction applies a top-level max-width 360px rule with a 62px minimum textarea height; the browser assertion verifies at least 60px of rendered field height as well as a non-overlapping submit action.


The 320px browser failure on the exact candidate measured a 44px textarea despite the narrow CSS rule. The current correction uses a layout effect to set the responsive minimum height before paint and observes subsequent composer resizes; the browser check asserts computed and inline 62px minimum height as well as actual geometry. Re-run the exact browser matrix before accepting FND-05.


The M1 local command menu is part of the production navigation acceptance: it opens with Ctrl/Cmd+K, searches only current-workspace pages and accessible project records, filters actions by live workspace capabilities, supports arrow/Enter navigation and Escape focus return, and is exercised at the existing viewport/theme matrix. The command menu is a local route/action index; it does not search arbitrary private records or bypass page authorization.


The shared design-system evidence includes a synthetic component sheet at `/__design/components`, captured at the browser viewport/theme matrix. The same browser check verifies mixed-direction Persian/Latin content and a 200% zoom layout. Semantic text/status token contrast is computed from the actual light/dark `light-dark()` source pairs by the appearance test; the current measured pairs are recorded in [design-system contrast record](../design/DESIGN_SYSTEM.md). These checks do not replace manual focus/keyboard inspection.


The responsive navigation matrix now asserts all seven primary workspace areas and the Projects/Missions/Goals secondary destinations. Desktop checks the persistent area rail and direct Knowledge route/back navigation; narrow widths open the modal workspace drawer, select Team, verify it closes, and preserve the active workspace URL.


The Home partial-failure fixture deliberately returns HTTP 500 for the review queue while keeping the current workspace tasks/projects available. Acceptance verifies that Home explains the review count is unknown, continues to show recorded work, and never substitutes a false zero. The normal review source is restored before the next check.


The Home empty-state fixture clears the scoped synthetic missions, review queue, inbox and project preview, then verifies that Home presents the first-outcome empty card and a manual Create a task destination. The separate Local journey exercises the persisted create/read path; this visual fixture remains read-only and does not fabricate a saved task.


The command-menu browser scenario injects a synthetic foreign-workspace Project into the read fixture and verifies it never appears in search. It then changes the fixture principal to a read-only viewer and verifies Create task, Settings and Review decisions are absent; restoring editor capabilities restores the permitted action set. No command in the menu bypasses the route's own server authorization.
