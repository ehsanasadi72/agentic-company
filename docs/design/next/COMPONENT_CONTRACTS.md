# Shared component and interaction contracts

Status: **proposed redesign requirements**, based on source `d204b06d15038c7e1f758fe3faacf9e3827002fd`. These contracts describe future source work. They do not claim new React exports, API fields, behavior or acceptance already exist.

## Contents

1. Reuse and ownership
2. Component inventory
3. Forms and asynchronous operations
4. Search, queues and detail navigation
5. Evidence, approval and execution
6. Dialogs, notifications and accessible interaction
7. Data-rich surfaces and extension areas
8. State fixtures and implementation output

## 1. Reuse and ownership

Extend the existing system. `apps/web/src/ui/Primitives.tsx` currently exports `UiButton`, `UiBadge`, `UiEmpty`, `UiSectionState`, `UiPanel`, `UiField`, `UiPageHeader`, `UiDialog` and `UiDrawer`. `UiButton` currently supports primary/secondary/quiet variants and pending state. `UiField` currently supplies label/children only. `UiSectionState` covers loading/error/forbidden/empty/ready/stale. These are useful source foundations; the richer behavior below requires explicit implementation cards.

`tokens.css` owns semantic style roles; `ComponentSheet.tsx` owns synthetic examples. Domain modules continue to own authorization, routes, status mapping, quotes and revision identity. Prefer composing a domain-specific surface from primitives over building one universal component with dozens of authorization props. Shared primitives must not invoke model, review, tool or external-effect APIs themselves.

Proposed new component filenames are chosen at assignment after checking current source. A component ID below identifies a design contract, not an instruction to create exactly one file. Freeze props and event meanings in the selected card; do not make a new global store, frontend framework, CSS framework or component library a prerequisite.

## 2. Component inventory

| ID / component | Anatomy and default behavior | Existing owner / integration point |
| --- | --- | --- |
| CMP-01 Page header | Breadcrumb when useful; one title; optional one-line context; one principal action; secondary actions nearby; no repeated Workspace heading inside the page | `UiPageHeader`, `WorkspaceView.tsx`, page modules |
| CMP-02 Navigation item | Icon + visible label in expanded mode; current state; optional authoritative bounded count; compact accessible name; role-aware destination | `workspaceNavigation.ts`, `routes.ts`, shell modules |
| CMP-03 Button and action group | Primary/secondary/quiet; explicit destructive treatment; pending label retains intended operation; icon-only has name; group wraps in reading order | `UiButton`, `tokens.css` |
| CMP-04 Field and validation | Persistent label, input, optional help, field error; associated IDs; required marker explained; error summary links to invalid controls | `UiField`, actual form modules |
| CMP-05 Status badge | Domain + precise label; optional icon; tone secondary to text; timestamp/details when uncertainty matters | `UiBadge`, `taskStatus.ts`, `workBoard.ts` |
| CMP-06 Section state | Different loading, refreshing, partial, empty, no-results, stale, failed, forbidden and unsupported presentations | `UiSectionState`, `UiEmpty`, data-owner modules |
| CMP-07 Contextual search | One named scope; query; applied filter chips; clear; available/partial result label; no inferred global total | `WorkSearch.tsx`, Knowledge search, actual controllers |
| CMP-08 Queue/table row | Title link, owner, precise state, Project/Mission context and optional time; local overflow menu; checkbox only when a real batch action exists | `WorkInbox.tsx`, `ManualTasks.tsx`, lists |
| CMP-09 Board item | Same identities and status meanings as list; compact essential metadata; accessible list alternative; drag only if authorized transition exists | `MissionTaskBoard.tsx`, board owners |
| CMP-10 Detail/inspector shell | Object title, state, main result/plan, primary next action; named sections; contextual secondary details; stable direct link and return context | `ui/EntityInspector` family, `MissionsPanel.tsx`, detail modules |
| CMP-11 Request composer | Objective first; optional context/attachments disclosure; explicit actual destination/action; retained private draft | `AssistantFlow.tsx`, `ConversationsPanel.tsx`, Home composer owner |
| CMP-12 Model quote and consent | Actual provider/model, input scope, ceiling/currency and stale conditions; explicit exact confirmation; update requires fresh review | `ConversationReadiness.tsx`, `PlanModelRequest.tsx`, `TaskNativeRunPanel.tsx` |
| CMP-13 Run progress and controls | Exact Run status/reason; supported next control; event order; cost and result separate; unknown remains unresolved | `RunHistory.tsx`, native run detail owners, `TaskNativeRunPanel.tsx` |
| CMP-14 Decision/evidence panel | Exact target/revision; review type; evidence summary; missing/failed criteria; consequence-specific action; clear human/Agent provenance | `ReviewInbox.tsx`, `MissionDocuments.tsx`, `ReviewRevision.tsx`, `OperationReviewSurface.tsx` |
| CMP-15 Artifact preview | Real format/type, exact revision and access; safe rendered content; source/QA details; download only if authorized bytes exist | `MissionDocuments.tsx`, `MissionResults.tsx`, `ResponseEvidence.tsx` |
| CMP-16 Budget/usage summary | Estimate, reservation, reported usage, settled amount and unknown separated; currency visible; no zero substituted for unavailable | `ModelBudgetPolicy.tsx`, `UnknownModelRuns.tsx`, model-run owner |
| CMP-17 Dialog/drawer | Named purpose; one bounded task; focus containment/return; explicit close/cancel; narrow full-width-with-gutter layout | `UiDialog`, `UiDrawer` |
| CMP-18 Notice and notification | Title/cause/action; severity matches domain; persistent blockers remain local; transient success supplemental | Shared notice implementation selected at assignment; attention/Inbox owners |
| CMP-19 Tabs/disclosure | Tabs for parallel views of one object, disclosures for optional detail; keyboard semantics selected deliberately; stable selected state when route-backed | Existing local section navigation and page modules |
| CMP-20 Revision diff/history | Before/after identity, changed fields/content, source timestamp and scope; unavailable history explicit; approval not transferred to new revision | `ResourceHistory.tsx`, `CodeDiff.tsx`, `WorkspaceVersionControl.tsx` |
| CMP-21 Graph/relationship view | Bounded authorized nodes and edges, type/legend, selected node detail, list equivalent; no graph edge creates a grant | `TaskDependencyMap.tsx`, `TeamStructureExplorer.tsx`, `features/maps` |
| CMP-22 Configuration section | Purpose title, concise current state, edit action, required setup explanation; sensitive values redacted; advanced fields local | Settings panels, `AgentConfiguration.tsx`, model/access/tool panels |
| CMP-23 Capability/readiness item | Supported/unsupported/configured/blocked distinctions; current action scope; next permitted setup link | `ui/ActionReadiness` family, Team/Agent/Protocol owners |
| CMP-24 Attachment/source selection | Exact item revision/type/size/visibility, removal, denied/changed state; consent tied to actual manifest | `ConversationAttachments.tsx`, `AssistantContext.tsx`, `RunReferencePicker.tsx` |

Every changed component has standard, long-content and compact examples plus the reachable exceptional states. A screenshot of its clean default does not establish the contract.

## 3. Forms and asynchronous operations

### CMP-03 / CMP-04: actions and fields

Use the shared `UiButton` for actions and an actual link for navigation. Keep button `type="button"` by default; submit is explicit at the owning form. Preserve a clear named action during pending state (`Saving request…`, `Confirming request…`). Keep enough inline space to avoid moving adjacent controls when pending starts. Disable duplicate submission while the exact request is pending, but do not assume disabled styling alone provides idempotency.

If the domain permits cancellation, cancellation is a separate operation with its own supported state. Dismissing a dialog does not imply cancellation of a committed remote request. A visually quiet Cancel must still be legible and reachable.

Field anatomy is label → control → help/error. Associate label and control; connect help/error with `aria-describedby`; use `aria-invalid` only when invalid. Keep a field-specific message close to the field and focus an error summary or the first invalid field after submission according to form size. The summary uses linked field names. Required input must not rely solely on color or placeholder text. Placeholder gives an example, not the only label.

Preserve entered text after retryable failures. A 409/stale version state says which reviewed object changed and offers a refresh/review path; do not overwrite a newer object with a retained old form. Keep draft data scoped to actor, Workspace and target identity. Sensitive provider credentials are not persisted in browser draft storage. Permission loss removes protected loaded data and prevents resubmission; preserve only safe user-authored drafts if the domain policy explicitly permits it.

Forms have a primary save/confirm action and a local cancel/back path. Inline autosave is allowed only if the existing API and conflict contract support it and the state is shown truthfully. Do not invent autosave to make a screen seem simpler.

### Async presentation contract

The following is a presentation vocabulary, not a new domain status enum or generic API response schema.

| Presentation state | Keep/show | Available actions |
| --- | --- | --- |
| Initial loading | Stable content skeleton or concise status; actual page heading remains | Navigate away; no actionable stale approval |
| Refreshing same scope | Previously authorized content may remain with refresh indication | Safe navigation; mutations need current domain preflight |
| Partial | Available sections and a precise missing-source/coverage label | Retry missing section where safe; never imply full totals |
| Empty | No records exist in the exact successfully loaded scope | Relevant authorized first action |
| No results | Query/filter applied to a loaded scope | Clear query/filters; no claim that Workspace is empty |
| Error | Section-specific problem and retained safe draft/context | Retry read; inspect errors without leaking secrets |
| Stale | Explicit prior timestamp/snapshot description | Refresh; block exact review/start based on stale authority |
| Forbidden/revoked | Redacted unavailable state; private data cleared | Safe navigation or permitted access-help path |
| Archived | Visible permitted history with archive meaning | Only actual read/unarchive operations allowed by domain |
| Unsupported | Named unsupported action/profile | Supported alternative or setup documentation, no fake start |
| Unknown mutation outcome | Exact submitted identity and uncertainty | Inspect/reconcile via supported API; no blind new send |

Loading skeletons do not expose private titles from another actor/Workspace. A failed refresh after authority invalidation is forbidden/unavailable, not a license to retain prior protected rows.

## 4. Search, queues and detail navigation

### CMP-07: contextual search

Label the target (`Search tasks`, `Search knowledge`) rather than using a generic placeholder everywhere. Global navigation/search stays in the shell. A task query and an optional global query must not both permanently precede the Work list on narrow screens. Search results show type, scope and useful snippet only when their authoritative reader permits it.

Bound query requests according to actual API semantics. Debounce only reads, not writes, and cancel/ignore stale responses with request generation. Workspace, actor, Project, query and access-generation changes invalidate the old result set. A result link reauthorizes detail content. Preserve independent result-type cursors; do not invent a global result count from loaded pages. Keyboard focus remains in the input while results update unless the user selects a result.

Applied filters use named removable chips and an accessible Clear all action. An unavailable filter option does not imply a valid empty set; show its load/error state locally. Keep a disclosure for less common filters and count the applied filters on its control.

### CMP-08 / CMP-09: queues and boards

Queue information priority is title → state/owner → Project/Mission → supplementary time. Use actual domain labels, including `Needs input`, `Awaiting review`, `Blocked`, `Outcome unknown` where supported. Do not compress all unfinished work into `Active`. Do not show a primary Run action on every row.

Use semantic table markup when the user compares aligned columns; use a semantic list for responsive variable-length work summaries. Do not build an ARIA grid merely to style a table. At narrow widths, expose the same identities as a readable stacked row; do not hide the owner or status. Sorting and pagination must follow actual server support; if sorting is only among loaded rows, label that scope.

Opening detail preserves query, filters, selected view, loaded pages and useful scroll/focus return. An overlay inspector is suitable for brief inspection; a long document, plan edit, diff or review has a stable full-detail path. Browser Back must behave as expected for actual navigations, and a copied link must locate the same scoped object rather than require local-only selection state.

A board has the same business semantics as the list. Column counts identify loaded scope unless authoritative totals exist. Do not add drag-and-drop transitions that bypass review or contradict the server state machine. Provide a keyboard-accessible alternative to any implemented drag action. A board may scroll horizontally in its own named region; it must not create whole-page horizontal overflow.

### CMP-10: detail composition

Default detail order: identity and precise current state; actual result when present, otherwise current objective/plan; next required decision; linked tasks/sources/evidence; optional technical metadata. Keep discussion and activity identifiable as different record types. A technical Run ID is inspectable/copyable but does not displace the task title as the main heading.

Use one contextual rail when helpful; follow the shared available-width rule. On narrow screens the rail becomes a named disclosure or later section, not a compressed second column. A fixed decision footer must not cover the evidence it asks the user to approve. The selected revision is visible in both the evidence heading and decision summary.

## 5. Evidence, approval and execution

### CMP-11 / CMP-24: composing a request

Put the objective first. Optional Project context, sources, attachments, specialist and mode remain available through clear controls. Required information for the selected operation is shown before its confirmation. Do not require a Project, model or conversation title for operations that do not need them.

A file selection is not necessarily an upload; a saved request is not a provider send. The CTA must match the actual stage. Keep attachment identity, type, size and visibility inspectable. Source revision changes invalidate the exact manifest/quote where required. Removing an attachment removes it from the next proposed request; it does not claim deletion of an already retained server artifact.

Private draft continuity uses the existing actor/Workspace/context generation rules. Home → Assistant → Back preserves user-authored text and selected context within those rules. Do not copy private conversation content into shared work discussion simply because it has a Task link.

### CMP-12 / CMP-16: price, allowance and consent

The compact confirmation summary shows the selected Agent/model/provider, information classes to be sent, tool/effect scope where applicable, maximum incremental reservation and currency, and the exact action being confirmed. Detailed context and price revisions are inspectable. Showing a quote does not reserve cost or prove readiness forever.

Display estimate, maximum reservation, known reported usage and settled charge as different values. `Unknown` is not zero. Currency is always shown; USD and Codex credits never share an unlabeled aggregate. If a prior attempt is settled and continuation creates a new reservation, explain the incremental amount without implying a new Task or changed attempt unless that is the actual domain operation.

Any change to target, model mapping, output limit, source manifest, price, capacity or relevant authority clears the old positive readiness/quote. A late prior response cannot restore it. An uncertain confirmation response first inspects the actual request identity; a new request key is not a retry strategy.

### CMP-13: Run progress

Show recorded lifecycle facts. The primary visible message describes the current reason and next action: queued, working, awaiting input, paused, finished, failed or unknown, only as supported by the Run family. An indeterminate indicator is appropriate when no reliable percentage exists. Do not generate estimated percentages, fake tool calls or artificial waiting events.

Actions are derived from supported controls and current state. Pause at a safe boundary, cancel before a send and request reconciliation are different operations. Closing a panel does not cancel execution. A Run history item identifies its exact family, Run ID, attempt/parent where available, timestamp and known result/settlement. A completed Run can still have an unaccepted business output.

Information hierarchy: reason and next action first; current output or waiting question second; compact usage/allowance third; trace/configuration/checkpoint detail in a named disclosure. Do not expose hidden chain-of-thought or raw provider secrets as a progress feature.

### CMP-14: decision and evidence

An approval surface must show target identity, exact revision/hash representation, decision kind, consequence, current evidence and the actor's current ability to decide. It must distinguish plan approval, document acceptance, advisory review, QA receipt acceptance, configuration activation and an external effect.

Evidence rows state their actual type and verdict. An Agent report remains a report. An available artifact remains available bytes. A passing selected QA suite identifies its tested revision and scope. Missing criteria stay visible; an aggregate positive badge must not hide a required failure, blocked check or not-run check.

The action binds the exact target/revision through the existing API. If the underlying target changes while open, retire the ready action and explain the need to inspect the new revision. If another reviewer already decided, show the current authoritative result and preserve prior local notes as a clearly unsent draft when permitted. Do not replay an old approval on a replacement revision.

Request changes should collect a useful reason and show where rework is linked. Human decisions and Agent advice have distinct authorship. Local confirmation must not be presented as independently authenticated second-person review.

### CMP-15: artifact preview

Lead with useful content. Put filename/type, revision, owner/scope and available review state in a compact header. Present provenance and sources nearby without requiring a technical inspector to understand the output. Unsupported media gets an honest metadata/download view only if download is allowed; do not show a rendered preview created from guessed content.

Use the domain's safe renderer. Links, Markdown/HTML and imported widget content cannot bypass sanitization, origin or tool-authority rules. Recheck access for preview and download; metadata access does not imply byte access. A revoked source can make derived content unavailable; do not continue displaying a cached preview solely because the original request succeeded.

## 6. Dialogs, notifications and accessible interaction

### CMP-17: dialogs and drawers

Use a modal for one bounded task, such as selecting context, confirming a precise effect or editing a small object. Long configuration, multi-step investigation and large documents use a normal route/detail surface. Drawer appearance does not change modal semantics.

Every modal has an accessible title, visible close or cancel control, appropriate initial focus, focus containment and return focus. Initial focus may go to the heading/description for a complex destructive decision so the consequence is read before an action. Escape follows the modal's cancellation contract; it must not silently abort an already submitted operation. After a successful action, focus returns to the updated row or stable queue heading if the triggering row no longer exists.

Use `showModal()` and the existing `UiDialog` behavior where appropriate. Audit its current focus behavior before extending it. Do not assume the present primitive already handles every form error, nested overlay or permission-loss case. Avoid nested modals; replace content or return to the parent flow with preserved state when a bounded sub-selection is necessary.

### CMP-18: notices and attention

Persistent blockers appear beside their affected section/action. A toast may confirm a reversible save, but cannot be the only source of a required decision, error, cost change or unknown outcome. Do not clear errors automatically before the user can read them. New read states use polite announcements; urgent blocking action errors may use alerts without repeatedly announcing an entire page.

Notification content identifies what happened, the affected object and a safe next action. Use current authorized counts and recipients. Notification visibility is not itself a grant to open private content. Do not infer completion from an occurrence created, an event accepted or a queued job.

### CMP-19: tabs and disclosures

Choose semantics based on behavior. Route navigation is links with current-page state; it is not an ARIA tab widget. In-page tabs use the expected tablist/tab/tabpanel relationships and keyboard behavior. Disclosures are named buttons or native details where suitable, communicate expansion state and retain focus. A collapsed group must not contain a hidden focused control.

Avoid serial accordions that force the user to open several unrelated sections to perform one primary task. Put optional details behind disclosure; keep the objective, consequence, required inputs and next action visible.

## 7. Data-rich surfaces and extension areas

### CMP-20: diffs and history

Identify both sides, resource kind, exact revisions and whether the comparison is current or historical. Give a change summary before the raw diff. Preserve meaning for unchanged, added, removed and unavailable fields with text/icons as well as color. Show sensitive/private content only if its authoritative reader allows it now.

Side-by-side comparison may use an intentionally scrollable region. Provide unified view on narrow screens and for reading order when supported by the actual diff type. Do not silently truncate changed content that is necessary for approval. Unsupported large diffs expose a bounded unavailable/partial state with a safe download or detail path only if that operation exists.

### CMP-21: graphs

A graph is an optional representation of existing authorized relationships. Display a clear purpose, legend, bounds/partial-coverage label and selected-node details. Provide list/table equivalents for essential relationships and actions. Keyboard navigation follows a deliberate pattern selected during implementation; a canvas-only picture is not the sole access path.

Do not render every Workspace relationship by default. Scope to the selected Mission, Team, source or release. Clustering, hidden nodes and missing results are labeled. A drawn connection does not prove access, running state, semantic truth or completed dependency evidence.

### CMP-22 / CMP-23: configuration and future capability surfaces

Group settings by the user's purpose: model access and spending; people and permissions; tools/connections; operations; Workspace lifecycle. Each group has a concise current state and local action. Provider setup forms preserve field-specific error/context and leave secrets hidden after save. Never expose a database/worker detail as a mandatory first-run step unless the operation actually requires it.

Capability items distinguish **supported**, **configured**, **ready for this action**, **blocked**, **disabled** and **not supported in this profile** as permitted by the actual service. A healthy worker heartbeat does not prove a specific Agent can execute a tool. Show one current blocker with a permitted remediation link and an inspectable list for remaining blockers.

Future Memory Studio, Registry, Protocol Studio, Evaluation Arena and Release Center use these same building blocks. Their existence in this program does not activate pending backend scope. Design future source, extraction, evaluation and promotion states as proposed contracts; current production may show only its supported subset with accurate labels.

## 8. State fixtures and implementation output

For each selected component/card, include the smallest relevant fixture set from this matrix in its Codex handoff:

| Fixture | Required observable distinction |
| --- | --- |
| Fresh Workspace, no model | Manual work remains available; priced actions show named setup |
| Realistic populated work | Correct hierarchy with long titles, owners, dates, actual decision state |
| Empty vs filtered zero | Different copy and next action |
| Slow read vs failed read | Appropriate current loading/error; no fabricated empty records |
| Scope or role changes | Protected content cleared; old response cannot repaint it |
| Version changes during review | Exact stale action retired; new revision inspected |
| Duplicate click/uncertain response | Same request handled without hidden repeat mutation |
| Unknown paid/effect outcome | Inspect/reconcile shown; no false success or automatic retry |
| Long Persian/English content | Correct direction/isolation, intact copy, usable reflow |
| 320/390 and laptop widths | Main content usable; owner/state/actions visible; rail collapsed |
| 200% zoom, keyboard, reduced motion | No hidden decision/focus/essential content; motion preference respected |
| Both themes | All semantic roles and interaction states have real pairings |

The source author supplies the chosen component IDs, exact source paths, domain owner, props/events, affected route, token migration and reachable states. Codex supplies actual checks and artifacts under [the validation contract](ACCESSIBILITY_AND_VALIDATION.md). Record source integration, behavioral verification, visual review and owner preference separately. No count of implemented components becomes a claim that the redesigned product has been accepted.
