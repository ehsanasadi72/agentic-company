# Roadmap, milestones and parallel work

This is an ordered delivery plan, not an estimated completion date. Size labels describe a bounded review unit, not a promise of model-hours. Reforecast after the first 8–10 accepted implementation cards, using actual implementation, review, rework and integration time. Do not assume several agents touching the same schema or controller create linear speedup.

## Delivery waves

| Wave | User-visible result | Core work | Exit evidence |
| --- | --- | --- | --- |
| P0 — Establish the truth | A reproducible starting point and executable task contract | Baseline drift, action/runtime inventory, frozen additive contracts, evidence discipline, visual brief | Exact baseline/fixture records; no unresolved first-slice contract; skip-aware check reporting |
| P1 — Make current capabilities usable | Readable shell, useful Home, simple first work and retained requests | Shared tokens/primitives, shell, forms, Home/Assistant entry | Keyless task and configured request journeys through production routes; laptop/narrow/keyboard evidence |
| P2 — Complete native delivery | A request becomes a real inspectable draft, with reliable scoped review and recovery | Native run/policy, tool loop, context, immutable output, first delivery/review composition | Release-brief scenario with two native specialists, source revisions, worker interruption, exact-revision review |
| P3 — Complete the daily workspace | Understandable work, team, knowledge, decisions and collaboration | Agent Studio, Knowledge/Memory/Skills surfaces, membership, work discussion and search | Cohesive normal user journeys; permissions and source/privacy boundaries hold across screens |
| P4 — Add controlled repeatability | Reviewed routines and broader native capabilities | Scheduling/triggers, native tool extensions, evaluation/improvement, bounded execution profiles | Duplicate/overlap/restart/limit cases; versioned skill comparisons; evidence for each advertised tool |
| P5 — Operate a dependable installation | A diagnosable, recoverable private deployment | Existing smoke/DR wired into gates, telemetry, quotas, rotation, role isolation, model compatibility | Named installation matrix, restore rehearsal, auth/provider/capacity evidence on exact revision |
| P6 — Release and improve | A supported release with honest limitations and an upgrade path | Integrated acceptance, docs, migration/recovery packet, release candidate and feedback cadence | All required gates executed; no hidden skips; versioned release evidence and known limitations |

Tasks can start across waves when their explicit dependencies are complete. For example, operations evidence work need not wait for UI completion. Wave exit gates are product acceptance boundaries, not a requirement to serialize every individual task.

## First vertical slice

The first substantial result must use the existing stack:

- Create/select a workspace and preserve an outcome request through any needed model setup.
- Choose or prepare native Researcher and Writer profiles under a bounded policy.
- Pin two synthetic source revisions; research and draft a real Markdown deliverable.
- Show its producer, version, sources and linked work on Mission detail.
- Request changes and review the new revision without overwriting prior decisions.
- Interrupt one worker and exercise the supported recovery path; show unknown outcomes honestly.

A manual/keyless version validates entry and review without claiming provider execution. A separate configured native run proves the model/worker path. These must remain separate evidence records.

## Milestone gates

| Gate | Required result | What it does not claim |
| --- | --- | --- |
| GATE-00 | Baseline, contracts and evidence reporting ready for bounded implementation | New product capabilities implemented |
| GATE-01 | Existing work is easier to start and inspect in the production redesign slice | General agent autonomy or broad tool support |
| GATE-02 | Native request-to-versioned-output-to-review journey works with failure recovery | Arbitrary browser/terminal or every document format |
| GATE-03 | Team, collaboration, knowledge and review form a coherent daily workspace | Enterprise directory or unlimited organization scaling |
| GATE-04 | Bounded routines and the selected additional native tools pass their fault cases | An unrestricted plugin marketplace or self-modifying autonomous company |
| GATE-05 | Selected private deployment passes operations/security/restore gates | Every environment/provider/IdP supported |
| GATE-06 | Release candidate and published scope have exact-revision evidence | Future deferred capabilities complete |

The authoritative gate dependency lists are in `backlog.json` and visible in the [task index](TASKS.md). A gate card records evidence and gaps; it never silently implements missing feature work.

## Parallel lanes and integration ownership

Use at most three implementation lanes initially: native/backend, UX, and validation/operations. An integration owner selects ready tasks, resolves shared contracts, allocates migrations and reviews combined behavior. Additional agents can review or write tests on isolated fixtures; they should not all edit one controller.

Lock groups prevent overlapping high-conflict work: `db-schema`, `auth-route-registry`, `api-client`, `web-shell`, `web-assistant`, `web-work`, `web-mission`, `web-team`, `web-knowledge`, `web-settings`, `design-tokens`, `model-accounting`, `native-dispatch`, `tool-registry`, `deployment`, `ci`, and `plan-catalog`. Task-specific locks may refine these. `next` returns a ready set and exposes locks; it never grants a lock or starts a worker. Before assignment, the coordinator records active ownership and filters overlap. Do not acquire a task already in progress.

A contract/schema task lands before consumers. Use one migration author at a time; assign the next Alembic revision only on a current branch. Split API projection, worker behavior and UI migration where the card identifies separate boundaries. A larger model reviews irreversible semantics; lower-cost models do localized implementation, tests, fixtures and documentation.

## Integration sequence

Start from the plan's integration branch while it is a draft. Implement one card per branch or one tightly dependent pair explicitly named in the brief. A dependent task can use the predecessor's branch when necessary, with its exact SHA and PR dependency recorded. Rebase only the task's own branch; never force-update shared history. After the plan is merged, the coordinator updates the execution base and reconciles completed records before assigning more work.

Run focused checks on each card. At milestone integration, exercise the complete journey against the integrated revision. This catches composition failures that component tests cannot prove. Do not rerun a costly full live-provider suite for every CSS change; do not skip real provider/recovery gates before claiming native completion.

## Scope and sequencing changes

If a dependency is genuinely absent, record the concrete missing contract and split the card. If an existing service already implements a requirement, test and connect it rather than rewrite it. If scope exceeds one reviewable change, add child cards with IDs, dependencies and acceptance before implementation. Preserve the parent requirement in traceability; do not mark it done merely because its first child landed.

The roadmap is complete for the declared release scope. New product ideas enter a later explicit change request with user outcome, dependency and evidence cost. A long wish list is not a reason to delay the first genuinely useful native workspace.

## Proposed additional product scope

The requested GitLab-like workspace version control, registry distribution, native protocol gateways and Keycloak identity integration are specified in the [extension roadmap](ECOSYSTEM_EXTENSION.md). Its new work is not included in the original progress denominator until reviewed rebaselining. Start the foundational contract design in parallel; preserve the first native delivery and current gates.

## Unified delivery view

The [M0-M9 program roadmap](PROGRAM_ROADMAP.md) now indexes every original and additional card once, including execution assurance. The original waves and gates remain source contracts. Use the combined program report for whole-product progress; do not double count the old wave views.
