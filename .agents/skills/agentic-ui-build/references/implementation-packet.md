# UI implementation packet

Use this template for one bounded card. Values in an actual assignment must name current sources and a selected reference. The packet is a coordination record; writing a path here does not reserve it automatically.

## Packet fields

| Field | Required content |
| --- | --- |
| Identity | Card ID, exact current develop SHA, branch, owner and design reference revision |
| User outcome | One sentence describing the result the user can reach through the normal route |
| Route and scope | Actual parsed route, Workspace/Project/private scope, actor role and direct-link/Back behavior |
| Current source | Small set of modules, data selectors/readers, action endpoint owner, status mapper and existing CSS owner |
| Design contract | Screen ID, relevant CMP IDs, state rows, shared tokens and precise layout mode |
| Write paths/locks | Exact files and shared component/token/route/API/schema locks; proposed new path clearly labeled |
| Data truth | Actual available fields, counts and supported actions; missing fields become named dependencies |
| Interaction | Entry, input, preflight where required, submit identity, pending, result and return path |
| Invalidations | Workspace/actor/Project/access generation, changed revision/quote, late read and unknown submit outcome |
| Responsive | Standard laptop and compact composition; context rail behavior; long-content/zoom handling |
| Accessibility | Semantic roles, labels/help/errors, focus order/return and expected keyboard behavior |
| Acceptance handoff | Positive and reachable negative scenarios, fixture IDs and exact evidence Codex must produce |
| Exclusions | Concrete unrelated source paths/capabilities preserved, not a generic promise to avoid all changes |
| Completion record | Source commit/PR, changed contracts, NOT_RUN gates and unresolved dependency owners |

## Recommended small assignment shape

Keep one user outcome and a small set of cohesive source owners. A shared component change may require coordinated consumers; enumerate them rather than allowing every page to be edited. A cheap implementation model should receive the assigned card, this packet, its screen/component sections and the relevant source files. It should not need the whole program or invent its own design system.

If the work needs an unplanned status, new capability, changed permission, missing endpoint or incompatible component API, stop that specific dependent edit and write the conflict with a proposed contract. Continue independent source work. Do not fake the behavior with local state or broaden the assignment silently.

## Example: Work query and first-item hierarchy

This example is illustrative, not an active reservation or a claim of implementation.

- Outcome: a returning user can find a Task and open its detail while retaining the current query, filters and list position.
- Source: inspect `WorkInbox.tsx`, `WorkSearch.tsx`, current route/controller, `WorkInbox.css`, actual list row component and shared token owner at the assigned SHA.
- Presentation: one Work title, one contextual task search, applied filter chips, List/Board switch and real work rows. Global navigation/search stays in the shell on compact screens. Preserve title, owner and precise state in compact rows.
- Data: use actual query results and cursors. Label loaded/partial coverage. Do not create a workspace total from page length.
- Exceptions: successful empty scope, filtered zero, refresh error, revoked access, late prior-query response and missing detail target.
- Return: preserve filters, view and safe scroll/selection for the same actor/Workspace; a changed scope clears stale private state.
- Handoff: Codex checks the exact synthetic populated fixture at 1366×768, 390 and 320 CSS pixels, both themes, keyboard and 200% zoom. Source-only work records those cases as NOT_RUN.

## Source review checklist

1. Trace every visible action to its actual behavior; link navigation and mutation buttons remain distinct.
2. Confirm one styling owner per changed component family and deliberate legacy alias cleanup.
3. Confirm the new composition does not remove a consequence, current blocker, owner or exact revision necessary for the decision.
4. Confirm failure, stale and unknown states do not become empty, successful or automatically retried.
5. Confirm the same packet identifies what Codex needs to verify; no tests/build/browser checks are run by the source owner.

Use the [shared design system](../../../../docs/design/next/DESIGN_SYSTEM.md), [component contracts](../../../../docs/design/next/COMPONENT_CONTRACTS.md) and [validation contract](../../../../docs/design/next/ACCESSIBILITY_AND_VALIDATION.md) for the exact rules. The record above is implementation guidance, not evidence that the rules have passed.
