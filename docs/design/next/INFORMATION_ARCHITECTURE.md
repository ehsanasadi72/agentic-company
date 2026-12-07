# Information architecture and navigation contract

Status: proposed redesign contract, 2026-12-07. Source baseline: d204b06d15038c7e1f758fe3faacf9e3827002fd. This document describes the intended presentation and migration boundaries. It does not claim that a new screen, route or capability is implemented or accepted.

## Contents

- Product structure and terminology
- Canonical navigation and route map
- Shell, search and disclosure
- Detail, return and draft state
- Authority and privacy
- Migration sequence and completion

## Product structure and terminology

The product is a workspace for directing and reviewing work. The interface must answer five questions in order: **What do I want done? Who owns it? What is happening? Where is the result? What should I do next?** Runtime configuration is available at the point it becomes relevant.

| Object | User-facing meaning | Presentation rule |
| --- | --- | --- |
| Workspace | A scoped place for a team and its work | Keep its name visible in the shell; switching it invalidates prior scoped views. |
| Task | A piece of work with an owner and expected result | Show a durable detail destination, actual state and next action. |
| Mission | Coordinated work with an approved plan and criteria | Present outcome, plan/tasks, outputs and decisions together. |
| Project | Related work, sources and execution boundaries | Keep optional where the underlying operation permits; do not imply that a background Project selection grants execution access. |
| Goal | A target connected to work and check-ins | Show progress only from actual records; do not infer completion from task counts alone. |
| Agent | A stable specialist identity with configured capabilities | Lead with role and supported abilities; distinguish setup from successful operation. |
| Assistant | A private place to develop a request and inspect proposals | Explain whether an action saves work or starts paid execution. |
| Output | An actual artifact or response with its applicable provenance | Distinguish a conversational answer from a versioned deliverable. |
| Decision | An authorized action on an exact target and revision | Show what the action changes, who may decide and what evidence exists. |
| Knowledge | Authorized source material and its revisions | Show content first, then provenance/access; source visibility is checked again on open. |
| Memory | Versioned reusable context governed by its own lifecycle | Keep source, inference, review and sharing distinct; planned memory capabilities remain gated. |
| Run | One recorded execution identity | Show operational state separately from business completion and cost settlement. |

Use these labels consistently in navigation, headings, empty states and links. Keep technical identifiers in secondary metadata or the inspector. Preserve user-authored names and mixed-direction text; do not rename a user's object to fit a layout.

## Canonical navigation and route map

Recommended target: preserve the existing **seven main destinations**. This is a deliberate redesign choice to reduce migration risk and training cost, not a requirement to preserve the old visual composition. Improve grouping, reading order and disclosure inside those areas. New top-level destinations require a concrete user job and a route/deep-link migration record; optional ecosystem features alone do not justify another navigation item.

Let W mean the actual Workspace UUID. All routes below exist at the inspected baseline. Path helpers and validation in apps/web/src/routes.ts remain authoritative.

| Main destination | Existing route families | Target internal organization | Route owner / helper |
| --- | --- | --- | --- |
| Home | /workspaces/W and /workspaces/W/overview | Start or continue; decisions; relevant work | workspacePath; WorkspaceDashboard.tsx |
| Assistant | /workspaces/W/assistant; /assistant/CONVERSATION | Workspace Assistant, history and selected context | workspaceAssistantPath; ConversationsPanel.tsx |
| Assistant, specialist subview | /workspaces/W/conversations; /conversations/new; /conversations/new/AGENT; /conversations/CONVERSATION | Specialist conversations, grouped under Assistant in the shell | conversationPath; newConversationPath; newAgentConversationPath |
| Assistant, retained Task-assistant entry | /workspaces/W/conversations/assistant; /conversations/assistant/CONVERSATION | Preserve the distinct taskAssistant semantics and links | taskAssistantPath; no silent identity rewrite |
| Work | /workspaces/W/tasks; /tasks/new; /tasks/TASK | All work, manual task creation/detail, list/board filters | manualTaskPath; newManualTaskPath; WorkInbox.tsx |
| Work, Missions | /workspaces/W/missions; /missions/new; /missions/MISSION; /missions/MISSION/tasks/TASK | Coordinated work and exact Task detail | taskPath; MissionsPanel.tsx |
| Work, Projects | /workspaces/W/projects; /projects/PROJECT | Project context and linked work | projectPath; ProjectsPanel.tsx |
| Work, Goals | /workspaces/W/goals; /goals/GOAL | Goals, check-ins and contextual routines | goalPath; GoalsPanel.tsx; RoutinePanel.tsx |
| Inbox | /workspaces/W/reviews; /reviews/attention; /reviews/improvements/IMPROVEMENT | Decisions, work needing attention and an explicit improvement review entry | inboxAttentionPath; skillImprovementPath |
| Team | /workspaces/W/team; /team/agents/AGENT; /team/agents/AGENT/configuration | Specialists and organization; profile/configuration | agentPath; agentConfigurationPath |
| Knowledge | /workspaces/W/knowledge; /knowledge/SOURCE; /knowledge/SOURCE/REVISION | Sources, content, memory and reusable Skills | knowledgeSourcePath; KnowledgePanel.tsx |
| Settings | /workspaces/W/settings, with existing section hashes | Models and spending; Access; Tools; Repositories; Configuration versions; Operations; Workspace | Existing settings sections and useLinkedSection |

Global entry routes are / for the Workspace directory and /workspaces/new for creation. Invalid paths remain a clear not-found state. The development-only component sheet /__design/components is not a customer destination and must not expose customer records.

### Hash and query compatibility

The inspected Settings composition contains #model-settings, #identity-operations, #tool-connections, #repository-setup, #version-control and #workspace-lifecycle. Retain valid anchors during any visual regrouping, expand the corresponding disclosure and move focus to its heading. Existing Mission links may include a review query and Work lists have their own view/filter state. Audit the actual producer and consumer before moving that state.

Do not invent /settings/models, /memory, /runs, /arena or /protocol-studio deep links in a visual patch. A named subview can initially use the current route plus local accessible navigation. If persistent URL state is needed, the coordinator must freeze an additive route/hash/query contract, backward compatibility, authorization and Back/Forward behavior first.

## Shell, search and disclosure

Use the dimensions and breakpoints in [Design system](DESIGN_SYSTEM.md). The shell contains the workspace switcher, seven destinations, global search trigger, theme/account controls and a clear current location. Keep icon and text labels together in the expanded state; compact navigation retains accessible names and tooltips that also work on keyboard focus. Mobile navigation is an explicitly opened drawer, not a horizontal strip of all destinations.

Do not place setup, model prices, worker health or architecture diagrams permanently in the primary navigation. A contextual readiness blocker may link to the exact authorized Settings section. Technical controls remain available through purpose-based Settings and the related object's inspector.

### Search has two jobs

1. **Local search** belongs to the current collection, such as task search in Work. It retains that collection's filters and result scope.
2. **Global search** is opened from the shell and uses only the existing authorized result kinds. Its caption identifies the Workspace and available coverage. Results show type, title, permitted context and destination; loading, partial coverage and unavailable detail have explicit states.

At narrow widths, Work shows one local search row. Global search is not rendered as a second permanent field above the first task. Issue #114 is the historical motivation, not proof that the redesign passes. Opening a global result must reauthorize its target. No hidden or inaccessible result contributes a displayed title, snippet or total.

### Progressive disclosure by purpose

Use three levels:

- **Primary:** the work content, current decision and essential status.
- **Context:** sources, related work, owner, relevant permissions and exact revision.
- **Diagnostics:** Run calls, detailed cost, identifiers, receipt hashes, raw error metadata and configuration history.

Keep the first two levels reachable without navigating away from the work when space permits. A diagnostic inspector is collapsible and independently scrollable only when keyboard and reading order remain coherent. Never hide a blocking condition, paid cost confirmation, unknown outcome or destructive consequence in diagnostics.

## Detail, return and draft state

### Detail presentation

A full record has a stable route. Large Task/Mission/Agent/Knowledge content opens as a page or a route-backed detail pane. A dialog/drawer handles a bounded action, such as selecting sources or confirming a quote. Avoid full record editing inside stacked dialogs. At most one modal owns focus at a time.

On laptop layouts, show a secondary rail only if the primary content remains useful under the shared width contract. On narrow layouts, detail replaces the list visually; the list's logical return state survives. Avoid rendering an off-screen but keyboard-focusable duplicate of the hidden pane.

### Navigation-state contract

An implementation work packet must define the owner of every state field:

| State | Recommended owner | Persistence boundary |
| --- | --- | --- |
| Workspace, object, source revision | Existing route helpers | Reload and direct link; always reauthorize |
| Shareable supported list filter/view | Existing URL policy or explicitly reviewed additive query contract | Back/Forward and direct link; validate values |
| Queue cursor, scroll offset, focused row | Existing scoped return state | Same principal + Workspace + authorization generation; refresh if invalid |
| Unsent text and selected attachments | Existing private draft owner | Same identity/scope; retain on recoverable failure, clear on identity change |
| Quote, permission snapshot, request readiness | Exact current server response | Invalidate on relevant scope/version change; do not restore as authority |
| Pending mutation identity | Existing request identity lifecycle | Exact replay/reconciliation; never generate a new request merely because the UI timed out |
| Open disclosure/tab | Per-page UI state or reviewed preference | Must not restore unauthorized content or override an exact deep link |

The baseline Work return implementation already checks identity, Workspace and pending-read context generation. Preserve and generalize it intentionally rather than replacing it with an unscoped browser-storage key.

### Focus and return rules

- A deliberate route change focuses the new primary heading unless an exact anchor or restored row is the intended destination.
- Closing an action returns focus to its trigger if present and authorized; otherwise use the closest page heading or surviving row.
- Returning to a queue restores its filter, selected row and position. If the record moved or disappeared, explain the update and choose a stable nearby position.
- Browser Back/Forward must restore navigation, not submit an action or repeat a provider request.
- A direct detail link does not assume a prior list exists; provide the owning collection link.

## Authority and privacy

Authorization is server-owned. UI hiding and ActionButton are usability layers, not a grant. For every visible action, bind the actual operation, required role/capability, exact target/version, pending state, success projection and uncertain-response behavior. Use existing Access.tsx and current client/endpoint rules.

Private Assistant conversations do not become shared because a Task or Mission links to them. A Project association is not a sharing operation. Historical artifact metadata and bytes must be authorized consistently. An unauthorized user sees neither stale cached content nor counts/snippets from a previous user.

On sign-out, identity switch, Workspace switch, role change, source revocation or expired session, clear or withhold the relevant scoped content and pending confirmations. Preserve only drafts that the actual policy permits. Distinguish forbidden, unavailable and transient read failure without disclosing whether a hidden record exists.

### Action vocabulary

Use explicit result verbs: Save task, Review plan, Confirm model request, Request changes, Attach output, Reconcile outcome, Pause routine. These are examples whose exact endpoint support must be verified. Do not label every operation Run, Approve or Done. A proposed unsupported action is documented in the capability backlog and is not exposed as an enabled control.

## Migration sequence and completion

1. Freeze a source-pinned route/action inventory and the target IA in one reviewed packet.
2. Move shared shell/navigation and page-header behavior through common primitives.
3. Implement one complete J01/J03/J05 path with realistic populated records before broad screen migration.
4. Migrate remaining screen groups while preserving old routes and authority.
5. Bring future surfaces into the same components only when their backend support profile exists; maintain a separate interface contract for planned states.
6. Have Codex verify route history, focus, authorization invalidation, mobile/zoom and exact ordinary-entry scenarios. Product/brand acceptance remains an explicit reviewed outcome, not a route-count metric.

Read [Journeys](JOURNEYS.md), [Screen contracts](SCREEN_CONTRACTS.md) and [Agent execution guide](AGENT_EXECUTION_GUIDE.md) for bounded implementation packets. This document makes no new canonical card accepted and adds no M10 milestone.
