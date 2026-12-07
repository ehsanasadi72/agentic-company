# Workspace redesign specification

> The owner-authorized [2026-12-07 product design program](next/README.md) now defines the detailed future redesign. The specification below is retained as historical design input. Its recovery-only freeze does not override the new request; current backend authority and historical evidence remain binding.

The [ecosystem reference record](ECOSYSTEM.md) retains the design-only research and proposed adaptations. Use it as inspiration tied to an observable journey, not evidence that third-party runtimes or adapters are implemented.

**Historical recovery implementation authority:** the supplied workspace-experience-v2 target was fixed for this recovery. Follow [RECOVERY.md](RECOVERY.md) before applying the general redesign options below. Production content and permissions remain authoritative.


Status: proposed design direction for product evaluation and incremental implementation. Fundamental presentation changes are in scope. This specification does not claim user acceptance, production migration or real-agent execution.

## Contents

- [Purpose and mental model](#purpose-and-mental-model)
- [Ecosystem-informed priorities](#ecosystem-informed-priorities)
- [Information architecture](#information-architecture)
- [Screen composition](#screen-composition)
- [Four complete journeys](#four-complete-journeys)
- [Visual direction](#visual-direction)
- [Shared interaction patterns](#shared-interaction-patterns)
- [State and evidence contract](#state-and-evidence-contract)
- [Responsive and accessible behavior](#responsive-and-accessible-behavior)
- [Evaluation fixtures and acceptance](#evaluation-fixtures-and-acceptance)
- [Implementation boundaries](#implementation-boundaries)

## Purpose and mental model

Make Agentic Company a capable, understandable workplace for directing a team and reviewing what it delivers. Use durable work and outputs as the organizing surface. Use conversation to help users define, investigate and refine that work.

The design should serve three situations, often occupied by the same person: starting a useful piece of work, returning to follow its progress, and reviewing a plan or result. Do not require users to understand the whole data model before starting.

| Concept | User-facing meaning | Consequence |
| --- | --- | --- |
| Workspace | The shared place where a team works | Keep active workspace scope visible |
| Project | Related work and sources | Keep optional where the domain allows independent work |
| Task | A piece of work with an owner and expected result | Give it a durable detail view and direct URL |
| Mission | Coordinated work with a versioned plan | Connect plan, tasks, deliverables and decisions |
| Agent | A specialist role with configured capabilities | Separate identity, configuration and observed activity |
| Assistant | Help defining requests and proposing next steps | Distinguish proposals from saved work and authorized execution |
| Decision | An authorized judgment about a specific target | Show exact scope, revision, evidence and consequences |
| Goal | A measurable target connected to work | Keep it discoverable without making it a universal prerequisite |
| Knowledge | Versioned sources available under an access scope | Show provenance where the material is used |

## Ecosystem-informed priorities

Apply the following proposed priorities while preserving the state, scope and acceptance contracts in this document:

- Connect a mission's brief, collaboration, assigned specialists, output versions, evidence and next decision in one working surface. Use the actual deliverable as the main review area.
- Make Home and Inbox explain which items need the current user and why. These are views over existing records, not replacements for task, run, review or QA semantics.
- Present each specialist by role, owner, capability and readiness; expose runtime and model configuration when needed. Keep project sessions and private context scoped.
- Retain requests, attachments and selected sources through missing-prerequisite setup and recovery. Explain the last successful step and supported continuation when execution fails.
- Keep technical graphs, traces, detailed runtime operations and cost breakdowns available in context. Preserve a useful daily workspace on laptop and narrow screens.

Evaluate these priorities through the [shared scenario and proof criteria](ECOSYSTEM.md#priority-and-proof) before expanding the feature set. Optional protocol adapters and recurring execution need explicit backend contracts and their own validation. The native execution lifecycle remains authoritative; external agent runtimes are not required or scheduled by this research.

## Information architecture

Retain the seven recognizable destinations for the first implementation: **Home, Assistant, Work, Inbox, Team, Knowledge, Settings**. Their visual arrangement may change. Keep route identity and workspace scoping stable or provide an explicit migration with redirects.

Use a text-and-icon desktop sidebar with a persistent workspace identity. Preserve an explicit compact option and the user's choice. The current application already has navigation expansion; the improvement concerns its defaults, clarity and persistence.

Within Work, expose useful views such as **All work**, **My work** and **Needs attention**, with **Tasks, Projects, Missions and Goals** identifiable as secondary destinations. Views and entity types are different concepts; do not create an unexplained stack of similar tab bars.

Show context in a restrained heading or breadcrumb. Put global workspace controls in the shell and object actions beside that object. Keep the current actor and relevant permissions discoverable around protected actions without repeating an administrative banner on every content section.

For fast navigation, a command menu can initially index known routes and available actions. Cross-record search requires scoped APIs and must not be implied by a decorative search box.

## Screen composition

### Home

Use a clear heading and one useful starting surface. For a returning operator, prioritize pending decisions, work requiring attention and continuation of current work. For a first visit, provide meaningful examples and an action-specific readiness cue. Preserve available manual work when no Agent profile or model exists.

Keep the main work list readable and the next action specific. Use a secondary team or context area only when it helps orientation. Avoid large empty metric cards. Label partial counts as recent or loaded; use workspace totals only when an authoritative aggregate is available.

Use one shared new-work entry across Home and the shell. A transition to Assistant must retain the request, files and selected context, and the button must describe that transition accurately.

### Assistant

Put the current request and its intended recipient/mode first. Keep Assistant guidance, direct Agent conversation and private notes distinguishable. Show useful example requests before the first interaction, then prioritize the ongoing conversation and linked work.

Present proposed tasks or a plan as structured, editable work with an explicit next step. Identify whether the action saves a request, requests a priced model response, creates a record or authorizes execution. Preserve the existing cost, scope and permission boundary relevant to that action. Creating an empty conversation need not be confused with sending a message.

### Work

Use a compact toolbar with search, common views, active filter chips and a visible Filters action. Reveal less frequent fields in an organized panel. Keep List and Board as presentations of the same records and status rules.

Rows should expose title, owner, precise business status and essential project or mission context. Put long descriptions in details. Open a contextual inspector for short inspection tasks when space permits; provide a full detail route for longer work and direct links. Preserve filters, selection and scroll position when returning.

### Mission

Make this a distinctive working surface. Lead with the outcome, accountable owner, meaningful current state and available next action. In a review state, give the actual deliverable the largest useful area; show linked tasks, contributing roles and sources beside or below it.

Use Overview, Tasks and Evidence as clearly named views where they match the content. A current plan can lead before work begins; a blocker can lead when it prevents continuation. Keep these changes within a recognizable structure. A separate recorded-activity area summarizes actual events; deeper traces remain accessible in their own context.

### Inbox

Separate decisions from informational updates and work needing attention. Each decision should identify the target, relevant version, reason for review and consequence of each available action. Keep the output and its evidence close to the decision. After a confirmed decision, return to the same queue or the next selected item.

### Team

Show role, capabilities, action-specific readiness and related work before provider details. Offer a direct Add an agent path and identifiable team templates. Preview the profiles and relationships a template creates, including remaining configuration. Do not equate profile count with operational capacity.

A relationship map is a secondary view for understanding collaboration. An agent card may show recorded contributions, but an identity badge must not imply that the agent is currently executing.

### Knowledge and Settings

Knowledge combines source search, a readable list and a content/revision inspector. Preserve access scope and provenance. Connect references to the work that uses them when the API records that relationship.

Organize Settings by purpose: models and spending, tools and integrations, members and access, operations. Provide relevant links from missing-prequisite messages. Operators without permission need an understandable explanation and a supported next step.

## Four complete journeys

| Journey | Entry and path | Observable acceptance |
| --- | --- | --- |
| First useful outcome | Home in a new or partly configured workspace → describe or select an example → inspect the proposed next step → save the appropriate work/request → see owner, scope and next action | A newcomer can explain what was saved, whether a model was invoked and what happens next. Manual tracking remains usable without irrelevant setup. |
| Continue and inspect | Home, Work or a direct link → inspect expected result, owner, current state and output → take the available action → return | Filters, selected context, draft and return position survive the transition. Direct URLs work. |
| Review a result | Inbox or Mission → open exact artifact/revision and evidence → inspect decision scope → record the authorized decision → see confirmed outcome and continue | A reviewer can identify the evidence and explain what the decision authorizes. Stale or superseded targets cannot silently receive a decision for a newer revision. |
| Prepare a specialist | Team or a prerequisite link → define role → select required capabilities/context → configure applicable access → inspect readiness | A user can distinguish a saved profile, configured access and an observed successful capability. Partial setup has an honest saved state and recovery path. |

Use current endpoint contracts to implement each step. Do not silently make several writes atomic, automatically invoke a model, or execute a tool because a prototype presents a short path.

## Visual direction

The proposed reference uses a light, warm-neutral work area with an ink navigation surface, deep teal/green actions and restrained cobalt emphasis. Its dark counterpart uses graphite surfaces and clear text contrast. Preserve the product's identity while making each work surface more deliberate.

These are starting design values, not claims that production tokens have already changed:

| Element | Target |
| --- | --- |
| Main typography | Readable 14–16px body; 28–32px page headings; generally 12–13px metadata |
| Navigation | Approximately 216px on a wide desktop; clear text labels; controlled compact and narrow presentations |
| Prose and forms | Usually a 640–760px reading region; size to actual content and available width |
| Queues and comparisons | Use the useful canvas width; adjust visible columns and secondary details intentionally |
| Controls | Common desktop height about 36–40px; larger effective touch targets where needed |
| Spacing | Use a small shared scale based on 4, 8, 12, 16, 24 and 32px |
| Surfaces | Page, primary content and a restrained raised layer; stronger shadows for overlays |
| Color | Action, selection and status have separate semantic roles; use neutral treatment for recorded claims |
| Shape and icons | Consistent control and panel radii; one coherent line-icon family; stable role identifiers |
| Motion | Brief transitions tied to confirmed changes; support reduced motion; no synthetic live feed |

Give each page a composition suited to its job. Work should look like a usable queue, conversation like a readable exchange, and review like an inspectable artifact with evidence. Avoid reproducing the same large bordered card for every surface.

Use realistic populated content when judging visual quality. Empty space should improve grouping and reading, while important controls and content remain legible. Do not shrink essential text to fit a fashionable layout.

## Shared interaction patterns

**Actions.** Use one prominent action for the current decision. Use secondary or quiet treatment for alternatives and cancel. Keep actions local to their object; do not put a prominent Cancel button at the far edge of a page while its form is elsewhere.

**Forms.** Use consistent labels, required/optional treatment, useful examples and a local action footer. Start with necessary fields; reveal purposefully named optional sections. Keep entered values after errors. Use explicit confirmation only at the relevant protected boundary. Where a long form warrants a separate route, preserve return context and unsent work.

**Drawers and dialogs.** Use a drawer for short inspection or editing while retaining a queue; use a full page for a complex Mission or substantial artifact. Label dialogs, provide a visible close action, contain keyboard focus when modal, and return focus to the opener. Browser Back must respect route-based details.

**Async feedback.** Put progress near the initiating action. Prevent duplicate pending writes and distinguish request recorded from completed execution. Keep useful content visible during safe refreshes; label stale observations. Unknown external effects require inspection or reconciliation, not an unqualified Retry button.

**Discoverability.** Keep core destinations visible, contextual capabilities beside their work, and specialist details under accurate labels. Keyboard shortcuts accelerate visible actions. Show disabled or unavailable features with an actionable reason when that helps the user's current job.

## State and evidence contract

The following production mappings are grounded in `apps/web/src/taskStatus.ts`, `apps/web/src/workBoard.ts` and [architecture](../ARCHITECTURE.md). They describe presentation, not new state transitions. Keep existing precedence: plan readiness and owner/prerequisite conditions can override the basic row state; QA remains a separate field and may determine the attention queue.

| Authoritative field or record | Display meaning | Tone and action implication |
| --- | --- | --- |
| Work item `pending` without a higher-priority condition | Pending | Neutral; inspect or assign/start only as permitted |
| Work item `active` | Task started | Active; does not establish an executing Agent or completed output |
| Work item `human_in_progress` | Manual work in progress | Active; preserve the human owner |
| Work item `review_ready` | Advice needs review | Attention; inspect the exact response and evidence |
| Work item `reviewed` | Advice reviewed | Neutral recorded outcome; not task completion, independent QA or release approval |
| Work item `human_reported_done` | Completion reported | Neutral recorded claim; not independently verified completion |
| Work item `needs_changes` or `blocked` | Changes requested or Blocked | Attention; name the reason and supported next action |
| Readiness `plan_review`, `earlier_plan`, `attempts_exhausted` | Plan needs approval, Earlier plan version, Attempt limit reached | Attention; inspect the relevant plan/history, preserve start/retry restrictions |
| Owner issue or unfinished prerequisite | Exact owner/capability/prerequisite label | Attention; retain the dependency and role context |
| Work report `reproduction`, `patch_candidate`, `local_validation` | Reproduction evidence recorded, Patch candidate recorded, Local tests recorded | Neutral evidence; local validation remains separate from independent QA |
| Functional QA `review_accepted` | QA accepted | Scoped positive state; does not assert deployment or another external outcome |
| Other functional QA states | Existing precise QA label, such as QA queued, QA running, QA awaiting independent review or QA blocked | Preserve the separate QA label and relevant queue placement |
| Queued model request or saved conversation/message | Request/message recorded or the actual dispatch state | Do not imply a response was produced or the business task succeeded |
| External effect record with uncertain result | The recorded unknown/uncertain outcome | Show evidence and a supported reconciliation path; do not auto-repeat the effect |

Do not convert all recorded outcomes into a green Done badge. Do not use prototype labels as new enum values. A presentation label such as “Needs your review” can summarize an authoritative pending decision, while the detailed task and QA labels remain inspectable.

Show only counted entities with a defined scope. Current Home summaries use a recent subset for some values; a redesign cannot rename those values as workspace totals without changing their data source. No-agent setup must not globally disable manual work or deterministic Assistant functions.

## Responsive and accessible behavior

Check the actual work area at 1440 and 1366×768, at 1024, and at narrow widths such as 390 and 320 CSS pixels. Replace secondary side panes with stacked content, a contextual disclosure or a full detail view when their width would compromise the main task. Preserve access to the same actions.

Use semantic controls, visible keyboard focus, associated labels and useful error messages. Keep focus stable after updates and announce meaningful async results. Test long titles, long identifiers and mixed-direction user content. Support zoom and reflow; contain genuinely two-dimensional tables, boards and diffs within their own regions.

Measure text contrast against the actual surface. Ordinary text needs at least 4.5:1 and qualifying large text 3:1 under WCAG AA. The WCAG 2.2 AA pointer-target rule is 24×24 CSS pixels or its stated exceptions; approximately 44px touch targets are a product design preference, not a claim that AA requires 44px everywhere. Individual checks do not establish complete conformance.

References: [contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html), [target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html), [reflow](https://www.w3.org/WAI/WCAG22/Understanding/reflow.html).

## Evaluation fixtures and acceptance

Use the same data, viewport and role for before/after comparison. The [interactive reference](prototype/index.html) is a synthetic design fixture; it does not substitute for production service testing.

| Fixture | What it resolves |
| --- | --- |
| New workspace with manual tasks and no agents | First useful action and context-specific setup |
| Populated Home, Work and Mission with a draft and source revisions | Hierarchy, useful density, role visibility and output inspection |
| Long queue, long title and mixed-direction text | Scanning, layout containment and text handling |
| Pending review, superseded revision and restricted role | Evidence selection, exact decision scope and permissions |
| Missing model/tool configuration or unavailable owner | Clear readiness and appropriate continuation |
| Failed/stale read, delayed write and unknown effect | Feedback, duplicate prevention and recovery |
| Empty results after filtering | Useful no-results state without losing active filters |

For each changed journey, record whether a user can select the correct starting action, complete the task without help, explain the result and return to their prior context. Observe wrong turns and repeated navigation. Separate time spent waiting for providers from time spent understanding the interface. Ask about visual quality separately from completion.

For a broad redesign, retain three reviewable screenshots at the same representative desktop width: Home, Work and Mission, plus a narrow example. Include both themes when changing their visual system. Internal evaluation and fixture checks do not establish representative-user acceptance.

## Implementation boundaries

Presentation changes can reuse current records, routes, authorization and components. A task inspector, consistent form footers, clearer action hierarchy, better navigation defaults and a local command menu are primarily frontend work.

Global record search, authoritative workspace aggregates, live activity, trustworthy completion estimates and atomic setup across multiple records may require backend capabilities. Check those contracts before presenting the feature as available. Remote MCP tool invocation remains planned in the current alpha; a redesigned integrations page must preserve that readiness boundary.

Migrate by complete journeys using the [implementation plan](IMPLEMENTATION.md). Keep the reference's fake data and local persistence outside the production API path. Convert demonstrated patterns into shared React components and production semantic tokens rather than importing the reference as a second application.

