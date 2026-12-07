# Screen and interaction contracts

Status: proposed whole-product redesign, 2026-12-07. Source baseline: d204b06d15038c7e1f758fe3faacf9e3827002fd. Source paths are current entry points, not blanket write ownership. Re-read the exact implementation SHA before assignment. No screen below is claimed implemented or accepted by this document.

## Contents

- Common contract and state matrix
- S01–S05: entry, shell and Assistant
- S06–S12: work, output and review
- S13–S17: team, Knowledge and Skills
- S18–S25: configuration, ecosystem and operations
- S26–S32: cross-product contracts
- Per-screen migration packet

## Common contract

Each screen uses the shared dimensions, typography, tokens and components in [Design system](DESIGN_SYSTEM.md) and [Component contracts](COMPONENT_CONTRACTS.md). The screen-specific hierarchy below is normative for the proposed target; pixel values belong to the shared system so implementers cannot invent a separate scale per screen.

The named actions express existing domain intents. A work packet must bind each enabled control to its actual current client operation and endpoint/permission. An absent operation creates a backend dependency; it does not authorize a new endpoint, client-side grant or fake success state. A read-only user receives a useful read projection and only current authorized actions.

**Desktop/laptop:** one page heading and one primary decision, main content before diagnostics, optional contextual rail only when shared minimum widths are met. **Narrow/zoom:** one useful pane at a time; ordered content, explicit back/close, preserved draft/queue state, no whole-page horizontal overflow. Boards, code diffs and genuinely two-dimensional data may have a named contained region with an accessible alternative.

### Shared state matrix

| State | Required presentation | Allowed recovery |
| --- | --- | --- |
| First load | Stable skeleton/placeholders matching the actual layout; accessible loading status | Cancel navigation or retry only after a real read failure |
| Background refresh | Keep still-authorized prior data, identify refresh and prevent stale decisions | Refresh current data; clear when authorization is no longer valid |
| Empty collection | Explain the collection and one permitted useful next action | Create/import/setup only when supported and authorized |
| No matches | Show active scope/filter context and an explicit clear action | Adjust or clear filters; do not imply the workspace is empty |
| Partial coverage | Identify which sources/kinds were searched and which are unavailable | Continue available reads; never invent global totals |
| Forbidden/unavailable | Safe explanation without hidden title/content leakage | Return to authorized collection; request access only if an actual path exists |
| Validation failure | Inline field error plus summary/focus where appropriate; retain values | Correct input; preserve request semantics |
| Pending mutation | Exact action/target is pending; block duplicate conflicting actions | Wait or inspect current state; no success until recorded |
| Stale target | Show that a version changed; retain allowed draft separately | Refresh/review new target; require a fresh exact confirmation |
| Unknown outcome | Explain what is and is not confirmed, including reserved cost where relevant | Existing read/reconciliation path; no automatic resend |
| Failed read | Distinguish network/service failure from empty/forbidden | Scoped retry; preserve safe navigation |
| Unsupported capability | Honest capability/support description at the relevant setup or action boundary | Supported alternative or documented dependency; no enabled dummy control |
| Archived scope | Read-only historical view with current access checks | Existing unarchive path only if authorized; no hidden writes |

Task progress, Run state, review, QA, release activation and external effects retain distinct source-owned labels. Use taskStatus.ts/workBoard.ts and the actual operation projection. Do not infer completion from a green icon, animation or total task count.

## S01 — Workspace directory and creation

**Job:** enter the right workspace or create a useful one. **Sources:** apps/web/src/App.tsx, WorkspaceDirectory.css, WorkspaceLifecycle.tsx; existing home/create route branches. **Routes:** / and /workspaces/new. **Journeys:** J01/J16.

**Anatomy:** product identity and account context; heading; one Create workspace action if allowed; list/cards with name, purpose, current access and authorized recent context; compact search if needed. Avoid a large empty hero pushing existing work below the fold. Creation is a focused form with required name/purpose fields from the actual schema, optional supported template, validation and a clear Save workspace result.

**State/actions:** loading, no workspaces, no matches, inaccessible previous workspace, failed creation and uncertain save. Do not infer membership from a local preference. A saved workspace opens its real destination; no fabricated sample work is inserted as real progress.

**Responsive/return:** cards become one column; long names wrap without hiding the selection. Account and creation remain reachable on keyboard. Returning from a workspace preserves only permitted directory filter/position.

## S02 — Workspace shell, navigation and global search

**Job:** know where you are and reach a useful destination. **Sources:** apps/web/src/App.tsx, WorkspaceView.tsx, workspaceNavigation.ts, routes.ts, useRoute.ts, shell/, ui/CommandMenu.tsx. **Journeys:** all.

**Anatomy:** workspace selector; seven text-labeled areas; location/breadcrumb; shell search trigger; theme/account utilities. Follow [IA](INFORMATION_ARCHITECTURE.md) for the actual route aliases and grouped sections. Keep Shell and page headings from repeating the same title twice.

**State/actions:** active area reflects nested routes; global search is scope-labeled and bounded to authorized kinds; selected result reauthorizes on open. The command menu offers only supported role/scope actions. Archived workspaces suppress creation. Search is not an implicit dispatch surface.

**Responsive/return:** expanded or compact nav per shared breakpoints; mobile drawer returns focus to trigger and closes on deliberate navigation. Global search is a dialog/panel opened by user action; no second persistent search block on Work mobile. Preserve modified-click/new-tab behavior of real links.

## S03 — Home

**Job:** start useful work or resume the most relevant existing work. **Sources:** WorkspaceDashboard.tsx, WorkspaceDashboard.css, UX1Dashboard.css, ui/WorkSummary.tsx, AssistantFlow.tsx. **Route:** overview. **Journeys:** J01/J02/J03.

**Anatomy:** short workspace heading; compact outcome composer or clearly dominant Continue action; decisions/blockers relevant to the user; recent meaningful work; optional project/context filter. On populated Home, existing work must remain visible alongside the composer. Architecture maps and aggregate diagnostics belong in disclosure/contextual links.

**Data/actions:** reuse actual scoped Work summary and request intake. Show last-known activity only from records and identify its time. Display zero counts only when they help explain a next action; no fake active agents, productivity score or invented time-to-completion.

**States/mobile:** fresh keyless workspace has a manual start path; missing model does not block unrelated manual work. Permission changes remove private Run counts. On narrow screens the composer is compact and first actionable work follows directly, without decorative metric rows.

## S04 — Workspace Assistant

**Job:** articulate a request, inspect its proposed next step and read useful output. **Sources:** ConversationsPanel.tsx/.css, AssistantDesk.css, AssistantFlow.tsx, AssistantContext.tsx, ConversationAttachments.tsx, ConversationReadiness.tsx, PlanQuestions.tsx. **Routes:** assistant family. **Journeys:** J02/J03/J04/J07.

**Anatomy:** conversation title/context header; readable transcript/output region; composer; optional history/context panels. Before the first message, avoid a mandatory conversation-title or Project form. Selected Agent, source count, attachment state and execution mode are compact inspectable controls. Keep model setup outside the normal text flow until it is a real blocker.

**Action stages:** saved request, prepared proposal, current quote, confirmed execution and final response have distinct copy. Quote exposes model/provider, authorized inputs and maximum reservation. Tool activity appears as factual expandable steps, not hidden reasoning. Do not render a question as downloadable final output.

**State/mobile:** retain authorized draft through setup and recoverable errors. Scope/version changes invalidate quote and selected evidence. Mobile uses one pane; history/context open deliberately. Composer must not cover the last message or focus target when the keyboard/viewport changes. No auto-scroll away from a user reading earlier content; indicate new activity.

## S05 — Specialist conversation and Run inspection

**Job:** consult a named specialist and inspect the execution behind a result. **Sources:** ConversationsPanel.tsx, AssistantActivityPanel.tsx, RunHistory.tsx, ResponseEvidence.tsx, ConversationCompaction.tsx, ConversationSummary.tsx, UnknownModelRuns.tsx. **Routes:** retained conversations/task-assistant families; Run inspection remains contextual. **Journeys:** J03/J04/J11.

**Anatomy:** specialist identity and private scope; transcript; exact result; concise Run state/reason; optional detail tabs/sections for context, tools, usage and history. Show model Run identity separately from Task identity and attempt.

**Controls:** expose only supported pause/cancel/continue/rework/reconcile operations. A changed quote requires fresh consent. A cost settlement does not turn an unknown answer into a completed answer. Compaction is a reviewed derived context operation, not a memory write or deletion of original history.

**States/mobile:** current versus historical Run is explicit. Unauthorized or withheld content cannot remain in the transcript merely because a cached receipt exists. Technical metadata wraps or uses a contained region; it does not force the entire screen wide. Return to the exact conversation or work origin.

## S06 — Work collection, list, board and search

**Job:** find the work that matters and take its next action. **Sources:** WorkInbox.tsx/.css, WorkSearch.tsx, ManualTasks.tsx, workBoard.ts, taskStatus.ts. **Route:** tasks. **Journeys:** J01/J04/J16.

**Anatomy:** heading and one Create task action; collection switch to Tasks/Missions/Projects/Goals using actual routes; compact local search/filter/view toolbar; applied-filter summary; work rows or board. A row leads with title, owner and precise work state; show Project, due/updated information and review/QA context when present. Secondary metadata is expandable.

**Search rule:** Work local search stays in the toolbar. Shell global search opens separately. On 390px, the path from heading to first row contains no additional global-search field, tall metric panel or repeated explanatory summary. Preserve filter visibility and result meaning; the first-row position is measured against the approved design plate, not an arbitrary universal pixel promise.

**Actions/return:** row title is a real link; row menu is a separate button. Do not nest controls inside another interactive target. Board drag actions, if supported, need a non-drag alternative and exact server operation. Restore current filter/view/position after detail; revalidate identity/context generation. Empty collection, no matches, partial source results and failed refresh are different.

## S07 — Task creation and detail

**Job:** record, understand and advance one Task. **Sources:** ManualTasks.tsx/.css, ManualTaskProgress.tsx, ManualTaskRelationshipsPanel.tsx, MissionTaskBoard.tsx, TaskNativeRunPanel.tsx, TaskDiscussion.tsx, TaskWorkReports.tsx, TaskDependencyMap.tsx. **Routes:** manualTaskPath or taskPath; the two are not interchangeable. **Journeys:** J01/J03/J04/J10.

**Anatomy:** title, owner and exact current state; outcome/description; actual output or next blocker; primary action; contextual tabs/sections for activity/discussion, dependencies, evidence and Run. Creation leads with outcome and required fields; advanced relationships stay progressive.

**Actions:** preserve manual Task progress, Mission-owned Task actions and native admission as distinct operations. A missing-input answer is bound to the exact Task generation and shows whether it creates a new attempt. Display readiness before start, reserve/cost confirmation at the current decision, and historical attempts separately.

**States/mobile:** support unassigned/missing owner, blocked prerequisite, waiting question, changed contract, paused/unknown Run, revised output, stale decision and archived context. The dependency graph is optional; a readable dependency list remains. On mobile, detail becomes the primary page with a visible return link and preserved queue position.

## S08 — Mission creation, plan and detail

**Job:** coordinate an outcome and inspect whether its requirements are met. **Sources:** MissionsPanel.tsx/.css, DirectorPanel.tsx, PlanModelRequest.tsx, PlanQuestions.tsx, PlanRevisionHistory.tsx, MissionTaskBoard.tsx, MissionResults.tsx, MissionDocuments.tsx. **Routes:** missions/new, missions/MISSION and its Task route. **Journeys:** J03/J04/J05.

**Anatomy:** outcome and accountable owner; exact plan/contract state; next decision; current deliverable if available; Tasks; criteria/evidence; discussion/history. The result leads once it exists. Plan details remain easy to inspect but do not permanently occupy the primary result area.

**Actions:** saving a Mission, generating a plan, approving the exact plan/contract and starting eligible work are separate. A replan/change proposal shows what changes and what previous approvals become stale. Requirement coverage is source-owned, not inferred from checkboxes.

**States/mobile:** missing inputs, invalid/revoked source, uncovered criterion, blocked child, partial result and rework are first-class. Show only supported scheduling/delegation controls. Narrow layouts use ordered sections or accessible tabs; do not compress a DAG until labels are unreadable. Preserve the specific review/Work return origin.

## S09 — Deliverable, revision, evidence and review

**Job:** read the result and decide on the exact candidate. **Sources:** MissionDocuments.tsx/.css, MissionResults.tsx, ResponseEvidence.tsx, ReviewRevision.tsx, CodeDiff.tsx, OperationReviewSurface.tsx. **Routes:** actual owning Task/Mission/decision destinations. **Journeys:** J03/J05/J10.

**Anatomy:** artifact title/type and current revision; content/diff canvas; source/evidence references; decision panel; history. Keep exact revision and decision meaning adjacent to the primary action. Exports/downloads state actual supported format and source revision.

**Actions:** review, request changes, attach output, export and authorize an external effect are separately labeled and endpoint-bound. Do not infer a review from a download or a successful QA run. A conversational response is not a persisted document unless the actual attachment operation succeeded.

**States/mobile:** unsupported preview gives safe metadata and an authorized download where available. Hash mismatch, revoked source, stale revision, missing evidence and uncertain decision block stronger claims. On narrow screens content precedes the decision; a sticky action region cannot obscure text/focus and includes the target identity.

## S10 — Project

**Job:** see related work and its execution/source boundaries. **Sources:** ProjectsPanel.tsx/.css, ProjectExecutionSetup.tsx, ProjectWorkMap.tsx, ProjectSites.tsx, ProjectExternalOperations.tsx. **Route:** projects/PROJECT. **Journeys:** J03/J10/J13.

**Anatomy:** purpose/owner and current scope; related Tasks/Missions; current outputs; source/repository links; contextual setup. Project configuration is secondary to active work. A map is optional and has a list alternative.

**Actions/states:** create/edit and execution setup obey current Project roles. Background context selection, Project membership, repository access and a tool grant remain distinct. Show missing checkout, inaccessible source, unconfigured capability and archived Project clearly. Never imply that linking an artifact shares its private bytes.

**Responsive/return:** linked collections preserve their own filters; a Task opened from Project retains a safe return origin. Technical site/repository configuration opens only when needed rather than filling the default mobile detail.

## S11 — Goals and Routines

**Job:** follow a target or manage a reviewed recurring process. **Sources:** GoalsPanel.tsx/.css, GoalMissionsPanel.tsx, GoalReviewPanel.tsx, GoalSchedulePanel.tsx, RoutinePanel.tsx. **Routes:** goals and goals/GOAL; Routines are contextual in the current Goals surface. **Journey:** J09.

**Anatomy:** Goals show outcome/measure, actual progress/check-ins and linked work. Routines show title, exact version, activation state, next supported occurrence, allowance and last outcome. Keep Goals and Routines visibly distinct; a Goal check-in is not a model schedule.

**Builder/actions:** outcome → supported scope/model/inputs → trigger → finite limits → exact review summary. Show timezone, next occurrence and missed/overlap policy in plain language. Review, activation, occurrence admission and output publication have separate states. Editing creates a draft version.

**States/mobile:** unsupported Project/tool/event profiles remain gated. Explain paused, allowance-exhausted, overdue-but-skipped, running, unknown and output-awaiting-review. Occurrence rows link actual Run/output identities. Preserve input when changing builder step; final confirmation repeats consequential settings.

## S12 — Inbox and attention

**Job:** understand what needs the current user's decision. **Sources:** ReviewInbox.tsx/.css, WorkInbox.tsx attention mode, SkillImprovements.tsx, ProcessImprovements.tsx. **Routes:** reviews, reviews/attention and improvements detail. **Journey:** J05.

**Anatomy:** Decisions and Work needing attention remain explicit subviews; group improvement administration so ordinary output decisions remain scannable. Each item shows reason, type, target, owner/author, exact version where applicable and age. Prefer a queue over unrelated full administration forms.

**Actions:** Open review is the collection action. Exact approval/rejection/request changes occur with the target and evidence visible. Counts are scoped; a user without a review capability must not see an enabled decision action.

**States/mobile:** no pending decisions differs from an unavailable feed. Superseded, revoked and already-decided items resolve safely. After decision, return to the same filtered context. On narrow screens review detail replaces queue visually; do not stack the full queue above a long review form.

## S13 — Team and organization

**Job:** find a specialist and understand who can do the work. **Sources:** OrganizationPanel.tsx/.css, TeamStructureExplorer.tsx, TeamCollaboration.tsx, TeamTemplateFiles.tsx, TeamTemplateUpgrade.tsx. **Route:** team. **Journey:** J06.

**Anatomy:** team heading and permitted Add agent action; specialist list/cards with role, supported capabilities, action-specific readiness and relevant actual work; organization/template views as secondary tools. Use consistent initials/icons until an explicit brand asset is provided; no invented live avatars.

**Actions/states:** creating from a preset does not activate Skills, configure a provider or grant tools implicitly. Template preview shows exact changes and unmet setup. Handle inactive/unconfigured specialists, no team, filtered results, changed template and denied member context.

**Responsive:** role and readiness remain readable on single-column cards. Avoid using an org graph as the sole navigation. Opening a profile preserves list/filter state.

## S14 — Agent profile and configuration

**Job:** understand or prepare one specialist. **Sources:** AgentDetail.tsx/.css, AgentConfiguration.tsx, AgentModelAssignment.tsx, AgentModelBinding.tsx, AgentKnowledgePolicyPanel.tsx, AgentTestSession.tsx, ToolGrantsPanel.tsx, ResourceHistory.tsx. **Routes:** team/agents/AGENT and /configuration. **Journey:** J06.

**Anatomy:** role/purpose and accountable owner; supported abilities/readiness; relevant work/test history; configuration entry. Configuration groups Model, Skills, Knowledge, Tools and History. Preserve an overview/configuration distinction instead of one large nested form.

**Actions:** save profile, assign model, attach guidance, activate a Skill, grant a tool and run a test are separate. A synthetic test requires normal quote/consent and exposes actual result/usage; one result is not general certification.

**States/mobile:** generation conflict retains draft with a compare/reload path. Disabled model, revoked grant, stale Skill and unavailable source identify exact blockers. Context panels collapse; a configuration tab change preserves valid unsaved edits within the existing draft policy.

## S15 — Knowledge sources and content

**Job:** find trustworthy supporting material and inspect its revision. **Sources:** KnowledgePanel.tsx/.css, SuggestedKnowledge.tsx, RunReferencePicker.tsx, AssistantContext.tsx; existing source/import APIs. **Routes:** knowledge, knowledge/SOURCE and knowledge/SOURCE/REVISION. **Journey:** J07.

**Anatomy:** scoped collection toolbar and Import action; source list; content detail with revision and provenance; relevant selection/citation controls. Knowledge, Memory and Skills may share navigation context but maintain distinct object/lifecycle labels.

**Actions/states:** import, revise, select excerpt, cite and revoke use their exact operations. Reauthorization occurs on content open and selection. Partial retrieval and unavailable historical revision have explicit copy. A new import version cannot overwrite accepted history in the UI.

**Responsive:** single-pane browse/detail on narrow screens, content line length bounded, long filenames/digests contained. Return to the exact result query/page. Advanced relationships are an optional view, never the default empty canvas.

## S16 — Memory and Memory Studio

**Job:** understand and control reusable context. **Sources:** MemoryPanel.tsx/.css, MemoryStudio.tsx; future Native Memory program. **Route:** contextual Knowledge surface, not a new unimplemented /memory route. **Journey:** J08.

**Anatomy:** scoped list and search; memory detail/content; kind, lifecycle, exact source and current access; proposed-change queue where supported; timeline/relationship view on demand. Treat importance, confidence, relevance and human review as different concepts if their real data exists.

**Actions/states:** existing manual edits and proposal accept/edit/reject retain exact identity; sharing requires explicit current intent. Forget/expire labels describe the actual backend scope. Unknown/withdrawn provenance cannot be disguised by a clean graph.

**Future boundary:** the comprehensive Native Memory plan remains paused. These contracts reserve the presentation for future recall/graph/consolidation/jobs; no controls are enabled from design alone. Shared design primitives may be implemented independently, while backend-dependent variants remain planned/blocked.

## S17 — Skills and improvement

**Job:** inspect a reusable capability and decide whether its proposed revision should become active. **Sources:** SkillBuilderPanel.tsx, KnowledgeImprovements.tsx, SkillImprovements.tsx, ProcessImprovements.tsx, ProcessEvaluation.tsx, ResourceHistory.tsx. **Routes:** existing Knowledge/Team contexts and exact improvement route. **Journeys:** J06/J14.

**Anatomy:** capability purpose; current/active revision; content and provenance; dependencies; exact proposed diff; evaluation and review; activation status. Separate authored guidance from executable package capability.

**Actions/states:** draft, import, stage improvement, compare, review and activate each show their effect. Unknown package trust, failed/not-run evaluation, stale source and inactive revision remain visible. A model's recommendation is not independent review.

**Responsive:** diff can use a contained region or stacked before/after view. Place evidence and verdict beside the change on wide screens, below on mobile, preserving exact candidate identity in both.

## S18 — Settings purpose hub

**Job:** resolve a concrete setup/administration need without searching a wall of controls. **Sources:** WorkspaceView.tsx, SetupGuide.tsx, existing section components. **Route:** settings with retained valid hashes. **Journeys:** J02/J11..15.

**Anatomy:** purpose-based section navigation; concise current section heading/context; one focused content region. Groups: Models and spending, Access, Tools, Repositories, Configuration versions, Operations, Workspace. The target may use internal section selection while preserving the original anchors and focus behavior.

**Actions/states:** per-group role requirements are discoverable without exposing unavailable data. Current configuration readiness is not worker/provider liveness. An exact blocker link opens the correct section and keeps a safe return to the originating work.

**Responsive:** section picker replaces a wide tab bar; only the chosen group occupies the primary view. Do not make nested disclosures the only discoverability mechanism. Existing deep links remain functional throughout migration.

## S19 — Models, capability and budgets

**Job:** configure inference and understand spending. **Sources:** ModelConnections.tsx/.css, ModelProfiles.tsx/.css, ModelCapacityPolicy.tsx, ModelPricePolicy.tsx, ModelBudgetPolicy.tsx, UnknownModelRuns.tsx. **Route:** Settings Models and spending. **Journeys:** J02/J11.

**Anatomy:** connection list/state; selected connection detail; model capability/limits; pricing; Agent assignment; budget/unknown outcomes. Group related fields into short forms; expose provider/type/endpoint and scope without displaying secrets. Confirmed limits/rates include their declared source/version.

**Actions/states:** save/replace/disable connection, register model, configure limits/prices, assign explicit preset and reconcile unknown usage retain separate request/version contracts. Capacity mismatch, currency mismatch and stale price produce specific guidance. No hidden fallback or automatic paid probe.

**Responsive:** numeric units stay adjacent to values; reserved/reported/settled/unknown are distinct labels. Present a compact explanation before detailed ledger rows; overflow of IDs stays local.

## S20 — People, identity and access

**Job:** manage who can access which work and how that authority is obtained. **Sources:** WorkspaceAdministration.tsx, WorkspaceInvitations.tsx, IdentityMappingPreview.tsx, ServiceIdentityPanel.tsx, Access.tsx, SessionRecovery.tsx. **Route:** Settings Access/current identity-operations anchor. **Journey:** J12.

**Anatomy:** People; Invitations; Managed identity mappings; Sessions; Service principals. Show current role and source, mapping preview and exact effect before a change. Do not mix service grants into a member-role table without a clear type.

**Actions/states:** invite/revoke, mapping preview/activation, session revocation and service-grant changes use their existing permissions. Unsupported managed roles are not offered as functional. Conflict/deny, expired lease, wrong issuer and unavailable IdP have explicit safe states.

**Responsive:** identify the affected person/principal and scope in confirmations; long issuer/group strings wrap. After current access is removed, withhold privileged sections and stale responses immediately according to the existing session/invalidation contract.

## S21 — Tools, registry and Protocol Studio

**Job:** understand the supported capabilities of a connection and safely configure them. **Sources:** McpServers.tsx, ToolGrantsPanel.tsx, ProtocolStudio.tsx, OperationReviewSurface.tsx, ServiceIdentityPanel.tsx. **Route:** Settings Tools plus existing contextual grant/review surfaces. **Journey:** J13.

**Anatomy:** connections; supported protocol/transport/version; authorized catalog; installation/grant state; selected capability schema and effect; diagnostics. Catalog discovery, package installation, access grant and invocation readiness have separate status fields.

**Actions/states:** explicit discovery and preview; reviewed installation/grants; normal native invocation; exact operation review. Show catalog drift, wrong audience, expired session, untrusted package, unsupported client and unknown effect distinctly. Redacted request/response inspection does not reveal tokens or private payloads.

**Future boundary:** actual A2A delegation, broader MCP transports/writes and full ACP lifecycle remain tied to their specific M6 backend profiles. A mock playground is labeled synthetic and cannot appear as a conformance pass. Mobile shows a list/detail flow, not a permanently dense protocol table.

## S22 — Repositories, history and native GitOps

**Job:** inspect exact configuration change and release provenance. **Sources:** SourcesPanel.tsx, WorkspaceVersionControl.tsx, ResourceHistory.tsx, CodeDiff.tsx, TeamTemplateUpgrade.tsx. **Routes:** existing repository-setup/version-control anchors and contextual resource history. **Journey:** J14.

**Anatomy:** distinguish external code repositories from the native configuration repository. Native view shows selected branch/head; change list; exact typed diff/dependencies; review; releases and channel state. Contextual history remains reachable from Agent/Skill detail.

**Actions/states:** create candidate, compare, review, merge, export/import and select a validation candidate retain their real support. Conflict and stale head cannot silently overwrite. Reference-only portability is labeled reference-only. Current validation-channel selection is not runtime activation.

**Responsive:** keep candidate identity and decision visible while diff scrolls. A contained graph has a dependency-list alternative. Preserve section/deep-link origin and changed-resource selection on return.

## S23 — Evaluation, Arena and release comparison

**Job:** decide whether a candidate improves a declared capability under comparable conditions. **Sources:** NativeEvaluationPanel.tsx, ProcessEvaluation.tsx, SkillImprovements.tsx, WorkspaceVersionControl.tsx. **Route:** current candidate/improvement context; no invented global Arena route. **Journey:** J14.

**Anatomy:** exact baseline/candidate; suite/version and conditions; required case matrix; quality/cost/latency where actually measured; independent review; stop/promotion state. Summary expands into every required result, so aggregate improvement cannot hide a security failure.

**Actions/states:** prepare/run only the supported evaluation profile, inspect result, review and stop. Structural/synthetic checks, actual model evidence and human review are distinctly labeled. Not-run/blocked/incomparable is never rendered as passed.

**Future boundary:** general model simulation, live shadow/canary and broad Agent changes remain backend-dependent. Memory evaluation reuses this presentation where applicable; it does not create a second release authority. Narrow layouts stack candidate conditions and results without losing comparability.

## S24 — Operations, diagnostics and recovery

**Job:** find why work is blocked and choose a supported recovery. **Sources:** WorkspaceAdministration.tsx, UnknownModelRuns.tsx, RunHistory.tsx, AssistantActivityPanel.tsx; existing Operations read projections. **Route:** current Settings operations context. **Journey:** J15.

**Anatomy:** actionable scoped issues; worker/queue/capacity state; affected Run/job; correlated event/receipt detail; recovery/runbook link; bounded redacted export. Do not lead with many zero metric cards or a fabricated single health score.

**Actions/states:** read/refresh, supported reconciliation and explicit administration remain distinct. A heartbeat is not proof of dispatch capability. Missing/late telemetry stays unavailable/stale. Retention preview, backup inventory and operator acknowledgement must retain their exact limited semantics.

**Responsive:** a concise incident summary and next action lead; raw traces/IDs appear in a local inspector. Preserve user/work origin when navigating from a blocker. An operations failure must not discard the user's draft.

## S25 — Workspace lifecycle

**Job:** change workspace-level properties with clear consequences. **Sources:** WorkspaceLifecycle.tsx, WorkspaceAdministration.tsx. **Route:** workspace-lifecycle Settings anchor. **Journeys:** J01/J15.

**Anatomy:** identity/purpose; applicable lifecycle state; exact allowed actions; consequences and retained history. Separate ordinary edit from archive/recovery actions. Show affected workspace by name and identity in confirmation.

**Actions/states:** use only existing lifecycle operations. Archive disables supported writes and leaves authorized history; do not imply immediate data deletion. Retention/export/new purge capability is a separate contract. Stale version, lost role and uncertain response require current-state inspection.

**Responsive:** concise consequence summary with clear cancel/confirm; destructive emphasis appears only on the relevant action. After completion, route and command menu reflect the actual state.

## S26 — Authentication, session and global recovery

**Job:** enter or recover a permitted session without losing supported work. **Sources:** App.tsx, Access.tsx, SessionRecovery.tsx, shell/AccountMenu and existing auth components. **Routes:** actual application login/session flow; do not introduce a custom token UI. **Journeys:** J01/J12/J16.

**Anatomy:** product identity; exact sign-in/session condition; one supported next action; safe return destination. Distinguish local/manual mode from configured shared identity. Do not reveal hidden workspace names while unauthenticated.

**States/actions:** expired session, disconnected API, permission changed, invitation invalid and sign-out are separate. A reconnect is not permission to replay queued writes. Clear scope-sensitive UI and confirmations; preserve a draft only within its explicit current storage/access policy.

**Responsive:** form/status stays readable on narrow/zoom layouts; focus starts at the status/action. Return URL validation remains native; never accept an arbitrary external redirect from UI state.

## S27 — Import, export, attachments and format boundaries

**Job:** move supported content while understanding scope and progress. **Sources:** ConversationAttachments.tsx, SourcesPanel.tsx, KnowledgePanel.tsx, TeamTemplateFiles.tsx, WorkspaceVersionControl.tsx, MissionDocuments.tsx. **Journeys:** J07/J08/J10/J14.

**Anatomy:** select files/source; allowed type/size/scope explanation; per-item status; exact preview/confirmation where needed; resulting record/download. File names and content language remain intact. Distinguish upload, parse, indexing, review and availability.

**States/actions:** drag-and-drop has a normal file-picker alternative. Unsupported formats are rejected honestly; no file extension alone guarantees support. Cancel behavior matches actual job support. Failed replacement preserves prior valid source. Export describes whether it contains references, content, sensitive metadata or a partial subset.

**Responsive:** per-item status wraps; retry stays attached to its item; attachment disclosure does not crowd the composer. Never advertise backup/restore completeness for a portable reference manifest or partial audit export.

## S28 — Code, Workbench, browser evidence and QA

**Job:** inspect what a bounded tool actually did. **Sources:** WorkbenchJobsPanel.tsx, PatchProposalPanel.tsx, CodeDiff.tsx, StaticQAPanel.tsx, TaskFunctionalQAPanel.tsx, TaskWorkReports.tsx. **Journey:** J10.

**Anatomy:** supported capability/profile; exact input/source/image identity; job state; file/diff/output; receipt evidence; separate QA and independent review. Screenshot evidence includes the recorded viewport/snapshot identity where supported.

**States/actions:** distinguish proposed candidate, reviewed bytes, applied change, static check, functional QA and accepted QA. Unsupported live browser/terminal capability is not represented by an empty console. Unknown/invalid signature, changed source or revoked grant withholds output/actions according to the backend.

**Responsive:** keep file and job selection accessible without tiny multi-pane layouts. Code/diff may use contained scrolling or unified view. Keyboard users can move to evidence and return to the exact Task.

## S29 — Product identity, documentation and adoption surfaces

**Job:** recognize Agentic Company and understand how to begin. **Sources:** README.md, docs/WORKSPACE.md, existing design assets, application title/icon references. **Journey:** J01 and adoption follow-up.

**Anatomy:** consistent wordmark/name, typography, color roles, diagrams and screenshots. Product documentation uses the same labels as the UI and identifies current support versus planned targets. Keep the product's self-hosted/native scope clear without exposing implementation internals in everyday copy.

**Boundary:** this program defines brand consistency for existing product/docs surfaces; it does not commission a new public marketing website, pricing system or SaaS signup. New logo/trademark decisions are recorded explicitly. Updated screenshots must be real captures by Codex and source/fixture-pinned; design plates stay labeled proposals.

## S30 — Future capability presentation

**Job:** keep future features discoverable to administrators without making the everyday product feel unfinished. **Sources:** milestone status docs, capability/readiness projections, future feature modules only after assignment.

**Rules:** hide irrelevant unsupported actions from ordinary task flows. At the relevant administration or setup boundary, state the actual supported profile, missing prerequisite and documented dependency. A capability catalog can show Planned/Unavailable; it cannot expose enabled execution controls or fake sample results.

**Specific gates:** Native Memory expansion is paused; broader Task DAG/Project execution, live Workbench/browser, general workflows, full protocol federation, runtime GitOps activation and general live Arena retain their backend/evidence dependencies. Shared design primitives can progress independently.

**Acceptance:** a user can tell available, configured, authorized and demonstrated apart. Do not treat the absence of an unsupported button as completion of its backend card.

## S31 — Component inventory and handoff surface

**Job:** keep reusable patterns consistent for implementers and reviewers. **Sources:** ui/Primitives.tsx, ui/tokens.css, ui/ComponentSheet.tsx/.css, /__design/components.

**Anatomy:** component name/purpose; semantic variants; sizes; keyboard/focus behavior; loading/disabled/error states; long/mixed-direction examples; light/dark and narrow behavior. Components are shown with synthetic content and no live mutations.

**Boundary:** the sheet is development documentation. It complements complete screen/journey review and cannot prove that production composition or workflow is good. Do not publish a second conflicting token/theme implementation in the sheet.

## S32 — Cross-product edge states and continuity

**Job:** recover from difficult conditions without losing meaning or trust. **Sources:** pendingReads.ts, useRoute.ts, Access.tsx, SessionRecovery.tsx, ui/ChunkBoundary.tsx and affected screens. **Journeys:** all, especially J04/J16.

**Required matrix:** 320/390px and 200% zoom; slow/stale/failed reads; uncertain writes; authorization change; empty/no-results/partial results; long mixed-direction user content; archived objects; old deep links; lazy chunk failure; restored navigation; reduced motion; keyboard-only flow. Exact browser and accessibility measurements are Codex work.

**Continuity:** scoped stale responses cannot overwrite the new identity/workspace. Reload warnings identify draft consequences. A loading spinner cannot persist forever without an actionable recorded error state; a timeout alone cannot imply a mutation failed. Global announcements are concise and avoid repeated live-region noise.

## Per-screen migration packet

Before a bounded implementation assignment, attach:

1. Screen and journey IDs; exact source SHA and current support profile.
2. Before evidence or source-based observation; proposed visual reference and its status.
3. Actual route/helper, source modules, read model and enabled action bindings.
4. Exact write paths and shared token/component/route locks; no implicit ownership of every listed module.
5. Content hierarchy, component variants, minimum data fields and secondary disclosure.
6. State subset from the shared matrix plus screen-specific failures.
7. Responsive transformations, keyboard/focus and Back/Forward/draft behavior.
8. Codex acceptance scenarios and evidence expected; user/brand feedback kept separate.
9. Backend dependencies, deliberately excluded variants and compatibility obligations.

Read [Agent execution guide](AGENT_EXECUTION_GUIDE.md). The implementing agent may resolve ordinary local details inside the packet; new domain semantics, routes, grants or unsupported capabilities require a concrete architectural amendment. Existing source and acceptance history remain intact.
