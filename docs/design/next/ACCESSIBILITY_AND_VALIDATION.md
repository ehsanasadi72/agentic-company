# Accessibility, usability and visual acceptance contract

Status: future requirements, not results. All execution belongs to Codex under the current ownership split. The source/design owner may inspect source and retained artifacts and document findings; that does not create a browser, accessibility, service or human acceptance receipt. Read [the program](README.md), [screen contracts](SCREEN_CONTRACTS.md) and [component contracts](COMPONENT_CONTRACTS.md) before applying this contract.

## Contents

1. Evidence boundaries and vetoes
2. Accessibility baseline
3. Finite environment and state matrix
4. Scenario obligations
5. Visual and usability rubric
6. Performance targets
7. Evidence record and historical findings

## 1. Evidence boundaries and vetoes

Keep these conclusions independent:

| Evidence class | Can establish | Cannot establish |
| --- | --- | --- |
| Source inspection | Recorded ownership, intended state mapping, implementation presence and a reproducible source concern | A rendered layout, observed behavior or measured speed |
| Concept/reference review | A proposed hierarchy and visual direction for named synthetic content | Production behavior or completed migration |
| Synthetic browser observation | Behavior and composition of the actual rendered frontend under declared fixtures | Backend permission enforcement, persisted effects or live model results |
| Disposable service observation | Behavior against the exact integrated API and fictional records | Live provider, identity-provider or production readiness outside its profile |
| Accessibility evaluation | Results of the declared automated and manual checks on complete named processes | Universal conformance from one tool score or one component screenshot |
| Representative-user session | Observed comprehension and task performance for those participants and tasks | Statistical proof of all users' satisfaction |
| Owner visual decision | Acceptance or requested changes for the exact reviewed candidate and scope | Automatic acceptance of unrelated features or future screens |

Block a phase gate when the changed journey has any of these unresolved failures:

- Private or previous-workspace data remains visible after a denied access/session transition.
- A control can apply a decision to a different target/revision than the one the user reviewed.
- Unknown, merely reported, untested or unreviewed output appears as verified success.
- An uncertain submit is presented as safe to repeat and can duplicate a paid or external action.
- A recoverable interaction discards an unsaved draft without an intentional discard path or truthful recovery explanation.
- A required task cannot be completed by keyboard, its focused control is hidden, or a modal traps the user without an exit.
- Primary content/actions are clipped, inaccessible or falsely replaced by an empty state at a required viewport.
- A feature is shown as usable when its production capability is not implemented or authorized.

An attractive screenshot or aggregate rubric score cannot override these vetoes. A broad redesign also remains incomplete while a critical user journey has a major unresolved usability defect. Record smaller cosmetic issues individually; do not hide them in a generic passed label.

## 2. Accessibility baseline

Target applicable WCAG 2.2 A and AA requirements for the complete declared process. The table below highlights implementation risks; it is not an exhaustive conformance checklist. Source links and their normative/informative distinction are in [reference research](REFERENCE_RESEARCH.md).

| Requirement | Product implementation and verification obligation |
| --- | --- |
| Text contrast, 1.4.3 | Normal text at least 4.5:1; qualifying large text at least 3:1. Check actual foreground/background pairs in light/dark, hover, selected, status, placeholder and overlay contexts. Use the criterion's documented exceptions accurately. |
| Non-text contrast, 1.4.11 | Required control/state indicators and meaningful graphics reach 3:1 against adjacent colors where applicable. Check field boundaries, focus treatment and selected tabs separately from text. |
| Text enlargement, 1.4.4 | At 200% text enlargement, labels, fields, notices and controls remain readable and operable. Do not fix clipping by reducing user-selected text size. |
| Reflow, 1.4.10 | At a 320 CSS pixel equivalent width, ordinary content needs no two-direction page scrolling. Record any essential two-dimensional exception, such as a diff or graph, and keep it contained with an accessible text/list alternative where useful. |
| Text spacing, 1.4.12 | No loss when applicable styles are overridden to line height 1.5, paragraph spacing 2, letter spacing 0.12 and word spacing 0.16 times the font size. Account for properties that do not apply to a particular script. |
| Keyboard, order and focus | Every actionable control works with keyboard; focus follows the reading/task order, remains visible, and returns meaningfully after a dialog or detail view. Native links navigate; buttons act. No positive-tabindex repair. |
| Focus obstruction, 2.4.11 | Author-created overlays never entirely hide the focused component. Product target: keep the complete target and indicator visible where practical, including behind sticky composers and action bars. |
| Pointer targets, 2.5.8 | Meet the 24 by 24 CSS pixel minimum or a documented criterion exception. Product target: 44 by 44 hit areas for frequent touch actions; a smaller icon can sit inside the larger hit area. |
| Dragging, 2.5.7 | Supply a single-pointer non-drag alternative for move/reorder interactions and a keyboard path. Board movement uses an explicit destination/action menu when enabled. |
| Names, roles and values | Give each control its programmatic name and state. Icon-only controls have accessible names; a tooltip is supplementary. Use real headings, landmarks, labels and table headers. |
| Status messages, 4.1.3 | Announce meaningful save, error, search completion and waiting-state changes without stealing focus. Batch streamed updates; keep the latest confirmed state inspectable. |
| Forms and authentication | Retain entered values, associate errors with fields and offer an error summary for multi-field failures. Preserve paste/password-manager support; identify any inaccessible external IdP step as a boundary, not a passed native login. |

The numeric focus outline and touch sizes in the [design system](DESIGN_SYSTEM.md) are product design choices. They are not a claim that every such value is mandated at AA. Existing historical contrast numbers apply only to their pinned palette; proposed tokens require fresh Codex measurement.

### Widget and assistive-technology obligations

- A modal has a named purpose, deliberate initial focus, contained keyboard sequence, inert background, visible close/cancel and logical focus return. Long review content must be reachable before destructive actions. If submit is uncertain, closing the dialog cannot claim cancellation of the server operation.
- A command menu or searchable picker declares editable/select-only behavior, popup semantics and selection rules. Escape closes without committing; Enter commits only the explicit active item. Do not intercept ordinary text editing or input-method composition.
- Tables keep header/row relationships. A responsive card conversion repeats the labels needed to understand each value. Virtualization, if later justified, must preserve reachable items, useful position information and a non-visual navigation strategy.
- Tooltips appear on focus as well as hover and are dismissible. Essential explanation belongs in persistent text or a disclosure, not hover-only content.
- Graphs expose a list or table of the same permitted nodes, edges and blockers. Color is supplementary to labels and shape. A graph may not reveal denied names or counts.
- Motion respects reduced-motion preference. Progress reflects recorded state; never animate an agent as working merely to fill a waiting screen.
- The proposed first human screen-reader profile is Firefox with Orca on Ubuntu/Kubuntu; freeze the actual versions in the work packet. Keep the existing Chromium/Linux browser profile for automated and pointer/keyboard observations. Add another supported platform through an explicit profile decision. Report a missing required profile as blocked or not run; a substitute needs a recorded scope decision. A headless accessibility-tree assertion does not substitute for a human assistive-technology session.

## 3. Finite environment and state matrix

Freeze browser/version, operating system, actual CSS viewport, device scale factor, actual zoom, theme, density, font-loading state and fixture version in every capture. Device scale factor or an image resize is not browser zoom. Defaults below are proposed coverage profiles, not observed measurements.

| Profile | Viewport / mode | Primary risk |
| --- | --- | --- |
| VP-01 | 1366 by 768 CSS pixels, 100% | Typical laptop working area, useful content above secondary configuration |
| VP-02 | 1440 by 900, 100% | Expanded shell, wide queue and detail composition |
| VP-03 | 1024 by 768, 100% | Collapsed secondary panes and no squeezed main form |
| VP-04 | 768 by 1024, 100% | Single primary panel and responsive navigation transition |
| VP-05 | 390 by 844, 100% | Touch navigation, form order, meaningful first Work row |
| VP-06 | 320 by 740, 100% | Minimum narrow layout and long mixed-direction content |
| VP-07 | 1366 by 768 starting window, actual browser zoom 200% | Historical UX-02 zoom/reflow regression and sticky controls |
| VP-08 | 1280 CSS pixel starting width, actual browser zoom 400%; record resulting effective width | WCAG reflow equivalent and usable detail/review controls |

Apply light and dark themes to VP-01, VP-05 and VP-06 for every newly migrated primary screen. A shared shell/token/primitive change also covers VP-02 through VP-04 and VP-07 in both themes, and VP-08 in each theme for the critical path. A component-only correction repeats the affected profiles plus the nearest changed breakpoint; it does not automatically rerun every unrelated feature. The integrated gate confirms all profiles across the screen set. Record any deliberate scope exclusion with its reason and affected requirement.

Test standard density everywhere it is supported. If compact density is implemented, cover the Work queue and technical tables at VP-01 and VP-03, plus resize to VP-05; compact desktop row geometry must not reduce touch hit areas. Font loading failure must keep text and main controls usable with the fallback stack.

### Role, content and state coverage

The catalog specifies the applicable cases for each screen. Use pairwise sampling for ordinary combinations and explicit adversarial intersections for the critical ones; do not claim an unexecuted full Cartesian matrix.

| Dimension | Required named cases |
| --- | --- |
| Access | Local owner; secured editor; independent reviewer; viewer; administrator; revoked session; archived workspace; wrong/removed Project authority where applicable |
| Data | Empty workspace; representative populated workspace; longer paginated queue; long title/URL/hash; English; user-authored Persian/English mixed text; no image/avatar; slow or failed font |
| Fetch | Initial loading; successful read; same-authority stale data after 5xx; no matches; partial page with continuation; forbidden/session change; offline/reconnect |
| Mutation | Dirty draft; field validation failure; pending submit; confirmed success; confirmed rejection; stale revision/conflict; unknown result; exact retry/status inspection |
| Agent work | Setup missing; ready with quote; queued; running; waiting for input; paused; cancelled; failed; unknown; completed but unsettled; settled output awaiting review |
| Review | Exact current candidate; superseded candidate; missing evidence; failed criterion; self-review denied; revoked source; no longer authorized reviewer |

Mandatory intersections include mobile + long mixed text, keyboard + error dialog, viewer + hidden mutation, stale quote + confirm, scope change + cached detail, unknown submit + refresh/Back, and exact review + replaced revision. A synthetic fixture may model these states; service evidence must separately verify their backend causes.

## 4. Scenario obligations

These stable Q IDs complement the screen/journey IDs. The catalog maps them to source cards and gates; they are not extra program cards.

| ID | Operator task | Required observable outcome |
| --- | --- | --- |
| Q01 | Enter the workspace and identify the starting action | Workspace identity, next action and available manual path are understandable without opening Settings first. |
| Q02 | Draft a request, change optional context, navigate to Assistant and return | Same-identity draft/attachments survive permitted transitions; navigation does not imply upload, save or paid execution. |
| Q03 | Inspect quote and initiate permitted model work | User can distinguish request saved, quote, consent, queued execution and actual response; changed quote blocks correctly. |
| Q04 | Find a task in a filtered/paginated Work view, inspect it and return | Filters, loaded depth, selection, scroll and row focus return where supported; partial pages are not mislabeled empty. |
| Q05 | Follow Mission dependencies and inspect a real deliverable | Current plan, blocker, output revision and source evidence are distinguishable; no placeholder artifact is presented as delivered. |
| Q06 | Review an exact candidate or request rework | Target, revision, review kind and consequences are clear; superseded or denied evidence cannot be approved. |
| Q07 | Resolve missing input, pause or continue supported work | Controls match the exact backend profile and attempt semantics; questions are not shown as attachable deliverables. |
| Q08 | Prepare an Agent and inspect capability readiness | Suggested metadata, configured model, granted tools and actual readiness are separate; an enabled Agent is not labeled as executing. |
| Q09 | Find a Knowledge source or Memory item and inspect provenance | Result scope/revision, private/shared state, expiry and unavailable source are clear; future memory features remain capability-gated. |
| Q10 | Configure, review and inspect a Routine occurrence | Exact template/trigger/allowance and actual occurrence status are clear; unsupported profiles cannot look active. |
| Q11 | Inspect a Workbench or software result | Job evidence, artifact identity, QA state and publication/review authority stay distinct. |
| Q12 | Resolve a settings/readiness problem | A safe direct link reaches the relevant setting, exposes only permitted controls, retains context and returns to the blocked task. |
| Q13 | Inspect protocol, registry or native GitOps state | Supported profile, candidate/release/runtime state and exact action consequences are visible without invented conformance or activation. |
| Q14 | Inspect evaluation and Operations evidence | Missing/skipped/failed/incomparable checks and unknown cost remain explicit; structural checks are not general quality scores. |
| Q15 | Recover from access loss, failure and uncertain submit | Unauthorized content is removed, permitted drafts are handled safely, and current status is inspected before another action. |
| Q16 | Complete critical actions with keyboard and assistive technology | Names, order, state announcements, focus return and modal escape are usable through the complete process. |
| Q17 | Use the same task on laptop, narrow view and zoom | Reading/action order remains useful, content reflows and optional panels do not displace the main job. |
| Q18 | Identify the product and explain what happened | Participants recognize a coherent workspace and can explain request, work, result and decision in ordinary language. Owner reviews brand quality separately. |

For every source card, assign at least its positive scenario, one recoverable failure, one scope/staleness case and any changed responsive/keyboard case. Record a rationale when a dimension is not applicable. All relevant state mappings remain required even if one screenshot cannot display them together.

## 5. Visual and usability rubric

Review populated screens and reachable exceptions, not just an empty hero or component sheet. Compare the same synthetic content, route, state, viewport and theme against the selected reference revision. Record departures as intentional contract decisions or defects.

Score each applicable dimension from 0 to 4: 0 unusable/absent; 1 major problems; 2 understandable with noticeable friction; 3 meets the contract; 4 notably clear and polished. Give a concrete observation for every score. Proposed target: at least 3 in each applicable dimension with no veto; do not average away a weak dimension.

| Dimension | Reviewer question and evidence |
| --- | --- |
| Task clarity | Can an unfamiliar operator identify the current object, its state and the next useful action? Capture the actual first action and misunderstandings. |
| Hierarchy and density | Do title, primary work, decisions and secondary detail have clear priority? Record competing primary actions, excessive nesting and displaced useful content. |
| Typography and reading | Are body, metadata, labels and long user content legible and aligned? Inspect populated queues, prose, forms and mixed-direction text. |
| Visual consistency and brand | Do surfaces, spacing, color, icons and restrained motion form one recognizable professional product? Note concrete departures rather than personal adjective-only judgments. |
| Interaction continuity | Are pending/error/return paths predictable, with drafts, scope and selection preserved appropriately? Record the full path, not only its final frame. |
| Responsive usefulness | Does narrow/zoom layout retain the main task before secondary material? Measure content displacement and inspect reachable actions. |
| Trust and comprehension | Can the operator distinguish model activity, accepted evidence, cost, review and external effects? Ask them to explain the consequence before confirming. |

### Representative-user protocol

Plan one formative round with at least five participants covering a first-time operator, a returning operator, a reviewer and an administrator; one person may cover more than one role. Include the owner for the product/brand decision and a keyboard/assistive-technology user when available. This is a practical research target, not a statistically representative sample. Record who and which roles were actually covered; missing coverage remains explicit.

Use neutral tasks rather than button names. Let participants attempt the task before help. Record completion, wrong turns, moderator prompts, lost drafts, time locating the next action, time locating the deliverable and whether the decision's scope was explained correctly. Record provider/service waiting separately from interaction time.

Proposed decision targets: at least four of five participants complete each critical supported task without procedural help; every participant understands a paid or protected action before final confirmation; no critical privacy or irreversible-action misunderstanding; repeat every failed critical task after correction. Use the actual denominator when participation differs. Do not convert a small sample into a universal success percentage. The owner records accept/request-changes for the named visual candidate after reviewing populated Home, Assistant, Work, a detail/review surface and a technical configuration surface in both themes and narrow form.

## 6. Performance targets

These are proposed objectives. They become evidence only after Codex records the host, browser, network, dataset, build and actual measurements.

- Adopt the current Web Vitals good thresholds as field objectives: LCP at most 2.5 seconds, INP at most 200 milliseconds and CLS at most 0.1, evaluated at the 75th percentile with mobile/desktop scope identified. See [REF-16](REFERENCE_RESEARCH.md). A handful of local samples is laboratory evidence, not a field percentile.
- For controlled local interaction checks, target visible pending feedback within 100 milliseconds of an eligible action and no lost keystrokes or focus during search/filter updates. Measure client feedback separately from API/provider completion.
- Preserve layout dimensions during loading; image/font/stream updates must not move the review or confirm action under a pointer. A deterministic skeleton is preferable to guessed percentage progress.
- Compare the same production-build profile before and after each shared layout migration. Investigate a greater than 10% increase in initial compressed route assets or route interaction duration before accepting it; record benefit and remediation rather than silently relaxing the baseline. This is a regression investigation trigger, not a claim that every 10% change is perceptible.
- Keep privacy-safe telemetry optional and aggregate. Do not record user prompt text, source content, credentials, private URLs or full artifact identifiers to measure UX.

## 7. Evidence record and historical findings

Store future receipts beneath a source-bound acceptance directory selected by the coordinator. A proposed location is docs/acceptance/design-next/{full-source-sha}/{case-id}/. Store only synthetic or explicitly sanitized material in Git.

Each receipt requires: case ID; design card/gate IDs; full source and reference SHAs; production build identity when used; clean/dirty status; timestamp; actor/role/profile; route and fixture/corpus version; authoritative target/revision; environment/viewport/zoom/theme/density; expected result; observed result; result class; commands and exits if executed; artifact paths and hashes; known limitations; reviewer identity; linked defect; and the next responsible owner. Never put secrets in these fields.

Use PASS, FAIL, PARTIAL, BLOCKED, SKIPPED and NOT_RUN. PASS requires an executed applicable check. NOT_APPLICABLE is an applicability decision with rationale, never a successful execution. Keep synthetic/service/live-provider/identity/human evidence separately typed. A screenshot receipt must say whether it is historical, reference, fixture-rendered or service-rendered.

Preserve [issue #114](https://github.com/ehsanasadi72/agentic-company/issues/114): provisional FND-05 approval did not grant final product-wide visual acceptance. The recorded mobile Work search hierarchy concern remains an explicit design case. Preserve [PR #139](https://github.com/ehsanasadi72/agentic-company/pull/139) as the integrated zoom/reflow source correction awaiting its exact-source Codex acceptance. The new design program does not rewrite either historical result or close the issue by documentation alone. Recheck current issue/PR state before future execution.

Final acceptance needs the applicable technical gates, complete journey evidence, recorded visual review and the owner's scoped design decision. Preserve the original M0–M9 ledger and denominator; a DSN gate is supplemental evidence and cannot silently accept an unrelated canonical card.
