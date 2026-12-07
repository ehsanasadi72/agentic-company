# Design baseline and gap analysis

## Contents

- [Scope and evidence](#scope-and-evidence)
- [Observed findings](#observed-findings)
- [Design hypotheses](#design-hypotheses)
- [Source inventory](#source-inventory)
- [Canonical program mapping](#canonical-program-mapping)

## Scope and evidence

Inspection date: 2026-12-07. Repository/source: `ehsanasadi72/agentic-company`, `develop` at `d204b06d15038c7e1f758fe3faacf9e3827002fd`. The source has seven primary areas and eleven tab identities in `workspaceNavigation.ts`; `routes.ts` additionally owns concrete Assistant, Task assistant, Agent Chat and detail routes. The main React entry and per-domain modules already carry significant business behavior.

This audit reads source and retained images. It does **not** operate the current application, execute a browser comparison, measure current layout/performance or interview representative users. The owner's dissatisfaction is direct user feedback; the causes below distinguish visible observations from hypotheses.

Retained images inspected by the planning owner:

| Asset | Evidence kind and boundary |
| --- | --- |
| `docs/design/screenshots/home-light.jpg` | Historical synthetic reference Home; sample content and simulated design behavior |
| `docs/acceptance/assets/fnd05-20261206/reference-work-1366.png` | Historical reference Work comparison |
| `docs/acceptance/assets/fnd05-20261206/production-work-1366.png` | Historical production fixture screenshot, not a fresh capture of this baseline |
| `docs/acceptance/assets/fnd05-20261206/production-work-390.png` | Historical production narrow Work screenshot |

`docs/plan/VISUAL_TARGET.md` and its linked `report.json` identify the original reference and captured production source. Those two image sets have different actual record counts; a difference in count is not a layout failure or evidence of fabricated data. Issue #114 reports approximately 115px of additional space before the first mobile row in the earlier comparison; this planning pass does not claim to remeasure that value. PR #139's later source correction requires its own Codex evidence.

## Observed findings

| ID | Evidence and observation | Consequence for the design contract | Planned response |
| --- | --- | --- | --- |
| DQ-01 | Retained Work captures place `Tasks`, `Work queue`, global record search, task search, quick views, a boxed summary and loaded count ahead of rows. The narrow screenshot stacks these blocks. | A valid feature can still displace the user's actual work and make hierarchy difficult to scan. | S06 / DSN-P05: one page title and contextual toolbar, header entry for global record search, task-local search, concise honest count by the list. Keep owner and review state visible. |
| DQ-02 | The reference Home foregrounds an outcome composer and synthetic useful outputs. Production substitutions and missing capability boundaries are described separately in the recovery record. | Attractive sample content is not a complete production design for empty, blocked, partial, denied and unknown states. | All screen contracts require realistic populated data plus reachable state variants and truthful capability mapping. |
| DQ-03 | Existing `DESIGN.md` has measured token claims and broad visual rules; the three skills are short procedural guides. Detailed component anatomy, per-screen data/actions and scoped work-packet templates are not present at this depth. | A smaller model must infer too many design decisions and can produce inconsistent fragments while following the prose. | Explicit component contracts, screen IDs, journey IDs, proposed token map and single-card work packets. |
| DQ-04 | Current skills tell implementers/reviewers to run checks without honoring the owner's current ChatGPT/Codex ownership split. | A future agent can take the wrong role or mistake its own source review for execution evidence. | Update all three skills with role-aware instructions and typed evidence outputs. |
| DQ-05 | Historical recovery-only visual freeze appears in AGENTS, DESIGN, UX_SPEC and RECOVERY, while general redesign language exists elsewhere. | Agents can either refuse the newly requested redesign or treat old freedom as permission for arbitrary local redesign. | A dated authority record and entry-point notices preserve history and establish one current program. |
| DQ-06 | `tokens.css` contains both semantic variables and broad scoped component/layout selectors; `style.css` and many domain CSS files also style controls and panels. `Primitives.tsx` supplies a small shared base. | Adding another theme or broad override would make ownership and migration harder to reason about. This is a source-maintenance risk, not a measured runtime defect. | Token/alias inventory, primitive-first migration and explicit removal of superseded selectors per migrated slice. |
| DQ-07 | The application differentiates Task, Run, advisory review, QA, cost and external effects. Historical docs repeatedly prohibit collapsing them into green success. | Simplification must preserve meaning while reducing default visible detail. | Plain-language summaries plus scoped evidence disclosure, specific verbs and separate domain status labels. |
| DQ-08 | Settings is composed from many domain panels in `WorkspaceView.tsx`; future surfaces include Memory, Protocol Studio, configuration history and evaluation. | A single long settings stack is difficult to scale into the complete product. Current discoverability needs fresh usability observation. | Purpose groups using existing routes/anchors first; data-driven capabilities; a scoped future route migration only when needed. |
| DQ-09 | Historical browser/contrast evidence exists; owner feedback still rejects overall quality. | Technical pass, reference similarity and owner satisfaction are different evidence classes. | Separate accessibility, journey, visual/brand and domain-correctness gates; no weighted average can hide a critical failure. |

## Design hypotheses

The following are proposed improvements, not proven research results:

- A single useful primary work surface, modest context rail and progressive disclosure will make daily actions easier to understand than many equally emphasized panels.
- Clear role/output language will be easier for new users than leading with runtime configuration and technical identifiers.
- Consistent row, inspector, exact-review and recovery patterns will reduce repeated learning across Tasks, Skills, configuration releases and Memory.
- Review-first testing with populated fixtures and realistic interruptions will expose gaps hidden by polished empty screens.
- A visible distinction between saved, started, waiting, produced and reviewed will improve confidence without forcing implementation details into every action.

DSN-G00/G11 and the validation plan require observations against these hypotheses. Document disconfirming results and adjust a shared contract, rather than asking every screen implementer to improvise.

## Source inventory

| Layer | Current ownership and read points |
| --- | --- |
| Design guidance | `DESIGN.md`; `.agents/skills/agentic-ux-journey`, `agentic-ui-build`, `agentic-ui-review`; historical `docs/design/` |
| Shell/routes | `apps/web/src/App.tsx`, `routes.ts`, `workspaceNavigation.ts`, `WorkspaceView.tsx`; `shell/MobileWorkspaceNav.tsx`, `WorkspaceSwitcher.tsx`, `AccountMenu.tsx`, `WorkspaceShell.css` |
| Shared visual system | `ui/tokens.css`, `ui/Primitives.tsx`, `ui/ComponentSheet.tsx`, `ui/Icon.tsx`, `style.css`, `Access.tsx` |
| Home/Assistant | `WorkspaceDashboard.tsx`, `AssistantFlow.tsx`, `ConversationsPanel.tsx`, `AssistantContext.tsx`, `ConversationReadiness.tsx`, `ui/RequestComposer.tsx` |
| Work/delivery | `WorkInbox.tsx`, `WorkSearch.tsx`, `ManualTasks.tsx`, `MissionsPanel.tsx`, `MissionTaskBoard.tsx`, `MissionDocuments.tsx`, `TaskNativeRunPanel.tsx`, `ReviewInbox.tsx` |
| Team/Knowledge | `OrganizationPanel.tsx`, `AgentDetail.tsx`, `AgentConfiguration.tsx`, `KnowledgePanel.tsx`, `SourcesPanel.tsx`, `MemoryPanel.tsx`, `MemoryStudio.tsx`, `SkillBuilderPanel.tsx` |
| Advanced/settings | `RoutinePanel.tsx`, `WorkbenchJobsPanel.tsx`, `ModelConnections.tsx`, `ModelProfiles.tsx`, `WorkspaceAdministration.tsx`, `ProtocolStudio.tsx`, `WorkspaceVersionControl.tsx`, `NativeEvaluationPanel.tsx` |

Read `SCREEN_CONTRACTS.md` for precise mapping. Paths are source entry points, not a blanket reservation to edit all modules. New component files remain proposals until assignment. There is no `shell/WorkspaceShell.tsx` at this baseline; the shell is composed through existing owners. Do not invent it as a required starting dependency.

## Canonical program mapping

At this source, README records 41/171 accepted (24.0%) and 155/171 started or accepted (90.6%). The design plan changes neither count. Source-start coverage is not finished product coverage or design completeness.

| Design phase | Existing requirement families | Boundary |
| --- | --- | --- |
| DSN-P00..02 | M0 FND-05/E-FND-04, M1 UX-01/02; shared UX contracts | New detailed design preparation does not reaccept historical cards. |
| DSN-P03..04 | M1 UX-03..07/09, API-01/02; M2 CTX-01/RUN/UX paths | Reuse current scope, drafts, quotes and backend meanings. |
| DSN-P05 | M2 UX-08/10..16, DEL-01..06, A-03..10 | Review/delivery/recovery UI follows exact supported domain state. |
| DSN-P06..07 | M3 UX-17..22, ORG/KNW; M7 CTX-02..04/A-15 | Native Memory's supplemental cards remain separately planned and paused. |
| DSN-P08 | M4 AUTO/CAP/TOOL, A-12 | Future capabilities stay gated; no UI-only execution. |
| DSN-P09 | M3 E-IDN; M8 OPS-01..04 and access/security contracts | Simplify configuration without changing authority or exposing secrets. |
| DSN-P10 | M5 E-UX-01/02; M6 A-13/14; M7 E-UX-03/A-16; M8 operations | Configuration selection, evaluation, activation and production effects remain distinct. |
| DSN-P11 | M1/M3/M4 UX gates, M9 integrated release/user acceptance | New source-bound evidence and owner review; no automatic release or main promotion. |

These are mappings, not duplicate requirements. The DSN catalog decomposes design implementation; canonical acceptance still requires its original exact criteria, dependencies and independent evidence. Existing program ledgers and the Memory ledger remain authoritative for their own scopes.
