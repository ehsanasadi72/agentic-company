# Product design roadmap

## Contents

- [Outcome and status](#outcome-and-status)
- [Phases and evidence](#phases-and-evidence)
- [Implementation waves](#implementation-waves)
- [Shared work and backend dependencies](#shared-work-and-backend-dependencies)
- [Migration and rollout](#migration-and-rollout)
- [Reporting](#reporting)

## Outcome and status

Make the complete native product understandable, visually coherent and useful on a 14-inch laptop and narrow screens: request → scoped work → real output → exact decision → next action. The owner treats this as a high-priority product and brand program. This document supplies future implementation order; it does not claim that production has been redesigned.

The authoritative catalog contains 64 source-development cards and 12 Codex gates across 12 phases. All future entries start planned / NOT_RUN. The detailed [screen contracts](SCREEN_CONTRACTS.md) cover 32 surfaces and the [journeys](JOURNEYS.md) cover 16 complete paths. The original M0–M9 and Native Memory programs retain their own ownership, dependencies and evidence.

There is no delivery-date estimate. Source integration, actual verification and owner visual acceptance must be measured independently. A large catalog does not prove a good interface; the first populated path must demonstrate the chosen hierarchy before broad migration.

## Phases and evidence

| Phase | Scope and bounded source work | Cards | Exit gate |
| --- | --- | ---: | --- |
| DSN-P00 — Evidence and decisions | Current source/route audit, owner findings, concrete reference choice, supported data/action/state map | 4 | DSN-G00: exact baseline/reference records and a concrete decision for the first visual slice |
| DSN-P01 — Brand and foundations | Semantic tokens/aliases, type/spacing/geometry, icon/asset use, themes/motion/density, product copy | 5 | DSN-G01: actual implemented roles across both themes and applicable accessibility evidence |
| DSN-P02 — Shared components | Buttons/forms, section states, dialogs/inspectors, collection rows, composition, source pickers, evidence and graph alternatives | 8 | DSN-G02: component state and interaction contracts demonstrated with meaningful fixtures |
| DSN-P03 — Shell and first use | Desktop/compact/mobile shell, workspace directory, setup, session/role recovery and contextual search | 5 | DSN-G03: identity, navigation, first useful manual work and safe return through normal paths |
| DSN-P04 — Home and Assistant | First outcome, returning attention, request/proposal, conversations/Run inspection and scoped context | 5 | DSN-G04: request survives setup, uses exact consent, and reaches a truthful supported result/recovery |
| DSN-P05 — Work and review | List/board, Task, Mission, documents/evidence, Inbox, Project/Goal context | 7 | DSN-G05: find work, follow real dependencies and review the exact output without losing queue context |
| DSN-P06 — Team and Skills | Team roster, template/setup, Agent Studio, Skill authoring and evaluated improvement | 5 | DSN-G06: specialist identity/configuration/grants/readiness and exact revision review stay distinct |
| DSN-P07 — Knowledge and Memory | Discovery, import/revision/export, current Memory/Studio, future capability presentation | 4 | DSN-G07: scoped sources/memory are usable and protected; unsupported future behavior is separately blocked |
| DSN-P08 — Routines and Workbench | Reviewed Routine builder, occurrences/publication, actual Workbench output and code/QA review | 4 | DSN-G08: supported automation and execution evidence are understandable without invented runtime support |
| DSN-P09 — Settings and access | Purpose-based setup, models, spend/unknown usage, identity/service grants and workspace lifecycle | 5 | DSN-G09: an authorized user resolves a real prerequisite and returns with work intact |
| DSN-P10 — Advanced product surfaces | Tools/Protocol Studio, GitOps history/change/release, evaluation and Operations with contextual entry points | 6 | DSN-G10: supported version/evidence/activation semantics are clear and current access remains enforced |
| DSN-P11 — Integrated quality | Source corrections from actual findings, responsive/accessibility fixes, style cleanup, measured responsiveness, docs and rollout record | 6 | DSN-G11: exact integrated candidate, usable critical journeys and explicit owner visual/brand decision |

Read [BACKLOG.md](BACKLOG.md) for all 76 entries and [design-program.json](design-program.json) for exact dependency, write-path, negative-case and ownership fields. Gates use the Q01–Q18 scenario families and VP-01–VP-08 environments defined by the validation contract. Those IDs are supporting cases, not extra progress cards.

## Implementation waves

### Wave A — Establish one trustworthy design direction

Prepare DSN-P00 and the concrete Work/Assistant/review references. The existing proposal retains recognizable teal identity while correcting hierarchy, density, disclosure and action meaning. The owner reviews actual populated compositions, including a narrow view, rather than only a color board. Freeze one chosen reference revision and its exceptions.

Current historical images remain useful baselines, but cannot be renamed as fresh current screenshots. Codex produces fresh captures for the selected source. Complete identity and action mapping before hiding technical details; the user's next decision still needs its target, scope and consequence.

### Wave B — Build shared foundations and a useful vertical path

Implement DSN-P01 and the minimum DSN-P02 families required by shell, Work and exact review. Keep token ownership in the existing system. Migrate the shell and one complete everyday path: Home/Assistant → Work/Task → output/review → return. Run Codex's relevant checks as source slices integrate; source development can continue in independent lanes.

Prioritize the known Work mobile hierarchy within DSN-05-01. Use the same records, viewport, role and state for comparisons. Treat RUN-06 and other backend dependencies under their original production contracts; the UI presents only actually supported continuation controls.

### Wave C — Expand consistent everyday work

Complete Home/Assistant and Work/review, then Team/Agent/Skills and Knowledge/current Memory. Reuse component and navigation patterns rather than implementing a separate layout language for each domain. Carry the identity, draft, pending response and return-state contracts through real data flows.

The paused Native Memory program stays paused. This wave can improve current Memory controls and specify future surfaces; it does not implement recall/reflection/graph features or accept their MEM gates.

### Wave D — Integrate administration and advanced capabilities

Complete Routine/Workbench, Settings/models/access, then Protocol/GitOps/evaluation/Operations. Purpose-based settings and contextual links keep these capabilities discoverable without forcing a technical control panel into the daily work path.

Finish ordinary supported UI journeys first. Broader live browser, remote execution, release activation, adaptive model routing and general evaluation require their own backend support. The design ledger records exactly which feature profile is covered; showing a disabled future action is not acceptance of its intended behavior.

### Wave E — Resolve measured quality gaps and prepare release handoff

Use exact Codex findings to make bounded source fixes. Review all migrated screens against the chosen visual system with populated, empty, failed, revoked and unknown states. Collect representative-user observations and the owner's explicit brand/visual decision. Preserve disagreement or remaining confusion as findings; do not average it away with build success.

Reconcile source, screenshots, test/build identity, role profiles and supported features on the actual integrated candidate. Update docs/README and record reversible source rollout guidance. The existing M9 release process owns release authorization; this program does not publish or promote main.

## Shared work and backend dependencies

| Lane | Can proceed after frozen shared source | Must serialize or coordinate |
| --- | --- | --- |
| Foundations | Token/component contracts and one family at a time | `ui/tokens.css`, `ui/Primitives.tsx`, global CSS and component sheet |
| Shell/navigation | Selected route/IA contract | `App.tsx`, `routes.ts`, `workspaceNavigation.ts`, `WorkspaceView.tsx`, `api.ts` |
| Home/Assistant | Composer, field/state/quote patterns | Private drafts, source/attachment context, model admission and conversation owner |
| Work/review | Collection/inspector/evidence patterns | Shared Work selection/return, Task/Mission state, exact review handlers |
| Team/Knowledge | Shared state/form/detail components | Agent configuration, Skill activation, current source/memory authority |
| Administration | Shell/role/state patterns | Settings composition, service identity, model cost and native configuration owners |
| Codex validation | Exact integrated source/fixture/reference | Test files, evidence/acceptance ledger and isolated environment; production defects return to source owner |

The catalog's lock keys are scope declarations, not reservations. At assignment, record the actual current owner and source generation. Update a dependent packet when a shared contract changes. Do not copy entire controllers into new screens merely to avoid shared ownership.

Large existing files require bounded presentation seams. For example, a Conversation migration should identify the exact renderer/state handlers used by its assigned path, preserve the current controller and authorization checks, and extract a presentational component only under a declared new path. A smaller model should receive that seam and the required neighboring code; it should not be tasked to independently rewrite a large conversation or Work controller.

## Migration and rollout

1. Establish reference/contract and exact baseline, without changing application data.
2. Extend shared tokens/primitives with compatible interfaces; retain required aliases until consumers migrate.
3. Migrate one route/journey slice using existing server/client behavior and ordinary entry points.
4. Record source integration and exact Codex handoff; repair concrete source defects.
5. Accept the declared scope only with required evidence, including visual/usability decisions where applicable.
6. Remove superseded styles or unused reference code only after their consumers and historical evidence are accounted for. Do not delete historical assets merely to make the repository look clean.

A UI rollback restores compatible source presentation; it must not reset live work, access, budgets, accepted revisions or external effects. Prefer source-compatible increments and existing deployment controls. Introducing new rollout flags, a routing framework or a component library is not assumed by this plan; any necessary addition needs its own exact contract and migration rationale.

## Reporting

Report these values separately:

- Planning/specification and repository skill source delivered.
- Source cards integrated out of 64, with exact PR/commit and backend limitations.
- Codex gates accepted out of 12, with passed/failed/skipped/blocked/not-run cases.
- Screens/journeys covered in the declared profile, including unknown and revoked states.
- Owner visual/brand acceptance for exact references/candidates.
- Original canonical card acceptance, updated only through its own criteria.

At creation: future source cards 0/64 integrated, Codex gates 0/12 accepted, new visual acceptance not recorded. This says nothing against the existing application or historical 41/171 acceptance; it prevents a planning document from becoming fictional implementation progress.
