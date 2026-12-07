# Product design backlog

This is the reading view of [design-program.json](design-program.json). Update the catalog first and keep this view aligned. The 64 source-development cards and 12 Codex gates are future work; all begin planned / NOT_RUN. These cards are supplemental decomposition, not 76 newly accepted canonical requirements.

Each card inherits [authority](AUTHORITY.md), [the execution guide](AGENT_EXECUTION_GUIDE.md), relevant [screen](SCREEN_CONTRACTS.md)/[journey](JOURNEYS.md), [component](COMPONENT_CONTRACTS.md), [content/state](CONTENT_AND_AI_STATES.md) and [validation](ACCESSIBILITY_AND_VALIDATION.md) contracts. Catalog paths are current-source entry points and proposed write scope; the coordinator freezes an exact work packet, locks and reviewed reference before assignment. Codex alone owns test-source and executed validation.

## Phase index

- [DSN-P00 — Evidence and design decisions](#dsn-p00--evidence-and-design-decisions)
- [DSN-P01 — Brand and visual foundations](#dsn-p01--brand-and-visual-foundations)
- [DSN-P02 — Shared components and interaction states](#dsn-p02--shared-components-and-interaction-states)
- [DSN-P03 — Shell, navigation and first use](#dsn-p03--shell-navigation-and-first-use)
- [DSN-P04 — Home and Assistant](#dsn-p04--home-and-assistant)
- [DSN-P05 — Work, Mission and review](#dsn-p05--work-mission-and-review)
- [DSN-P06 — Team, Agent Studio and Skills](#dsn-p06--team-agent-studio-and-skills)
- [DSN-P07 — Knowledge and Memory](#dsn-p07--knowledge-and-memory)
- [DSN-P08 — Routines and Workbench](#dsn-p08--routines-and-workbench)
- [DSN-P09 — Settings, models and access](#dsn-p09--settings-models-and-access)
- [DSN-P10 — Protocols, GitOps, evaluation and Operations](#dsn-p10--protocols-gitops-evaluation-and-operations)
- [DSN-P11 — Integrated product quality and rollout](#dsn-p11--integrated-product-quality-and-rollout)

## DSN-P00 — Evidence and design decisions

Exact source and reference identities, observable problems, full route/screen coverage and concrete owner reference decision for the first migration.

### DSN-00-01 — Reconcile the execution baseline and concrete design defects

- Owner: ChatGPT source; Codex validation via DSN-G00.
- Screens: S01, S02, S06, S32. Journeys: J01, J16.
- Source dependencies: None; freeze exact current source first.
- Proposed write paths: `docs/design/next/BASELINE_AUDIT.md`, `docs/design/next/design-progress.json`.

Implementation:

1. Inspect exact current develop, active ownership, actual route and component tree; preserve historical screenshot identities.
2. Link each owner/source/Codex finding to screen, state, impact and source; obtain fresh captures through Codex before claiming current visual behavior.

Acceptance to prove:

- Every design defect states observed versus inferred evidence and an accountable card.
- Historical #114/#139 and canonical accepted records remain intact.

Negative cases: Old screenshot treated as current output; Provisional Work acceptance interpreted as complete product acceptance.

### DSN-00-02 — Freeze route, screen and journey coverage

- Owner: ChatGPT source; Codex validation via DSN-G00.
- Screens: S01, S02, S30, S32. Journeys: J01, J16.
- Source dependencies: DSN-00-01
- Proposed write paths: `docs/design/next/INFORMATION_ARCHITECTURE.md`, `docs/design/next/JOURNEYS.md`, `docs/design/next/SCREEN_CONTRACTS.md`.

Implementation:

1. Resolve all 32 screen contracts against current module/route ownership and all 16 journeys against real entry/return paths.
2. Freeze selected seven-area composition, hash/query compatibility, viewer/editor/admin behavior and safe partial capability profile.

Acceptance to prove:

- Every current destination and advanced surface has an owner, supported route and state map.
- Existing direct links, Work-return fences and private conversation boundaries have an explicit compatibility requirement.

Negative cases: Invented nested routes; Settings hash lost; Hidden operation becomes globally discoverable.

### DSN-00-03 — Prepare and record a concrete visual direction decision

- Owner: ChatGPT source; Codex validation via DSN-G00.
- Screens: S03, S04, S06, S09. Journeys: J01, J03, J05.
- Source dependencies: DSN-00-01, DSN-00-02
- Proposed write paths: `docs/design/next/VISUAL_BLUEPRINTS.md`, `docs/design/next/DESIGN_SYSTEM.md`, `docs/design/next/AUTHORITY.md`.

Implementation:

1. Refine Work, Assistant and exact-review reference compositions using the same realistic synthetic scenario, including dark and narrow variants.
2. Record owner feedback on actual candidate assets, chosen reference revision, brand attributes and limited exceptions; retain earlier references.

Acceptance to prove:

- Dependent screen migration names a concrete source-bound reference decision.
- The decision covers hierarchy and work comprehension, not only color and empty screens.

Negative cases: No populated reference; Illustration mistaken for working UI; Generic redesign authorization treated as aesthetic acceptance.

### DSN-00-04 — Freeze UI data, action and capability contracts

- Owner: ChatGPT source; Codex validation via DSN-G00.
- Screens: S05, S07, S09, S30, S32. Journeys: J03, J04, J05, J15.
- Source dependencies: DSN-00-02
- Proposed write paths: `docs/design/next/CONTENT_AND_AI_STATES.md`, `docs/design/next/SCREEN_CONTRACTS.md`, `docs/design/next/templates/work-packet.json`.

Implementation:

1. Map visible fields/actions to current client functions and authoritative owners; identify exact unsupported backend profiles.
2. Freeze stale/forbidden/unknown/partial state handling and the distinction between request, Run, output, review, QA and effect.

Acceptance to prove:

- No planned screen requires fake data or a permission-changing UI shortcut.
- Per-card packet can name a precise backend blocker and independent supported presentation work.

Negative cases: Unknown labeled failed; Question offered as deliverable; Candidate selection labeled activation.

### DSN-G00 — Verify evidence and design decisions

Owner: Codex. Source dependencies: DSN-00-01, DSN-00-02, DSN-00-03, DSN-00-04. Gate predecessors: None.

Evidence profile: `planning_baseline`. Q01, Q04 and Q06 require complete baseline/reference coverage and recorded current limitations; they do not require implemented redesigned runtime journeys at this gate. Q18 records the concrete reference-direction decision, not final product acceptance. Use [the exact handoff](CODEX_HANDOFF.md) and record the scoped result in [the ledger](design-progress.json). Require exact inspected source and reference identities, complete route/screen mapping, observable findings, supported data/action boundaries and bounded work packets. Existing production defects may remain open with accountable cards. Missing provenance, incomplete mapping, conflicting authority or an unrecorded concrete reference decision blocks this gate. Production behavior, accessibility, usability and final product acceptance remain NOT_RUN until the applicable implementation gates.

## DSN-P01 — Brand and visual foundations

One deliberate semantic visual system with actual light/dark, contrast, density, typography and token-consumer evidence.

### DSN-01-01 — Migrate semantic token roles with compatibility aliases

- Owner: ChatGPT source; Codex validation via DSN-G01.
- Screens: S02, S31. Journeys: J16.
- Source dependencies: DSN-00-03
- Proposed write paths: `apps/web/src/ui/tokens.css`, `DESIGN.md`, `docs/design/next/tokens.proposed.json`.

Implementation:

1. Map each proposed semantic role to existing --ux-* and retained aliases; migrate one authoritative definition per role.
2. Separate semantic variables from layout ownership and preserve old consumers until their assigned migration; record exact changed pairs for Codex.

Acceptance to prove:

- Light/dark and status roles have one owner with traceable consumer mapping.
- No parallel CSS theme, untracked literal palette or false new contrast result.

Negative cases: Dark action text becomes illegible; Broad selector overrides a quiet action.

### DSN-01-02 — Apply typography, spacing and responsive geometry

- Owner: ChatGPT source; Codex validation via DSN-G01.
- Screens: S02, S31. Journeys: J01, J16.
- Source dependencies: DSN-01-01
- Proposed write paths: `apps/web/src/ui/tokens.css`, `apps/web/src/style.css`, `docs/design/next/DESIGN_SYSTEM.md`.

Implementation:

1. Apply the selected type/spacing/radius/density scale, logical properties, bounded reading width and flexible minimum widths.
2. Keep 14-inch laptop content usable; define expanded/compact/mobile shell changes without forced page width or shrink-to-fit text.

Acceptance to prove:

- Shared values drive form, queue and reading surfaces.
- Long content, 320px and actual zoom have explicit layout contracts for Codex.

Negative cases: Fixed min-width creates page overflow; Dense view makes touch targets too small; Persian line-height clips glyphs.

### DSN-01-03 — Unify icon, identity and brand asset usage

- Owner: ChatGPT source; Codex validation via DSN-G01.
- Screens: S02, S13, S29, S31. Journeys: J01, J06.
- Source dependencies: DSN-00-03, DSN-01-01
- Proposed write paths: `apps/web/src/ui/Icon.tsx`, `DESIGN.md`, `docs/design/next/DESIGN_SYSTEM.md`.

Implementation:

1. Inventory current mark, icons, avatars and bundled font licenses; retain recognizable product identity.
2. Define approved sizes, optical alignment, meaning, fallback initials and asset reuse; separately record any newly selected mark asset.

Acceptance to prove:

- Brand, icon and avatar usage is consistent and licensed assets are attributable.
- Agent initials/role do not imply live execution or human identity.

Negative cases: Unlabeled icon-only action; Decorative avatars imply recorded activity; New external font request.

### DSN-01-04 — Define theme, motion and density preferences

- Owner: ChatGPT source; Codex validation via DSN-G01.
- Screens: S02, S31. Journeys: J16.
- Source dependencies: DSN-01-01, DSN-01-02
- Proposed write paths: `apps/web/src/ui/tokens.css`, `apps/web/src/App.tsx`, `docs/design/next/DESIGN_SYSTEM.md`.

Implementation:

1. Use existing theme/preference ownership; specify system/light/dark behavior and a scoped density preference only if a real owner exists.
2. Use restrained state transitions and reduced motion; avoid pulsing fabricated work and preserve focus/scroll during preference changes.

Acceptance to prove:

- Both themes have equivalent information and action hierarchy.
- A preference change does not lose drafts or turn animation into evidence.

Negative cases: Theme flash obscures text; Reduced motion ignored; Compact mode persists across wrong principal.

### DSN-01-05 — Apply shared product copy and state vocabulary

- Owner: ChatGPT source; Codex validation via DSN-G01.
- Screens: S05, S09, S19, S32. Journeys: J03, J04, J11.
- Source dependencies: DSN-00-04, DSN-01-01
- Proposed write paths: `docs/design/next/CONTENT_AND_AI_STATES.md`, `apps/web/src/taskStatus.ts`, `apps/web/src/workBoard.ts`, `apps/web/src/ui/Primitives.tsx`.

Implementation:

1. Map existing states to truthful plain-English display text without changing enum or precedence contracts.
2. Define field/error/help/empty/recovery copy and technical-detail disclosure; preserve domain-specific review verbs.

Acceptance to prove:

- Saved, running, reported, reviewed, QA and external effect states remain distinct.
- No paid or effectful action has an ambiguous generic retry label.

Negative cases: Success tone masks unknown result; Review label omits exact target; Currency merged into one total.

### DSN-G01 — Verify brand and visual foundations

Owner: Codex. Source dependencies: DSN-01-01, DSN-01-02, DSN-01-03, DSN-01-04, DSN-01-05. Gate predecessors: DSN-G00.

Required scenario families: Q16, Q17, Q18. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). One deliberate semantic visual system with actual light/dark, contrast, density, typography and token-consumer evidence. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P02 — Shared components and interaction states

Reusable component anatomy with real state, keyboard, focus, access, long-content and responsive evidence.

### DSN-02-01 — Complete button, field and form anatomy

- Owner: ChatGPT source; Codex validation via DSN-G02.
- Screens: S31, S32. Journeys: J01, J11.
- Source dependencies: DSN-01-02, DSN-01-05
- Proposed write paths: `apps/web/src/ui/Primitives.tsx`, `apps/web/src/ui/tokens.css`, `apps/web/src/ui/ComponentSheet.tsx`.

Implementation:

1. Extend existing primitives for explicit primary/secondary/quiet/destructive roles and pending behavior.
2. Specify visible label/help/error relationships, required fields, validation summary, safe entered-value retention and native semantics.

Acceptance to prove:

- One prominent action belongs to each active decision group; destructive actions stay explicit.
- Forms expose precise errors without losing user-authored values or enabling duplicate submit.

Negative cases: Enter submits wrong form; Pending button lacks durable feedback; Placeholder replaces label.

### DSN-02-02 — Complete loading, empty, stale and error sections

- Owner: ChatGPT source; Codex validation via DSN-G02.
- Screens: S31, S32. Journeys: J04, J15.
- Source dependencies: DSN-01-05, DSN-02-01
- Proposed write paths: `apps/web/src/ui/Primitives.tsx`, `apps/web/src/ui/ComponentSheet.tsx`, `apps/web/src/ui/tokens.css`.

Implementation:

1. Distinguish first load, refresh with permitted prior data, partial sources, no matches, confirmed empty and forbidden.
2. Define accessible announcements, retry-read behavior and useful stable skeletons with no fabricated counts.

Acceptance to prove:

- A partial/read failure never becomes an empty or zero-success state.
- Revoked protected content is removed even if a stale-data pattern would normally retain it.

Negative cases: Cached private data survives revoke; Infinite skeleton hides final error; Toast is only result evidence.

### DSN-02-03 — Complete dialogs, drawers and disclosure behavior

- Owner: ChatGPT source; Codex validation via DSN-G02.
- Screens: S07, S09, S31. Journeys: J05, J16.
- Source dependencies: DSN-02-01, DSN-00-02
- Proposed write paths: `apps/web/src/ui/Primitives.tsx`, `apps/web/src/ui/EntityInspector.css`, `apps/web/src/ui/ComponentSheet.tsx`.

Implementation:

1. Define modal versus nonmodal detail use, initial focus, close/escape, background inertness and scope-aware return focus.
2. Collapse optional context on narrow layouts; preserve unsaved user edits through supported transitions and avoid nested modal stacks.

Acceptance to prove:

- Keyboard detail/action/return is specified end-to-end.
- Narrow screen uses one useful primary pane without losing exact review scope.

Negative cases: Focus returns to removed unauthorized row; Double focus trap; Dismissal discards unsaved work silently.

### DSN-02-04 — Complete collection, toolbar and row patterns

- Owner: ChatGPT source; Codex validation via DSN-G02.
- Screens: S06, S12, S15, S31. Journeys: J05, J07, J16.
- Source dependencies: DSN-02-01, DSN-02-02
- Proposed write paths: `apps/web/src/ui/Primitives.tsx`, `apps/web/src/ui/ComponentSheet.tsx`, `apps/web/src/WorkInbox.css`.

Implementation:

1. Specify contextual search/filter/view controls, active chips, pagination, honest partial counts, selected row and long-title wrapping.
2. Define table-to-card transforms retaining owner/status and semantic reading order; selection controls only when a real batch action exists.

Acceptance to prove:

- A collection exposes content ahead of secondary administration.
- Count, loaded depth and search scope remain truthful.

Negative cases: Misleading select-all; Duplicate global and local search stacks; Mobile hides review or owner.

### DSN-02-05 — Complete inspector, metadata and timeline patterns

- Owner: ChatGPT source; Codex validation via DSN-G02.
- Screens: S07, S08, S14, S31. Journeys: J03, J04.
- Source dependencies: DSN-02-02, DSN-02-03
- Proposed write paths: `apps/web/src/ui/Primitives.tsx`, `apps/web/src/ui/EntityInspector.css`, `apps/web/src/ui/ComponentSheet.tsx`.

Implementation:

1. Define object header, current action, output/plan body, optional evidence rail and technical metadata disclosure.
2. Render timelines only from recorded ordered events and label historical/current identities; support unavailable historical content.

Acceptance to prove:

- Current work remains primary and exact provenance is discoverable.
- No synthetic event, universal progress bar or guessed completion time.

Negative cases: Out-of-order events imply wrong state; Long hashes displace primary action.

### DSN-02-06 — Complete request composer and scoped source picker

- Owner: ChatGPT source; Codex validation via DSN-G02.
- Screens: S03, S04, S05, S31. Journeys: J02, J03, J07.
- Source dependencies: DSN-02-01, DSN-02-02, DSN-00-04
- Proposed write paths: `apps/web/src/ui/RequestComposer.tsx`, `apps/web/src/ConversationAttachments.tsx`, `apps/web/src/AssistantContext.tsx`.

Implementation:

1. Define input modes, attachments, source/context disclosure, upload/selection states and exact action labeling.
2. Retain authorized drafts across permitted navigation and setup; preserve identity/workspace/generation fences and quote invalidation.

Acceptance to prove:

- Compose/save/quote/send are understandable and correctly bound.
- Attachment or context changes invalidate only the relevant reviewed admission, without a hidden send.

Negative cases: Late upload contaminates new workspace; Composer grows past mobile usable height; Enter conflicts with IME composition.

### DSN-02-07 — Complete result, evidence and exact-review patterns

- Owner: ChatGPT source; Codex validation via DSN-G02.
- Screens: S09, S22, S23, S31. Journeys: J05, J10, J14.
- Source dependencies: DSN-02-03, DSN-02-05, DSN-01-05
- Proposed write paths: `apps/web/src/ui/Primitives.tsx`, `apps/web/src/ReviewRevision.tsx`, `apps/web/src/CodeDiff.tsx`, `apps/web/src/ui/ComponentSheet.tsx`.

Implementation:

1. Define exact revision header, safe document/diff preview, evidence completeness and decision action group.
2. Preserve current review authority and show required rejection/rework input; large technical regions may scroll locally with labels.

Acceptance to prove:

- Reviewer sees what exact thing is being judged and what the decision means.
- Stale/missing/forbidden evidence cannot look passed or be silently substituted.

Negative cases: Approve button outlives revision; Document review looks like deployment approval.

### DSN-02-08 — Complete graphs and advanced-data alternatives

- Owner: ChatGPT source; Codex validation via DSN-G02.
- Screens: S08, S16, S22, S31. Journeys: J03, J08, J14.
- Source dependencies: DSN-02-04, DSN-02-05
- Proposed write paths: `apps/web/src/TaskDependencyMap.tsx`, `apps/web/src/features/maps/GraphViewer.css`, `apps/web/src/ui/ComponentSheet.tsx`.

Implementation:

1. Specify graph lens, node/edge labels, selected item and exact relation semantics; keep graphs contextual.
2. Provide a keyboard-usable list/table alternative and bounded loading/empty/error behavior; graph layout cannot grant or invent relations.

Acceptance to prove:

- Every meaningful graph relation can be understood through a non-graph path.
- Unknown/inaccessible nodes expose no private labels or invented topology.

Negative cases: Color-only edge meaning; Graph traps page scroll; Semantic contradiction inferred from decorative edge.

### DSN-G02 — Verify shared components and interaction states

Owner: Codex. Source dependencies: DSN-02-01, DSN-02-02, DSN-02-03, DSN-02-04, DSN-02-05, DSN-02-06, DSN-02-07, DSN-02-08. Gate predecessors: DSN-G01.

Required scenario families: Q02, Q06, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). Reusable component anatomy with real state, keyboard, focus, access, long-content and responsive evidence. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P03 — Shell, navigation and first use

Clear workspace identity, navigable seven-area shell, first-use/manual path and safe search/session/return behavior.

### DSN-03-01 — Migrate the desktop shell and workspace identity

- Owner: ChatGPT source; Codex validation via DSN-G03.
- Screens: S02. Journeys: J01, J16.
- Source dependencies: DSN-02-01, DSN-02-03, DSN-00-02
- Proposed write paths: `apps/web/src/App.tsx`, `apps/web/src/shell/WorkspaceShell.css`, `apps/web/src/workspaceNavigation.ts`.

Implementation:

1. Apply selected navigation width, header, workspace selector, active area and contextual breadcrumbs.
2. Keep seven areas and actual route helpers; use explicit content slots and do not duplicate page titles between shell and body.

Acceptance to prove:

- The selected workspace and active area are always understandable.
- A laptop retains useful primary workspace with optional context collapsed.

Negative cases: Workspace switch preserves foreign detail; Active route label differs from content.

### DSN-03-02 — Migrate compact and narrow navigation

- Owner: ChatGPT source; Codex validation via DSN-G03.
- Screens: S02. Journeys: J16.
- Source dependencies: DSN-03-01
- Proposed write paths: `apps/web/src/shell/MobileWorkspaceNav.tsx`, `apps/web/src/shell/WorkspaceShell.css`, `apps/web/src/App.tsx`.

Implementation:

1. Implement chosen compact rail and mobile navigation using existing route semantics and accessible names.
2. Handle menu focus, active item, Escape, selection close, safe areas and 320px/zoom transitions.

Acceptance to prove:

- Every main destination and relevant secondary destination remains reachable.
- Compact icons remain understandable and touch targets retain product minimums.

Negative cases: Navigation hides current identity; Menu remains over selected content; Breakpoints trap focus.

### DSN-03-03 — Migrate workspace directory and first-use setup

- Owner: ChatGPT source; Codex validation via DSN-G03.
- Screens: S01, S03, S25. Journeys: J01, J02.
- Source dependencies: DSN-03-01, DSN-02-02
- Proposed write paths: `apps/web/src/App.tsx`, `apps/web/src/WorkspaceDirectory.css`, `apps/web/src/SetupGuide.tsx`.

Implementation:

1. Show useful existing workspaces, clear creation/join path, actual identity/access and a restrained first-use guide.
2. Preserve manual keyless usefulness; introduce model/Agent configuration only when needed by the selected action.

Acceptance to prove:

- First useful manual task does not require irrelevant model or Project setup.
- Empty, loading, forbidden and failure states offer the right next action.

Negative cases: Fake demo success; Archived workspace appears writable.

### DSN-03-04 — Preserve session, role and scoped navigation recovery

- Owner: ChatGPT source; Codex validation via DSN-G03.
- Screens: S02, S26, S32. Journeys: J12, J16.
- Source dependencies: DSN-03-01, DSN-02-02, DSN-00-04
- Proposed write paths: `apps/web/src/SessionRecovery.tsx`, `apps/web/src/Access.tsx`, `apps/web/src/App.tsx`, `apps/web/src/useRoute.ts`.

Implementation:

1. Apply new presentation to current login/session/role and access-loss states without changing security owners.
2. Retain only authorized identity-bound drafts/return state; discard late protected responses and restore safe focus.

Acceptance to prove:

- A role or workspace change cannot reveal prior private detail.
- Recoverable same-identity refresh preserves safe work according to the existing draft contract.

Negative cases: Foreign draft restored; Stale async response repopulates denied view; Unknown login failure disguised as empty workspace.

### DSN-03-05 — Unify command entry and global versus local search

- Owner: ChatGPT source; Codex validation via DSN-G03.
- Screens: S02, S06, S15. Journeys: J07, J16.
- Source dependencies: DSN-03-01, DSN-02-04
- Proposed write paths: `apps/web/src/ui/CommandMenu.tsx`, `apps/web/src/WorkSearch.tsx`, `apps/web/src/WorkInbox.tsx`.

Implementation:

1. Keep command/menu navigation and federated record search visibly distinct with actual capability/source labels.
2. Expose global record search through a clear header entry, retain task-local filtering in Work and preserve scoped cursor/detail authorization.

Acceptance to prove:

- Search results and counts reveal only currently permitted records.
- Work is not preceded by two permanently expanded search forms.

Negative cases: Unloaded result set labeled complete; Archived command creates work; Denied result title leaks through history.

### DSN-G03 — Verify shell, navigation and first use

Owner: Codex. Source dependencies: DSN-03-01, DSN-03-02, DSN-03-03, DSN-03-04, DSN-03-05. Gate predecessors: DSN-G02.

Required scenario families: Q01, Q12, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). Clear workspace identity, navigable seven-area shell, first-use/manual path and safe search/session/return behavior. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P04 — Home and Assistant

A request survives setup, uses exact consent, produces an inspectable supported response and recovers truthfully.

### DSN-04-01 — Migrate Home first-outcome composition

- Owner: ChatGPT source; Codex validation via DSN-G04.
- Screens: S03. Journeys: J01, J02.
- Source dependencies: DSN-03-03, DSN-02-06
- Proposed write paths: `apps/web/src/WorkspaceDashboard.tsx`, `apps/web/src/homeOverview.ts`, `apps/web/src/UX1Dashboard.css`.

Implementation:

1. Compose one outcome entry with concise guidance and permitted examples; disclose optional context and attachments.
2. Keep a clear manual-task alternative and preserve current Home-to-Assistant request handoff.

Acceptance to prove:

- User can state/save the intended request without irrelevant setup.
- No example creates fake work, payment or unsupported agent activity.

Negative cases: Draft lost after choosing setup; Large empty hero displaces usable action.

### DSN-04-02 — Migrate returning Home and attention hierarchy

- Owner: ChatGPT source; Codex validation via DSN-G04.
- Screens: S03. Journeys: J03, J05, J15.
- Source dependencies: DSN-04-01, DSN-02-05
- Proposed write paths: `apps/web/src/WorkspaceDashboard.tsx`, `apps/web/src/homeOverview.ts`, `apps/web/src/overviewModel.ts`.

Implementation:

1. Lead with current decisions/blockers and useful continuation from existing authorized sources.
2. Show concise real recent work and optional team/context; keep partial source failure independently visible.

Acceptance to prove:

- One unavailable review source does not erase other work or become a zero count.
- Real outputs and next decisions lead over decorative metrics and graphs.

Negative cases: Task rows copied into fictional activity; Private counts leak into shared Home.

### DSN-04-03 — Migrate Assistant request and proposal flow

- Owner: ChatGPT source; Codex validation via DSN-G04.
- Screens: S04. Journeys: J02, J03.
- Source dependencies: DSN-04-01, DSN-02-06, DSN-00-04
- Proposed write paths: `apps/web/src/AssistantFlow.tsx`, `apps/web/src/WorkspaceView.tsx`, `apps/web/src/ui/RequestComposer.tsx`.

Implementation:

1. Show recipient, optional scope, request and sources with a calm primary action; keep technical setup disclosed.
2. Present actual saved request/proposal/plan transitions and current cost review without inventing a one-click universal executor.

Acceptance to prove:

- Request saved, plan proposed and paid execution remain distinguishable.
- Draft/file/context handoff survives authorized navigation and setup.

Negative cases: Button label starts unreviewed spend; Unsupported proposal shown as persisted work.

### DSN-04-04 — Migrate conversations and native Run inspection

- Owner: ChatGPT source; Codex validation via DSN-G04.
- Screens: S05. Journeys: J03, J04, J11.
- Source dependencies: DSN-04-03, DSN-02-05, DSN-02-07
- Proposed write paths: `apps/web/src/ConversationsPanel.tsx`, `apps/web/src/ConversationReadiness.tsx`, `apps/web/src/RunHistory.tsx`.

Implementation:

1. Prioritize readable conversation, actual output and one next action; disclose Run context/cost/tool receipts nearby.
2. Render current queue/pause/cancel/input/unknown/settlement boundaries and restrict continuation to supported exact profiles.

Acceptance to prove:

- A missing-input question cannot appear as a finished attachable output.
- Actual model and accounting state are inspectable without dominating prose.

Negative cases: Retry duplicates unknown send; History relabeled as fresh execution; Hidden technical block pushes composer offscreen.

### DSN-04-05 — Migrate context, attachments and compaction review

- Owner: ChatGPT source; Codex validation via DSN-G04.
- Screens: S04, S05. Journeys: J02, J07, J08.
- Source dependencies: DSN-04-03, DSN-00-04
- Proposed write paths: `apps/web/src/AssistantContext.tsx`, `apps/web/src/ConversationAttachments.tsx`, `apps/web/src/ConversationCompaction.tsx`, `apps/web/src/AssistantProjectContext.tsx`.

Implementation:

1. Show exactly selected authorized sources, memory/attachment scope and compaction policy with understandable exclusions.
2. Preserve current bounded preview/consent/digest and Project restrictions; new Memory features stay visibly planned.

Acceptance to prove:

- User can inspect what enters a supported model request and why an item is excluded.
- Removing or changing input invalidates stale confirmations and inaccessible previews.

Negative cases: Background Project selection looks like execution grant; Compacted summary treated as trusted new memory.

### DSN-G04 — Verify home and assistant

Owner: Codex. Source dependencies: DSN-04-01, DSN-04-02, DSN-04-03, DSN-04-04, DSN-04-05. Gate predecessors: DSN-G03.

Required scenario families: Q01, Q02, Q03, Q07, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). A request survives setup, uses exact consent, produces an inspectable supported response and recovers truthfully. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P05 — Work, Mission and review

Work can be found, followed and independently reviewed on exact evidence with preserved queue context.

### DSN-05-01 — Migrate the Work list and compact toolbar

- Owner: ChatGPT source; Codex validation via DSN-G05.
- Screens: S06. Journeys: J05, J16.
- Source dependencies: DSN-03-05, DSN-02-04
- Proposed write paths: `apps/web/src/WorkInbox.tsx`, `apps/web/src/WorkInbox.css`, `apps/web/src/WorkSearch.tsx`.

Implementation:

1. Replace repeated headings and stacked summary/search blocks with the frozen page title, local toolbar and adjacent honest count.
2. Retain quick views, filtering, loaded depth, sort and safe Work-return state; retain owner and exact review condition on mobile.

Acceptance to prove:

- Populated Work foregrounds actual rows at 390px while retaining essential controls.
- Original route/query/scope and role semantics remain intact.

Negative cases: #114 hierarchy reproduced; First row displaced by optional global search; Loaded count reported as universal total.

### DSN-05-02 — Migrate the Work board and view continuity

- Owner: ChatGPT source; Codex validation via DSN-G05.
- Screens: S06, S07. Journeys: J04, J16.
- Source dependencies: DSN-05-01, DSN-02-04
- Proposed write paths: `apps/web/src/WorkInbox.tsx`, `apps/web/src/workBoard.ts`, `apps/web/src/WorkInbox.css`.

Implementation:

1. Use authoritative status projection for columns; show readable owner/title/attention and bounded counts.
2. Preserve list/board filters, selection and return; do not introduce drag mutations unless the backend and accessible equivalent support them.

Acceptance to prove:

- Switching views preserves the same authorized work scope.
- Board-only spatial layout has a clear non-drag path and contained horizontal region.

Negative cases: Task and Run states collapsed; Drag gesture invents status permission.

### DSN-05-03 — Migrate Task detail, input and recovery actions

- Owner: ChatGPT source; Codex validation via DSN-G05.
- Screens: S07. Journeys: J01, J04, J10.
- Source dependencies: DSN-05-01, DSN-02-05, DSN-02-07
- Proposed write paths: `apps/web/src/ManualTasks.tsx`, `apps/web/src/MissionTaskBoard.tsx`, `apps/web/src/TaskNativeRunPanel.tsx`, `apps/web/src/TaskDiscussion.tsx`.
- Backend boundary: RUN-04/05 existing profile; RUN-06 only when actual same-attempt source is integrated.

Implementation:

1. Lead with expected result, owner, current blocker/output and next action; progressively disclose discussion, relations and receipts.
2. Keep typed answer/new-attempt versus same-attempt continuation exact, and quote/review/attachment behavior tied to current Task generation.

Acceptance to prove:

- Task can be understood and recovered without opening unrelated administration.
- Current quote, attempt, private output and discussion authority is preserved.

Negative cases: Stale answer accepted for wrong Task; Unsupported RUN-06 resume offered; Unknown attempt falsely eligible for rework.

### DSN-05-04 — Migrate Mission outcome, plan and dependency views

- Owner: ChatGPT source; Codex validation via DSN-G05.
- Screens: S08. Journeys: J03, J04, J05.
- Source dependencies: DSN-05-03, DSN-02-08
- Proposed write paths: `apps/web/src/MissionsPanel.tsx`, `apps/web/src/MissionTaskBoard.tsx`, `apps/web/src/TaskDependencyMap.tsx`, `apps/web/src/MissionResults.tsx`.

Implementation:

1. Lead with actual deliverable when present; otherwise show approved objective, current plan and blocking requirement.
2. Separate proposed/approved plan, contract coverage, dependency evidence and run activity; graph remains optional context.

Acceptance to prove:

- Current output or actionable blocker is easy to locate.
- A dependency is satisfied only according to actual typed evidence.

Negative cases: Model completion text substitutes for proof; Plan revision inherits wrong approval.

### DSN-05-05 — Migrate document, evidence and exact review

- Owner: ChatGPT source; Codex validation via DSN-G05.
- Screens: S09. Journeys: J03, J05, J10.
- Source dependencies: DSN-05-04, DSN-02-07
- Proposed write paths: `apps/web/src/MissionDocuments.tsx`, `apps/web/src/ResponseEvidence.tsx`, `apps/web/src/ReviewRevision.tsx`.

Implementation:

1. Build a reading-first document/evidence composition with exact revision and current review scope visible.
2. Expose accepted/rejected/request-changes and unavailable/stale states through existing actions; retain safe download and revision navigation.

Acceptance to prove:

- User knows the exact output, supporting evidence and decision effect before confirming.
- A revised or revoked output cannot keep an old actionable approval.

Negative cases: Document preview leaks after revoke; QA receipt from different revision treated as current.

### DSN-05-06 — Migrate Inbox decision triage and return

- Owner: ChatGPT source; Codex validation via DSN-G05.
- Screens: S12. Journeys: J05, J09, J16.
- Source dependencies: DSN-05-05, DSN-02-04
- Proposed write paths: `apps/web/src/ReviewInbox.tsx`, `apps/web/src/reviewLinks.ts`, `apps/web/src/ReviewInbox.css`.

Implementation:

1. Group current decisions by useful reason/age/object and show exact target/kind with one clear inspect action.
2. Keep review role eligibility, empty/loading/partial state and return-to-filtered-queue behavior; no generic accept-all.

Acceptance to prove:

- Reviewer can identify why they are needed and return to the same eligible queue.
- Different approval types are never visually interchangeable.

Negative cases: Bulk approval bypass; Stale review badge opens foreign target.

### DSN-05-07 — Migrate Project and Goal work context

- Owner: ChatGPT source; Codex validation via DSN-G05.
- Screens: S10, S11. Journeys: J01, J03, J09.
- Source dependencies: DSN-05-04, DSN-03-01
- Proposed write paths: `apps/web/src/ProjectsPanel.tsx`, `apps/web/src/GoalsPanel.tsx`, `apps/web/src/GoalMissionsPanel.tsx`.

Implementation:

1. Present purpose, current related work, sources and genuine next actions before architecture maps or setup.
2. Keep Goal/Routine distinctions, Project access and optional scope consistent with actual routes; preserve task creation context.

Acceptance to prove:

- Project and Goal help organize work without becoming universal prerequisites.
- Related counts/history reflect actual scope and records.

Negative cases: Project link implicitly shares private conversation; Goal schedule labeled active Routine.

### DSN-G05 — Verify work, mission and review

Owner: Codex. Source dependencies: DSN-05-01, DSN-05-02, DSN-05-03, DSN-05-04, DSN-05-05, DSN-05-06, DSN-05-07. Gate predecessors: DSN-G04.

Required scenario families: Q04, Q05, Q06, Q07, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). Work can be found, followed and independently reviewed on exact evidence with preserved queue context. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P06 — Team, Agent Studio and Skills

Specialists and Skills can be prepared and inspected without confusing metadata, grants, test output and activation.

### DSN-06-01 — Migrate Team roster and role discovery

- Owner: ChatGPT source; Codex validation via DSN-G06.
- Screens: S13. Journeys: J06.
- Source dependencies: DSN-03-01, DSN-02-04
- Proposed write paths: `apps/web/src/OrganizationPanel.tsx`, `apps/web/src/OrganizationPanel.css`, `apps/web/src/TeamStructureExplorer.tsx`.

Implementation:

1. Lead with roles, supported capabilities, readiness and actual related work; place topology in optional detail.
2. Expose clear permitted Add agent/template paths while preserving profile identity and real count visibility.

Acceptance to prove:

- A user can identify a suitable specialist and see actual missing setup.
- Agent enablement/profile presence is not depicted as live activity.

Negative cases: Decorative team implies running work; Private work count leaks.

### DSN-06-02 — Migrate Agent creation and template setup

- Owner: ChatGPT source; Codex validation via DSN-G06.
- Screens: S13, S14. Journeys: J06, J11.
- Source dependencies: DSN-06-01, DSN-02-01
- Proposed write paths: `apps/web/src/OrganizationPanel.tsx`, `apps/web/src/TeamTemplateFiles.tsx`, `apps/web/src/TeamTemplateUpgrade.tsx`.

Implementation:

1. Use progressive role/name/guidance/model readiness steps and current exact template preview/apply contracts.
2. Explain what is created, what remains configured and which grants/Skills require separate action; retain form after errors.

Acceptance to prove:

- Template setup accurately previews bounded created configuration.
- No template metadata grants tool authority or automatically invokes a provider.

Negative cases: Upgrade overwrites customization; Template appears to activate all Skills.

### DSN-06-03 — Migrate Agent Studio configuration and test-session view

- Owner: ChatGPT source; Codex validation via DSN-G06.
- Screens: S14. Journeys: J06, J11, J13.
- Source dependencies: DSN-06-02, DSN-04-04
- Proposed write paths: `apps/web/src/AgentDetail.tsx`, `apps/web/src/AgentConfiguration.tsx`, `apps/web/src/AgentTestSession.tsx`, `apps/web/src/AgentModelAssignment.tsx`.

Implementation:

1. Group Overview, configuration, context/tools and exact history by purpose without changing current URL identity.
2. Show a bounded test-session quote and actual recorded output/cost; keep synthetic or one-run results distinct from capability certification.

Acceptance to prove:

- Agent identity, configured abilities, grants and actual readiness are separately understandable.
- Setup return and stale test responses preserve current identity/generation guards.

Negative cases: Test starts without reviewed cost; Old result shown for new Agent version.

### DSN-06-04 — Migrate Skill library and authoring flow

- Owner: ChatGPT source; Codex validation via DSN-G06.
- Screens: S17. Journeys: J06, J14.
- Source dependencies: DSN-06-01, DSN-02-07
- Proposed write paths: `apps/web/src/KnowledgePanel.tsx`, `apps/web/src/SkillBuilderPanel.tsx`, `apps/web/src/ResourceHistory.tsx`.

Implementation:

1. Present title/purpose/scope, latest versus active revision and exact edit/history details.
2. Keep pending candidate, package import and active Skill distinct with clear review/activation consequences.

Acceptance to prove:

- User can inspect the exact active behavior and draft a revision without accidental activation.
- History access rechecks current authority and preserves missing legacy provenance honestly.

Negative cases: Latest revision labeled active; Private guidance exposed in shared preview.

### DSN-06-05 — Migrate Skill improvement review and provenance

- Owner: ChatGPT source; Codex validation via DSN-G06.
- Screens: S17, S23. Journeys: J06, J14.
- Source dependencies: DSN-06-04, DSN-02-07
- Proposed write paths: `apps/web/src/SkillImprovements.tsx`, `apps/web/src/KnowledgeImprovements.tsx`, `apps/web/src/ProcessImprovements.tsx`, `apps/web/src/ProcessEvaluation.tsx`.
- Backend boundary: Existing CTX-04/E-CI profile only; general rollout remains capability-gated.

Implementation:

1. Show proposed change, exact baseline/candidate, actual suite outcomes and the independent review boundary.
2. Expose stage/merge/activate separately according to supported domain actions; show missing/incomparable evidence as blockers.

Acceptance to prove:

- An improvement claim can be traced to real evidence and a specific candidate.
- Model advice or a parsed schema cannot masquerade as evaluated improvement.

Negative cases: Private feedback silently published; Skipped cases appear green.

### DSN-G06 — Verify team, agent studio and skills

Owner: Codex. Source dependencies: DSN-06-01, DSN-06-02, DSN-06-03, DSN-06-04, DSN-06-05. Gate predecessors: DSN-G03.

Required scenario families: Q08, Q12, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). Specialists and Skills can be prepared and inspected without confusing metadata, grants, test output and activation. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P07 — Knowledge and Memory

Sources and current Memory are understandable and private, with explicit future capability boundaries.

### DSN-07-01 — Migrate Knowledge discovery and source reading

- Owner: ChatGPT source; Codex validation via DSN-G07.
- Screens: S15. Journeys: J07, J16.
- Source dependencies: DSN-03-05, DSN-02-04
- Proposed write paths: `apps/web/src/KnowledgePanel.tsx`, `apps/web/src/KnowledgePanel.css`, `apps/web/src/WorkSearch.tsx`.

Implementation:

1. Create clear scoped browse/search with exact source/revision, useful content preview and understandable filter coverage.
2. Preserve current ranking/cursor/partial semantics and reauthorize at preview/download; avoid placing full inspector before content.

Acceptance to prove:

- Authorized sources and citations can be found and read without losing query context.
- Hidden titles/counts/snippets never enter visible search state.

Negative cases: Stale search result bypasses current ACL; Partial corpus called complete.

### DSN-07-02 — Migrate import, revision and export lifecycle

- Owner: ChatGPT source; Codex validation via DSN-G07.
- Screens: S15, S27. Journeys: J07.
- Source dependencies: DSN-07-01, DSN-02-02
- Proposed write paths: `apps/web/src/KnowledgePanel.tsx`, `apps/web/src/SourcesPanel.tsx`, `apps/web/src/ResourceHistory.tsx`.

Implementation:

1. Show supported input formats/size, exact upload/import stage and current source revision without optimistic fake readiness.
2. Expose failed replacement with prior valid revision, safe cancel/retry and scoped download/export behavior.

Acceptance to prove:

- Import progress is derived from real jobs and supported parser profiles.
- Replacement failure does not hide the prior usable source or fabricate indexing completion.

Negative cases: File extension implies unsupported parsing; Download shown after revocation.

### DSN-07-03 — Migrate current Memory controls and Studio

- Owner: ChatGPT source; Codex validation via DSN-G07.
- Screens: S16. Journeys: J08.
- Source dependencies: DSN-07-01, DSN-02-08
- Proposed write paths: `apps/web/src/MemoryPanel.tsx`, `apps/web/src/MemoryStudio.tsx`, `apps/web/src/MemoryPanel.css`.

Implementation:

1. Make note/proposal, private/shared scope, source provenance, revision and expiry/forget behavior understandable.
2. Keep current exact relationships separate from inferred semantic contradictions and clearly explain withheld source content.

Acceptance to prove:

- User can inspect/edit/forget supported memory through current authority.
- Graph/source views do not imply broader memory support or new knowledge truth.

Negative cases: Revoked source text survives preview; Private acceptance silently shares memory.

### DSN-07-04 — Specify capability-gated future Memory and context presentation

- Owner: ChatGPT source; Codex validation via DSN-G07.
- Screens: S16, S30. Journeys: J08, J02.
- Source dependencies: DSN-07-03, DSN-04-05
- Proposed write paths: `docs/design/next/SCREEN_CONTRACTS.md`, `apps/web/src/MemoryStudio.tsx`, `apps/web/src/AssistantContext.tsx`.
- Backend boundary: Native Memory implementation remains paused; future feature branches require an explicit assignment.

Implementation:

1. Map future Memory program capabilities to proposed display/readiness states and current available fields.
2. Implement only supported presentation adapters; keep future recall/reflection/consolidation and Project memory disabled or absent until exact backend readiness is integrated.

Acceptance to prove:

- Current versus planned Memory capabilities are unambiguous.
- This UI card neither starts paused MEM implementation nor counts it accepted.

Negative cases: Future mock control calls nonexistent API; Cache hit or semantic quality invented.

### DSN-G07 — Verify knowledge and memory

Owner: Codex. Source dependencies: DSN-07-01, DSN-07-02, DSN-07-03, DSN-07-04. Gate predecessors: DSN-G04.

Required scenario families: Q09, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). Sources and current Memory are understandable and private, with explicit future capability boundaries. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P08 — Routines and Workbench

Reviewed routines and actual Workbench/code/QA outputs are understandable through supported ordinary paths.

### DSN-08-01 — Migrate reviewed Routine builder

- Owner: ChatGPT source; Codex validation via DSN-G08.
- Screens: S11. Journeys: J09.
- Source dependencies: DSN-05-07, DSN-02-01, DSN-02-07
- Proposed write paths: `apps/web/src/RoutinePanel.tsx`, `apps/web/src/GoalsPanel.tsx`, `apps/web/src/GoalSchedulePanel.tsx`.

Implementation:

1. Compose outcome, supported scope/model, trigger preview and per-occurrence/aggregate allowance progressively.
2. Make draft/review/enable/pause meanings explicit; show actual timezone/DST/overlap policy and unsupported Project/tool profile boundaries.

Acceptance to prove:

- A user can understand exact recurring authority before enabling it.
- Editing produces the actual new version/review behavior.

Negative cases: Schedule preview mistaken for active dispatch; Unsupported event trigger appears enabled.

### DSN-08-02 — Migrate occurrence, attention and publication history

- Owner: ChatGPT source; Codex validation via DSN-G08.
- Screens: S11, S12, S09. Journeys: J09, J05.
- Source dependencies: DSN-08-01, DSN-05-06
- Proposed write paths: `apps/web/src/RoutinePanel.tsx`, `apps/web/src/ReviewInbox.tsx`, `apps/web/src/GoalReviewPanel.tsx`.

Implementation:

1. Show real version-bound occurrences, waiting/failure/output/review and current next action.
2. Preserve owner consent/withdrawal and one terminal publication decision; show only actual notification delivery behavior.

Acceptance to prove:

- Each occurrence links to real supported Run/output history.
- Unknown cost/effect cannot be presented as a routine success or offered blind replay.

Negative cases: Publication inferred from generated text; In-app receipt labeled external message delivered.

### DSN-08-03 — Migrate Workbench job inspection and output

- Owner: ChatGPT source; Codex validation via DSN-G08.
- Screens: S28. Journeys: J10, J15.
- Source dependencies: DSN-05-05, DSN-02-05
- Proposed write paths: `apps/web/src/WorkbenchJobsPanel.tsx`, `apps/web/src/MissionResults.tsx`, `apps/web/src/ResponseEvidence.tsx`.

Implementation:

1. Show current fixed/offline job admission, source/image/result identity and operator-owned boundaries.
2. Present actual artifact/status/readiness and failures without implying that a model can launch an arbitrary shell or interactive browser.

Acceptance to prove:

- Operator can understand what actually ran and inspect the valid output.
- Unavailable or unverified artifact bytes do not appear as completed output.

Negative cases: Offline capture labeled live browsing; Configuration readiness labeled runner liveness.

### DSN-08-04 — Migrate code proposals, diffs and QA review

- Owner: ChatGPT source; Codex validation via DSN-G08.
- Screens: S28, S09. Journeys: J10, J05.
- Source dependencies: DSN-08-03, DSN-02-07
- Proposed write paths: `apps/web/src/PatchProposalPanel.tsx`, `apps/web/src/CodeDiff.tsx`, `apps/web/src/TaskFunctionalQAPanel.tsx`, `apps/web/src/StaticQAPanel.tsx`, `apps/web/src/TaskWorkReports.tsx`.

Implementation:

1. Lead with exact changed files/artifact and revision, with readable bounded diff and supported actions.
2. Separate candidate preparation, applied bytes, static QA, functional QA and human decision; retain actual single/multifile support limits.

Acceptance to prove:

- The inspected code and trusted QA identity can be compared before review.
- No model report, fixture or selected test pass is presented as production release approval.

Negative cases: QA receipt from wrong revision; Diff truncation hides missing coverage.

### DSN-G08 — Verify routines and workbench

Owner: Codex. Source dependencies: DSN-08-01, DSN-08-02, DSN-08-03, DSN-08-04. Gate predecessors: DSN-G05.

Required scenario families: Q10, Q11, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). Reviewed routines and actual Workbench/code/QA outputs are understandable through supported ordinary paths. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P09 — Settings, models and access

Configuration can be found and changed under current role/revision rules, with comprehensible cost and uncertainty.

### DSN-09-01 — Migrate purpose-based Settings navigation

- Owner: ChatGPT source; Codex validation via DSN-G09.
- Screens: S18. Journeys: J11, J12, J13, J15.
- Source dependencies: DSN-03-01, DSN-02-03, DSN-00-02
- Proposed write paths: `apps/web/src/WorkspaceView.tsx`, `apps/web/src/PlatformDesign.css`, `apps/web/src/useLinkedSection.ts`.

Implementation:

1. Group current settings into Models/spending, Access, Tools, Repositories/configuration, Operations and Workspace using existing valid anchors first.
2. Show current role-appropriate sections and direct blocker remediation; preserve history and safe return to the initiating work.

Acceptance to prove:

- Admin can locate the relevant setting without traversing unrelated expanded panels.
- Existing hashes/direct links remain valid; no invented nested-route contract.

Negative cases: Hash selects hidden closed section; Viewer sees privileged capability metadata.

### DSN-09-02 — Migrate model connection, capability and assignment setup

- Owner: ChatGPT source; Codex validation via DSN-G09.
- Screens: S19. Journeys: J02, J06, J11.
- Source dependencies: DSN-09-01, DSN-06-03
- Proposed write paths: `apps/web/src/ModelConnections.tsx`, `apps/web/src/ModelProfiles.tsx`, `apps/web/src/ModelCapacityPolicy.tsx`, `apps/web/src/ModelPricePolicy.tsx`, `apps/web/src/AgentModelBinding.tsx`.

Implementation:

1. Present connection, model capability/limits, price, budget and Agent assignment as a clear progressive path.
2. Use current version-bound configuration and no automatic paid probe; distinguish provider-reported and confirmed information.

Acceptance to prove:

- Required setup is understandable and returns safely to the original request.
- Changing model/connection invalidates actual stale compatibility and quotes.

Negative cases: Secret echoed in confirmation; Capability catalog treated as verified live support.

### DSN-09-03 — Migrate spend, capacity and unknown-request recovery

- Owner: ChatGPT source; Codex validation via DSN-G09.
- Screens: S19, S24. Journeys: J11, J15.
- Source dependencies: DSN-09-02, DSN-04-04
- Proposed write paths: `apps/web/src/ModelBudgetPolicy.tsx`, `apps/web/src/UnknownModelRuns.tsx`, `apps/web/src/WorkspaceAdministration.tsx`.

Implementation:

1. Show estimated/reserved/settled/unresolved amounts and scoped quota blockers with exact currency labels.
2. Preserve role-bound reconciliation evidence, current request identity and safe inspection after uncertain submission.

Acceptance to prove:

- User can tell actual spend from reserved maximum and unknown usage.
- Reconciliation never implies the provider answer or external effect succeeded.

Negative cases: Unknown usage shown zero; Currency totals conflated; Uncertain reconciliation duplicated.

### DSN-09-04 — Migrate members, invitations, identity and service grants

- Owner: ChatGPT source; Codex validation via DSN-G09.
- Screens: S20, S26. Journeys: J12, J13.
- Source dependencies: DSN-09-01, DSN-03-04
- Proposed write paths: `apps/web/src/WorkspaceAdministration.tsx`, `apps/web/src/WorkspaceInvitations.tsx`, `apps/web/src/IdentityMappingPreview.tsx`, `apps/web/src/ServiceIdentityPanel.tsx`.

Implementation:

1. Group people, roles, managed mappings, sessions and service identity with clear source/expiry/revocation meaning.
2. Retain exact review/version/role constraints, show deliberately unsupported privileged profiles and clear protected details on change.

Acceptance to prove:

- Manual membership, managed access, service principal and human review remain distinct.
- Admin can inspect actual effect before an access change without seeing secret material.

Negative cases: Mapping preview implies granted authority; Service token represented as human approver.

### DSN-09-05 — Migrate workspace lifecycle and sensitive transfer settings

- Owner: ChatGPT source; Codex validation via DSN-G09.
- Screens: S25, S27. Journeys: J01, J12, J15.
- Source dependencies: DSN-09-01, DSN-02-07
- Proposed write paths: `apps/web/src/WorkspaceLifecycle.tsx`, `apps/web/src/SourcesPanel.tsx`, `apps/web/src/ProjectExecutionSetup.tsx`.

Implementation:

1. Show archive/reactivate and supported repository/import/export operations with clear scope and exact consequences.
2. Keep destructive confirmations targeted, no silent data cleanup; preserve archived read behavior and secret-free portable references.

Acceptance to prove:

- Operator can distinguish archive, revoke, export and physical deletion support.
- Unsupported restore/remote-sync behavior is not offered as a working control.

Negative cases: Archive hides unresolved work truth; Export implies full backup.

### DSN-G09 — Verify settings, models and access

Owner: Codex. Source dependencies: DSN-09-01, DSN-09-02, DSN-09-03, DSN-09-04, DSN-09-05. Gate predecessors: DSN-G03, DSN-G06.

Required scenario families: Q03, Q12, Q14, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). Configuration can be found and changed under current role/revision rules, with comprehensible cost and uncertainty. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P10 — Protocols, GitOps, evaluation and Operations

Advanced protocol/configuration/evaluation/Operations states are discoverable, scoped and truthful.

### DSN-10-01 — Migrate Tools, MCP and Protocol Studio

- Owner: ChatGPT source; Codex validation via DSN-G10.
- Screens: S21. Journeys: J13.
- Source dependencies: DSN-09-01, DSN-09-04, DSN-02-05
- Proposed write paths: `apps/web/src/McpServers.tsx`, `apps/web/src/ToolGrantsPanel.tsx`, `apps/web/src/ProtocolStudio.tsx`.

Implementation:

1. Show endpoint/tool identity, current catalog revision, supported transport and explicit readiness separately.
2. Make read, prepare-only and effectful capabilities distinguishable; preserve exact grant/schema/session and revoked/stale state boundaries.

Acceptance to prove:

- A catalog entry is never interpreted as an execution grant or general protocol conformance.
- Diagnostics disclose redacted current evidence and supported next action.

Negative cases: Unsupported SSE/client matrix presented as complete; App widget smuggles approval.

### DSN-10-02 — Migrate native configuration history and dependency views

- Owner: ChatGPT source; Codex validation via DSN-G10.
- Screens: S22. Journeys: J14.
- Source dependencies: DSN-09-01, DSN-02-07, DSN-02-08
- Proposed write paths: `apps/web/src/WorkspaceVersionControl.tsx`, `apps/web/src/ResourceHistory.tsx`.

Implementation:

1. Present resource revision, commit tree, branch and dependency identities with bounded readable differences.
2. Preserve current scoped history authorization and explicit unavailable/legacy states; show real dependents and conflicts.

Acceptance to prove:

- User can identify what changed without confusing stable resource and revision IDs.
- Unknown/missing history remains unavailable instead of reconstructed as evidence.

Negative cases: Private source revealed by dependency graph; Current mutable pointer treated as historical pin.

### DSN-10-03 — Migrate change review, release and rollback presentation

- Owner: ChatGPT source; Codex validation via DSN-G10.
- Screens: S22. Journeys: J14, J05.
- Source dependencies: DSN-10-02, DSN-05-05
- Proposed write paths: `apps/web/src/WorkspaceVersionControl.tsx`, `apps/web/src/OperationReviewSurface.tsx`.
- Backend boundary: E-REL-02 runtime activation remains a backend prerequisite for active controls.

Implementation:

1. Show proposed change, review, merge, immutable release and validation channel as separate exact operations.
2. Expose actual runtime activation only when supported by the integrated backend; show rollback constraints and preserved current authority.

Acceptance to prove:

- Merge or validation selection never looks like a production configuration activation.
- Current reviewer/candidate and stale-target constraints remain explicit.

Negative cases: Rollback appears to restore revoked permissions; Reference-only export called portable full content.

### DSN-10-04 — Migrate evaluation, Arena and improvement decisions

- Owner: ChatGPT source; Codex validation via DSN-G10.
- Screens: S23. Journeys: J14.
- Source dependencies: DSN-10-03, DSN-06-05
- Proposed write paths: `apps/web/src/NativeEvaluationPanel.tsx`, `apps/web/src/SkillImprovements.tsx`, `apps/web/src/WorkspaceVersionControl.tsx`.

Implementation:

1. Display exact baseline/candidate, suite, matched conditions, per-check outcome and actual scope of cost/latency.
2. Keep structural/synthetic, model, runtime, browser and human evidence distinct; unsupported live canary/replay remains gated.

Acceptance to prove:

- Failed, missing, skipped and incomparable results visibly block the relevant decision.
- A synthetic classification score is never a universal model-quality badge.

Negative cases: Aggregate score hides mandatory failure; Model evaluation duration confused with provider latency.

### DSN-10-05 — Migrate Operations diagnostics and recovery entry

- Owner: ChatGPT source; Codex validation via DSN-G10.
- Screens: S24. Journeys: J15, J11.
- Source dependencies: DSN-09-03, DSN-10-01, DSN-02-05
- Proposed write paths: `apps/web/src/WorkspaceAdministration.tsx`, `apps/web/src/UnknownModelRuns.tsx`, `apps/web/src/WorkbenchJobsPanel.tsx`.

Implementation:

1. Lead with actual actionable blocker and scoped work impact; disclose worker/queue/model/tool/cost evidence and timestamps.
2. Provide supported recovery/runbook links while distinguishing configured, observed, stale and unknown; preserve admin-only data.

Acceptance to prove:

- A heartbeat is not universal readiness and absent telemetry is not healthy zero.
- Recovery guidance matches supported actions and preserves unresolved reservations/effects.

Negative cases: Diagnostic page leaks private payload; Restart offered as proof of reconciliation.

### DSN-10-06 — Connect advanced evidence and capability discovery

- Owner: ChatGPT source; Codex validation via DSN-G10.
- Screens: S21, S22, S23, S24, S30. Journeys: J13, J14, J15, J16.
- Source dependencies: DSN-10-01, DSN-10-03, DSN-10-04, DSN-10-05
- Proposed write paths: `apps/web/src/WorkspaceView.tsx`, `apps/web/src/ui/ActionReadiness.tsx`, `apps/web/src/ProtocolStudio.tsx`, `docs/design/next/SCREEN_CONTRACTS.md`.

Implementation:

1. Connect current work blockers to the exact authorized tool/configuration/evaluation/Operations destination and safe return.
2. Publish a truthful supported-profile view derived from actual existing data; keep future capability descriptions distinct and no private global inventory.

Acceptance to prove:

- Advanced features are discoverable in relevant context rather than a new wall of admin controls.
- Every cross-domain link rechecks scope and reaches a real existing target.

Negative cases: Broken deep link silently returns to unrelated panel; Capability status inferred from installed package.

### DSN-G10 — Verify protocols, gitops, evaluation and operations

Owner: Codex. Source dependencies: DSN-10-01, DSN-10-02, DSN-10-03, DSN-10-04, DSN-10-05, DSN-10-06. Gate predecessors: DSN-G05, DSN-G06, DSN-G09.

Required scenario families: Q13, Q14, Q15, Q16, Q17. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). Advanced protocol/configuration/evaluation/Operations states are discoverable, scoped and truthful. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

## DSN-P11 — Integrated product quality and rollout

The exact integrated candidate passes declared technical/journey criteria and explicit visual/brand review with honest limitations.

### DSN-11-01 — Resolve integrated authorization, draft and recovery defects

- Owner: ChatGPT source; Codex validation via DSN-G11.
- Screens: S26, S30, S32. Journeys: J02, J04, J12, J16.
- Source dependencies: DSN-05-06, DSN-06-05, DSN-07-04, DSN-08-04, DSN-09-05, DSN-10-06
- Proposed write paths: `apps/web/src/App.tsx`, `apps/web/src/WorkspaceView.tsx`, `apps/web/src/Access.tsx`, `apps/web/src/assistantThreadDrafts.ts`, `docs/design/next/design-progress.json`.

Implementation:

1. Review Codex's exact integrated repros and fix bounded production regressions without weakening authority or evidence.
2. Reconcile shared late responses, quote invalidation, private draft retention and safe return behavior across migrated screens.

Acceptance to prove:

- Every critical source defect has a targeted correction and exact Codex reassignment.
- Unresolved blockers remain visible; historical evidence is not overwritten.

Negative cases: Making checks pass by removing authorization; Broad refactor obscures concrete issue.

### DSN-11-02 — Resolve responsive and accessible journey defects

- Owner: ChatGPT source; Codex validation via DSN-G11.
- Screens: S01, S02, S06, S09, S31, S32. Journeys: J01, J05, J16.
- Source dependencies: DSN-11-01
- Proposed write paths: `apps/web/src/ui/Primitives.tsx`, `apps/web/src/ui/tokens.css`, `apps/web/src/shell/WorkspaceShell.css`, `docs/design/next/design-progress.json`.

Implementation:

1. Fix exact reported keyboard, focus, touch, reflow, text-spacing, mixed-direction and screen-reader defects through shared ownership.
2. Apply the viewport/theme/role cases affected by each fix in the Codex handoff; avoid broad unreviewed selector workarounds.

Acceptance to prove:

- Critical paths have source corrections for every recorded accessibility/reflow blocker.
- No code-only claim that WCAG, zoom or visual inspection passed.

Negative cases: 400% ignored because200% passed; Overflow hidden clips action; Focus target removed.

### DSN-11-03 — Resolve visual inconsistency and retire superseded styles

- Owner: ChatGPT source; Codex validation via DSN-G11.
- Screens: S03, S04, S06, S09, S31. Journeys: J01, J03, J05.
- Source dependencies: DSN-11-01
- Proposed write paths: `apps/web/src/ui/tokens.css`, `apps/web/src/style.css`, `docs/design/next/DESIGN_SYSTEM.md`, `docs/design/next/design-progress.json`.

Implementation:

1. Use exact reference-versus-candidate findings to resolve typography, density, action hierarchy and repeated container inconsistencies.
2. Remove only verified superseded declarations/assets after their consumer migration; preserve unmigrated styles and document retained exceptions.

Acceptance to prove:

- Chosen visual direction is consistent through populated and failure paths.
- No competing theme or unexplained one-off component remains in the migrated scope.

Negative cases: Aesthetic fix changes button authority; Unused-style guess breaks unmigrated view.

### DSN-11-04 — Resolve measured frontend responsiveness and loading defects

- Owner: ChatGPT source; Codex validation via DSN-G11.
- Screens: S02, S04, S06, S24, S32. Journeys: J02, J15, J16.
- Source dependencies: DSN-11-01
- Proposed write paths: `apps/web/src/App.tsx`, `apps/web/src/WorkspaceView.tsx`, `apps/web/src/ConversationsPanel.tsx`, `docs/design/next/design-progress.json`.

Implementation:

1. Use Codex measurements to target unnecessary rerenders, heavy initial panels, image/font loading and unstable geometry.
2. Preserve actual request semantics and accessible content when deferring optional code/data; record provider wait separately.

Acceptance to prove:

- Performance corrections address concrete measurements on the declared host/profile.
- Lazy or virtualized content does not lose keyboard focus, search truth or protected-data invalidation.

Negative cases: Unmeasured speed claim; Virtualization loses row return; Aggressive caching bypasses current access.

### DSN-11-05 — Align documentation, brand surfaces and onboarding guidance

- Owner: ChatGPT source; Codex validation via DSN-G11.
- Screens: S29, S01, S03. Journeys: J01.
- Source dependencies: DSN-11-02, DSN-11-03
- Proposed write paths: `README.md`, `DESIGN.md`, `docs/WORKSPACE.md`, `docs/PUBLIC_READINESS.md`, `docs/design/next/BASELINE_AUDIT.md`.

Implementation:

1. Update supported ordinary-UI instructions, product glossary and reference/screenshot assets to exact integrated source.
2. Keep concept imagery distinct from actual product captures and preserve existing licenses/brand decisions; no marketing claims of unsupported autonomy.

Acceptance to prove:

- Docs and onboarding use the same names, supported actions and recognizable brand.
- Published captures identify source and do not silently replace historical evidence.

Negative cases: Prototype screenshot represented as shipping UI; Docs imply all futureMemory implemented.

### DSN-11-06 — Record migration closure, reversible rollout and remaining scope

- Owner: ChatGPT source; Codex validation via DSN-G11.
- Screens: S29, S30, S32. Journeys: J03, J05, J15.
- Source dependencies: DSN-11-02, DSN-11-03, DSN-11-04, DSN-11-05
- Proposed write paths: `docs/design/next/design-progress.json`, `docs/design/next/ROADMAP.md`, `docs/plan/PROGRAM_ROADMAP.md`, `CHANGELOG.md`.

Implementation:

1. Reconcile each migrated screen, source SHA, reference decision, backend blocker and Codex/owner outcome without rewriting past evidence.
2. Document supported release profile, source rollback boundaries and original-card crosswalk; prepare release handoff only.

Acceptance to prove:

- Source-integrated, verified, owner-accepted and deferred scopes are separately reportable.
- No automatic canonical acceptance, production rollout or main promotion occurs.

Negative cases: Mixed-source screenshots declared one candidate; Remaining backend gaps hidden by polished UI.

### DSN-G11 — Verify integrated product quality and rollout

Owner: Codex. Source dependencies: DSN-11-01, DSN-11-02, DSN-11-03, DSN-11-04, DSN-11-05, DSN-11-06. Gate predecessors: DSN-G00, DSN-G01, DSN-G02, DSN-G03, DSN-G04, DSN-G05, DSN-G06, DSN-G07, DSN-G08, DSN-G09, DSN-G10.

Required scenario families: Q01, Q02, Q03, Q04, Q05, Q06, Q07, Q08, Q09, Q10, Q11, Q12, Q13, Q14, Q15, Q16, Q17, Q18. Use [the exact handoff](CODEX_HANDOFF.md) and record actual results in [the ledger](design-progress.json). The exact integrated candidate passes declared technical/journey criteria and explicit visual/brand review with honest limitations. All required cases in the declared supported profile pass; unresolved critical vetoes block acceptance. A source merge, rendered concept or green build alone cannot accept this gate.

