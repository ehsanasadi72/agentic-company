# Redesign implementation record

## Scope of this change

This pass establishes a stronger visual and interaction reference and upgrades the project-local design workflow. It contains:

- An updated [DESIGN.md](https://github.com/ehsanasadi72/agentic-company/blob/751d8cc1719d55b449da1f874969a9931533a3e7/DESIGN.md) that separates current production tokens from the proposed target.
- A [specific redesign contract](REDESIGN.md) for screen priorities, journeys, visual treatment, state semantics and acceptance.
- Updated journey, build and review skills, connected through [AGENTS.md](https://github.com/ehsanasadi72/agentic-company/blob/751d8cc1719d55b449da1f874969a9931533a3e7/AGENTS.md).
- An [interactive reference](prototype/index.html) with synthetic records and local browser behavior.

The production React screens, API contracts, database schema, worker behavior and authorization rules have not been migrated by this documentation/reference change. The design is a proposal for evaluation; it has not been represented as user-approved or verified against real agents.

Source baseline reviewed: `3d65962a99948d625937e0b346e6c3de0ea47ba2` from `docs/ui-ux-guidance`. This keeps the pre-existing design work reviewable and avoids overwriting concurrent changes to the application.

## Reference use

### Ecosystem research follow-up

The [ecosystem reference record](ECOSYSTEM.md), reviewed on 2026-11-30, adds the user's requested tools, primary sources, identity ambiguities and proposed adaptations. It informs contextual collaboration, actionable attention views, understandable specialists, runtime capability boundaries and recovery. This follow-up is documentation research; it does not change the published prototype, production application, dependencies or runtime support.

The strict documentation build's four repository-source links were changed to explicit GitHub source URLs. Design pages are included in the documentation navigation. Validation results for this follow-up must be reported separately from the original prototype's browser checks below.

### Running the reference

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

Not performed by this reference change. Production journey verification and representative-user evaluation belong to the corresponding migration phase.
