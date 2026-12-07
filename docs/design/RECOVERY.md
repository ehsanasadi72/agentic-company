# Workspace design recovery

> Current planning authority: the owner requested a new whole-product redesign on 2026-12-07. See [the design program](next/README.md) and [scope/precedence](next/AUTHORITY.md). The recovery-only direction below is historical; preserve its source/evidence while using the new program for assigned redesign slices.

**Integration status:** the workspace recovery implementation and native foundation are now part of the canonical develop history. The old recovery/native branch names are historical aliases, not active bases for new work. This document preserves the original reference contract, production substitutions and acceptance boundaries; remaining same-fixture visual acceptance is tracked by FND-05.

## Historical authority and source boundary

The historical recovery task was to restore the supplied workspace-experience-v2 design faithfully and continue the native-platform plan. The owner explicitly rejected autonomous visual changes made during implementation. Earlier permission to explore a fundamental redesign does not authorize a new visual direction in this recovery.

| Reference | Exact source |
| --- | --- |
| Accepted design and synthetic reference | `design/workspace-experience-v2` at `a91815fffd0259341eccabc9c007e3706dfc2cb8` |
| Existing production implementation | `feat/workspace-first-work` at `55fdb1c4629b6f0fc5b1eb37fd926e4d67e6d10e` |
| Shared ancestor | `751d8cc1719d55b449da1f874969a9931533a3e7` |
| Recovery branch | `feat/workspace-design-recovery`, based on the production implementation |

The branches diverged: the feature is five commits ahead and one behind the design reference. At the original fork, the missing ecosystem document belonged to the unmerged design-only commit. The native candidate now retains the [ecosystem research](ECOSYSTEM.md) and its later implementation records; the [integration checkpoint](../plan/INTEGRATION.md) records this reconciliation without claiming the design PR was merged. Preserve the useful feature work rather than resetting the branch or assuming every difference is a regression.

The latest supplied target screenshot governs composition. The [reference](prototype/index.html), [redesign specification](REDESIGN.md), current semantic tokens and shared UI primitives supply the implementation details. Backend records and authorization govern content, states and available actions. If a reference assumes data the API does not expose, document the substitution; do not invent a finished output, active agent, activity event, count or permission.

## Journey handoff

**Operator and starting state.** A workspace member opens Home with a mixture of pending manual work, native mission tasks, real recorded advice, optional source material and an optional selected Project. Some installations have no configured model and no agent results yet.

**Job.** Understand what needs attention, start a request without losing its context, find the relevant work, inspect an actual result, and reach the existing exact-version decision.

**Observed friction.** The feature put the workspace name in the lead heading, permanently exposed setup controls in the composer, used shallow project cards, repeated recent task rows as activity, and retained a dense Work filter form. Existing Mission detail buried advisory results in task evidence. The design guide's frontmatter still described the older palette although production tokens had changed.

**Preserved contracts.** Private request draft and file handoff; active same-workspace Project validation; actual server filters and pagination; browser/direct-link semantics; identity and access boundaries; exact task/plan revisions; native execution and model admission; distinction between reported work, reviewed advice, QA and publication.

## Implemented recovery slices

| ID | Change | Authoritative data and limitations |
| --- | --- | --- |
| REC-01 | Outcome heading, compact growing composer, optional context/files, next-action strip below it | Actual accessible review total; unchanged private draft and attachment handoff. Button says Open Assistant because it navigates to review the request. |
| REC-02 | Richer focus cards, assigned participants, personal open tasks and a useful secondary rail | Current mission proposal, actual Project links and loaded task records. Counts explicitly identify loaded/preview scope. Team roles are recorded metadata; no fabricated activity. |
| REC-03 | Work quick views, search, optional filters, removable chips, List/Board and clearer read states | Existing server query and pagination controller. Refresh retains loaded depth; ordinary same-context failures may show labeled old rows. Access changes clear private rows. |
| REC-04 | Mission result preview and section navigation ahead of task/configuration details | Current-plan consultation evidence and work reports only. Advice resolves the exact recorded reference/mission/owner. Report version and actual artifact remain visible. This is not the future generic immutable-delivery model. |
| REC-05 | Consistent design authority, native-first plan and test-only local handoff | Corrected token documentation, additive 100-card backlog and explicit validation boundaries. The broad platform cards remain unstarted. |
| REC-06 | Retire stale Assistant readiness and quote snapshots | Refresh, failed reads/starts, target/output-limit changes and access/session invalidation remove prior positive results. Exact server quote/start payloads and private request identity remain unchanged. Unit/build verified; browser acceptance remains separate. |

The result preview links to the existing task review with its task version. It does not create a generic Approve action. Historical report versions remain labeled as historical task versions. Missing advice references produce an unavailable-result state; they never become a false claim that no results were recorded. Missing artifacts do not get download links.

## Fidelity rules for subsequent work

1. Keep the established sidebar, breadcrumb, palette and primary content hierarchy. Do not introduce another navigation or theme system.
2. Home begins with “Let’s move work forward.” and meaningful current context, followed by the compact request surface, the next action and useful work. The workspace identity remains in the shell.
3. Optional request metadata stays available through a concise disclosure. Preserve it across Home, Assistant and Back; navigation alone never uploads files or invokes a model.
4. Work leads with scannable title, owner, precise state and essential context. A field existing in the API is not a reason to expose it permanently.
5. A result surface shows inspectable content, actual provenance and the appropriate decision. Technical setup belongs where it is needed by the selected action.
6. Apply loading, unavailable, failed, stale, empty and access states to the source they describe. A failed read is not zero work.
7. Fix an observable keyboard, contrast or narrow-layout defect without using that fix as a pretext for another redesign. Record the adjustment and the affected viewport.

## Project context boundary

The first-work API added `context_project_id` to the private Assistant intake. It validates active same-workspace membership and includes the selection in replay conflict detection. The selection is saved background for the request. It does not make the conversation a Project conversation, guarantee Project placement for a created manual task, or grant Project tools, sources or budget. Those operations retain their own contracts. The interface therefore says Project context and explains that it is background for the request.

## Verification and remaining acceptance

See the current [implementation evidence](IMPLEMENTATION.md#workspace-recovery-batch) and [local acceptance handoff](LOCAL_ACCEPTANCE.md). Automated source checks and the production frontend build are separate from observed browser fidelity. The synthetic reference screenshots above predate this batch and must not be presented as screenshots of the changed React app.

The recovery environment did not contain a runnable Chromium binary; the browser installer was blocked by the network. The new browser scenario was therefore not executed here. Its Python syntax and fixture shape can be checked, but visual fidelity, browser interactions, zoom and real-service acceptance remain pending on the user's Local installation. This batch stays a draft until the relevant checks are recorded.

The [native-platform plan](../plan/README.md) continues from this recovery. It retains native agent execution, versioned deliverables, recovery, scoped tools, collaboration, automation, capability evaluation and dependable operation as explicit implementation work. None is implied by a corrected Home page. Foundation task completion is now recorded independently in the [task index](../plan/TASKS.md); the original REC-05 row describes the initial planning snapshot.

