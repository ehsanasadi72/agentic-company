# Journey work packet

Use one packet for one bounded route/decision path. Replace every field with an actual value; do not pass an unfilled template to an implementing agent. Read the selected screen contract rather than copying the whole redesign library.

## Required packet

| Field | Required content |
| --- | --- |
| Packet identity | Stable packet/card ID, revision and source SHA |
| Objective | One sentence describing the user's observable result |
| Scope | Journey ID, screen IDs, starting and ending routes |
| Actor | Current role/capability and private/shared scope; source of authority |
| Starting records | Synthetic fixture identity, exact relevant versions and initial states |
| Evidence | Owner report, screenshot, browser record or source observation; exact reference and limitations |
| Current friction | Concrete location/behavior and user consequence; separate hypothesis from observation |
| Target path | Entry → action → feedback → result → return |
| Content hierarchy | Ordered visible regions, required fields and primary action at each step |
| Action bindings | Existing client operation/component handler, domain owner, target/version, permission, pending and uncertain-response behavior |
| Read bindings | Existing data projection, scope, loading/error/partial semantics and current reauthorization |
| Layout | Shared component/token names and approved target plate; no independent numeric design system |
| Responsive behavior | What collapses/reorders/changes at shared breakpoints; 320/390px and 200% zoom cases |
| Interaction continuity | Keyboard/focus, Back/Forward, direct links, filters/scroll, drafts and invalidation |
| Reachable state table | Condition → visible message → action → preserved/cleared data |
| Write ownership | Exact current source paths, proposed new paths explicitly labeled, shared locks |
| Acceptance observations | User-visible outcome and precise negative cases; exact evidence type/owner |
| Dependencies | Missing backend/support profile, source contract or design decision; current safe behavior |
| Exclusions | Adjacent work and semantics this slice does not change |
| Completion report | Changed source, unresolved boundaries, Codex assignment, exact Git references |

## Example A — Work mobile search hierarchy

This example illustrates a filled specification pattern. It is not a recorded successful implementation.

**Objective:** a returning user can identify the first relevant task and open it without passing through two different search interfaces.

**Scope:** J16, S02/S06; /workspaces/W/tasks → actual manualTaskPath or taskPath → original Work view. Use the supported task kind; do not turn one route into the other.

**Evidence:** issue #114 records a 390px comparison where local search, global search and summary pushed the first Task row below the reference. Baseline routes and WorkInbox/WorkSearch show the source composition. The next design plate is a proposal; measure actual output later with Codex.

**Target hierarchy:** compact heading/action → one local Work search/filter row → concise applied filters/count semantics → task rows. Global search is opened from the shell trigger. The row preserves title, owner and exact state; secondary description/context expands only when useful.

**Actions:** local query changes only the authorized Work search; global trigger opens the existing command/search surface; row title navigates through the existing helper; row menu is a separate button. Do not change server filtering, result totals, role checks or request identities.

**State table:**

| Condition | Presentation/action | Continuity |
| --- | --- | --- |
| No matches | No matching work; Clear filters | Keep query visible until user clears it |
| Read failure | Cannot refresh this collection; scoped Retry | Keep only still-authorized prior data |
| Detail return | Restore the filtered list and selected row | Reuse current principal/Workspace/context-generation fence |
| Scope changed | Load the new authorized collection | Clear old results and prior confirmation state |
| Long title at 320px | Wrap title; retain owner and state | No whole-page horizontal scrolling |

**Ownership:** freeze the actual selected WorkInbox.tsx/.css, WorkSearch.tsx and shell/CommandMenu consumer paths at current develop. Route/authorization changes are excluded. Shared shell edits reserve the shell lock separately from Work-list edits.

**Codex observations:** local search still returns scoped work; global search is reachable by pointer/keyboard; no duplicate search block at 320/390px; first row preserves meaningful identity; open/detail/Back restores the same list context; role/Workspace change with an in-flight response does not leak old content. Record light/dark and actual 200% zoom. Do not report the old 115px discrepancy as newly measured.

## Example B — Assistant returns from missing model setup

**Objective:** an owner resolves a model blocker and continues the same authorized request without retyping it or reusing a stale quote.

**Scope:** J02, S04/S18/S19; existing Assistant route → current Models and spending anchor → same draft/conversation.

**Target path:** preserve private draft and allowed attachments → show action-specific blocker → open exact Settings section → save the current configuration → return → refresh current readiness/input manifest/quote → show model/provider and maximum reservation → confirm once through the existing operation.

**State boundaries:** identity/Workspace changes invalidate private selections; changed source/model/price/capacity invalidates quote; setup save does not send the draft; uncertain model confirmation uses the existing current-state/read path instead of a fresh paid request. An operator without setup permission receives a safe blocker, not secret-bearing configuration fields.

**Completion:** user can state what was saved, whether a provider was invoked, which model was selected and what maximum cost was authorized. Codex verifies actual calls, scope invalidation and draft/Back behavior; the design reviewer assesses clarity separately.

## Small-context handoff prompt

    Implement the assigned design card at the pinned current source revision.
    Read DESIGN.md, this filled packet, the selected screen/journey sections,
    and only the shared component/token contracts used by this slice.
    Preserve the listed routes, source authority, state meanings and request identities.
    Use the frozen write paths and locks. Complete the entry-to-return path.
    Record missing backend support as a dependency; do not simulate production success.
    Update the source/change record and Codex handoff with exact acceptance scenarios.
    Do not run or write tests, builds, validators or deployment work under the
    current source-owner assignment. Codex owns those gates.

If a necessary implementation detail remains ambiguous, inspect the named source owner and resolve the smallest compatible choice. Escalate only a concrete conflict involving domain semantics, scope, authority, required API changes or irreversible behavior. Continue independent authorized work without inventing evidence.
