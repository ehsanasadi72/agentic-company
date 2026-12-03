# Shared implementation contracts

These are **target contracts**, not a statement that the proposed APIs or tables already exist. The FND-02 [contract map](CONTRACT_MAP.md) freezes the initial additive route, field, scope, visibility and migration decisions against the FND-04 source inventory. It identifies owning cards and compatibility checks. Reuse existing authoritative APIs whenever they already express the operation. New paths in task cards are proposed filenames.

## C1 — Identity, scope and versions

Every persisted or projected work object carries a stable workspace identity. Project, mission, task, conversation, agent, run and source IDs are related through validated foreign keys/policy, not trusted merely because the client sent them together. Private conversation and source visibility remain independent of workspace membership. Delegation cannot widen a parent's allowed scope.

A mutation of an existing versioned object states the expected version/hash required by that operation. Creation uses its existing scoped idempotency contract; do not add an arbitrary expected-version field to every endpoint. The server checks the actor, scope, lifecycle status, version and active grant in the same relevant transaction/dispatch boundary. Repeated request identity with the same canonical payload returns the original outcome; reuse with changed payload is a conflict. Retain per-operation idempotency rules rather than inventing one global retry policy.

Prefer existing error behavior. For new APIs, use stable reason codes: validation failure, forbidden/unavailable target, stale version, exhausted budget, unsupported capability, unavailable prerequisite and unknown outcome. Preserve the repository's non-disclosure policy for inaccessible IDs. Error bodies must not leak credentials, private source excerpts, connection details or another workspace's existence.

## C2 — Independent state dimensions

| Dimension | Authoritative fact | Forbidden inference |
| --- | --- | --- |
| Request | A request/proposal/task was saved | A model or worker has executed it |
| Model call | Queued, dispatched, response received or outcome unknown | Business work is complete |
| Work | Current task/mission state with dependency/owner reason | A dependency is satisfied by any generic Completed label |
| Delivery | A specific persisted revision and content hash exist | It is independently verified, published or accepted |
| Review | A particular actor decided on a particular target/revision/action | Other revisions or unrelated effects are approved |
| QA | The scoped test/receipt and its review establish a specific result | All product correctness or release readiness is proven |
| External effect | An intent was staged/sent/confirmed/failed/unknown | A cancellation request reversed the external action |
| Cost | Reserved, recorded, settled or unresolved usage | Reservation is final provider billing |

Use `taskStatus.ts`, `workBoard.ts`, `missionStatus.ts` and existing server predicates as the baseline for labels. Any new normalized state is a read projection with an explicit mapping and tests, not a rename of every stored enum. No green success treatment for an unverified completion report. No invented percentage based on elapsed time or number of visible messages.

## C3 — Native run and events

Initial implementation: RUN-01 adds optional `native` and `native_items` members to the existing owner-private run inspection/event routes. It preserves current fields and integer cursors, starts with existing model run identity, and adds no global event bus or generic executor. Concrete field/source mappings and later-family identity rules are in [C3 of the contract map](CONTRACT_MAP.md#c3-first-run-projection).

A shared inspection envelope identifies `schema_version`, `workspace_id`, optional scoped work IDs, `run_kind`, `run_id`, `run_version`, current authoritative state/reason, `observed_at`, supported controls, pinned input/configuration references, output references, and cost/reservation references. `run_kind` is an allowlisted family, not a user-supplied database/table selector. Unknown future versions fail safely.

A step has a stable ID, parent run, attempt/generation, input hash, outcome and receipts. A retry creates or resumes the documented attempt boundary; it does not silently erase a failed attempt. Old worker results are fenced by claim token and generation. Model call identity and work-step identity remain distinct.

An inspectable event contains `event_id`, a server-ordered cursor, `occurred_at`, `run_kind`, `run_id`, scope, a typed event kind, concise safe summary, causation reference and structured authorized object references. Do not persist hidden reasoning as progress. Pages and reconnects deduplicate event IDs; access is rechecked on reads/reconnects, and expired cursors trigger an explicit resnapshot. Initial polling is acceptable; streaming cannot bypass the same policy.

Controls are a supported-operation set for each concrete run kind: request stop, cancel queued work, pause future dispatch, resume a verified boundary, inspect or reconcile. A projection cannot promise controls the owner service lacks. A new control mutation must include expected version and idempotency identity, check authority, and return the recorded intent plus the actual confirmed state. Resume rechecks source, grant, budget, owner and policy revisions. Unknown outcomes require reconciliation first.

## C4 — Deliverables and exact review

Initial implementation is staged explicitly: DEL-01 projects typed legacy outputs with nullable persisted delivery/revision IDs; DEL-02 creates actual immutable Markdown document grouping/revisions using managed bytes; API-03 adds exact human document review. The collection, detail/review routes, proposed tables, one-decision-per-revision rule and visibility defaults are frozen in [C4 of the contract map](CONTRACT_MAP.md#c4-outputs-and-document-revisions).

A delivery projection includes: stable delivery ID; workspace and optional project/mission/task; kind/media type/title; actual managed artifact or existing result reference; immutable revision; byte length and SHA-256; creator/run; authorized source/input revision references; creation time; review state scoped to that revision; preview/download availability; and supported decision links.

First native output type: UTF-8 text/Markdown. Preview through existing safe rendering and managed download policy. Active HTML, executable embeds and arbitrary filesystem paths are not accepted as document previews. Existing code changes and QA evidence keep their own viewer and authority. Other document formats are explicit later capabilities, not a claim that renaming a file exports that format.

A new revision never overwrites the previous content/hash/decision. Publishing or changing sharing scope is an explicit operation. Updating a current-revision pointer uses optimistic concurrency. A reviewer deciding on revision 2 does not approve revision 3 created concurrently. Download, citation expansion and historic revision reads reauthorize the caller.

Existing effect-specific review APIs remain authoritative. A new document-review API records decision kind, delivery revision/hash, expected review/object version, actor, optional feedback and request identity. Accepting a document means accepting that revision for its stated purpose. It does not authorize external publication, spend, execution or a release.

Proposed additive read surface, to freeze in FND-02: a workspace-scoped deliveries collection with validated work filters and cursor pagination, plus exact delivery/revision detail. Existing task/conversation responses may link to it. Preserve old evidence fields and routes during migration; do not backfill fictitious deliverables from every historic chat message.

## C5 — Action readiness

The initial additive route is `GET /api/workspaces/{workspace_id}/action-readiness`, with explicit read policy, no-store response and no mutation/network/provider work. [C5 of the contract map](CONTRACT_MAP.md#c5-action-readiness-implementation-contract) freezes accepted scope combinations, redaction, deterministic status aggregation and the existing preflight to open. Background Assistant Project context is not an execution binding. Agent-only/Home checks remain unknown when the required saved scope is missing. Unsupported document review stays explicit until its owning cards land.

The proposed `ActionReadinessView` is a server projection for one requested action and authorized scope. The initial action set is `save_task`, `assistant_reply`, `plan_mission`, `consult_specialist`, `execute_task`, and `review_delivery`; unsupported combinations are explicit.

```json
{
  "schema_version": 1,
  "action": "assistant_reply",
  "scope": {"workspace_id": "<uuid>", "conversation_id": "<uuid>"},
  "supported": true,
  "authorization": "allowed",
  "readiness": "blocked",
  "observed_at": "<UTC timestamp>",
  "stale_after": "<UTC timestamp>",
  "checks": [{"code": "MODEL_SETUP_REQUIRED", "status": "blocked",
    "label_key": "readiness.model_setup_required",
    "remediation": {"kind": "ask_admin"}}],
  "preflight_kind": "conversation"
}
```

Support, permission and prerequisites are independent. Authorization is `allowed`, `denied` or `unknown`; unknown is reserved for an unimplemented capability or unresolved required scope. Check statuses are `passed`, `blocked`, `unknown` or `not_required`; readiness is `ready`, `blocked` or `unknown`. An allowed caller may receive redacted blockers without administrator connection/budget details. Registered internal route keys control navigation remedies; never emit arbitrary redirect URLs.

The projection does not reserve money or authorize execution. The existing conversation readiness and start APIs still bind capacity/price revisions, context hash, selected references, images and limits. Mission planning uses its own exact quote/preflight. New dispatch revalidates even if a summary was Ready milliseconds earlier. Cache by actor, action and complete scope; invalidate on access or relevant configuration changes and reject late results after workspace switch. A missing model never blocks manual work that does not require inference.

## C6 — Work policy, tools and effects

A native work policy pins a finite set of capability/grant IDs, allowed source/target scope, effect classes, expiry, maximum steps/tool calls/time/delegation, concurrency and budget. It composes existing grants and cannot override a denial, revoked grant or project restriction. Generated instructions never broaden the policy. Children receive the same or narrower effective authority.

The TOOL-01 versioned capability bundle now connects to the private conversation readiness, exact quote, native admission and sequential read dispatch paths through RUN-02/RUN-03. The immutable policy binds the existing reservation, model/context/skill pins, exact grant scope and versions, expiry and finite call/time bounds. The legacy single-grant path remains independently supported. No write capability, delegated authority or universal mission policy is implied; acceptance gates remain pending.

Each registered tool declares versioned schemas, effect class, permitted input roots/destinations, credential use, timeout/result limits, receipt shape, and safe retry/reconciliation policy. Admission constructs the permitted tool set; the model proposes a name/arguments, and trusted code resolves the grant. Unsupported tools remain visibly unavailable.

A receipt binds tool/schema/grant/policy versions, exact canonical input hash, actor/scope/run/step, dispatch/result state, output references, timestamps and safe diagnostics. Credentials and private payloads never enter public logs. Preserve durable send markers and conditional target revisions for writes. Egress approval includes actual destination resolution and redirects; an approved original hostname alone cannot authorize arbitrary redirects or private-network targets.

Productize current fixed offline Workbench capabilities before introducing broader execution. `terminal.inspect` is inspection; `browser.screenshot` is static sanitized HTML rendering. Add deterministic command/test profiles, patch batches and live browser capabilities only through separate reviewed manifests and receipt tests. No Docker socket in API/model processes.

## C7 — Context, knowledge, memory and skills

A context manifest records selected source/revision/hash, access scope, purpose, excerpt bounds, skill/model policy versions and truncation/summary decisions. It is inspectable before admission when the current API requires confirmation and pinned to the run. Summaries and retrieval indexes are derived; canonical source revisions and access policy remain authoritative.

Source revocation/forgetting removes eligibility for future context and invalidates corresponding caches/index references. Historical evidence is retained or removed according to explicit policy and is never an excuse to expose revoked content. A citation must resolve to the pinned authorized revision and exact quoted span where applicable.

Memory has an owner, visibility, provenance, revision and lifecycle. A candidate memory or skill change is proposed data until authorized activation. Skill revisions never contain credentials or confer permissions. Evaluation pins dataset/version/model/parameters/skill revision and reports executed, skipped and live checks separately. A syntactically valid skill is not behaviorally verified.

## C8 — Routine, trigger and occurrence

A reviewed routine version defines objective/template, inputs and their resolution policy, accountable owner, bounded native execution policy, trigger, timezone/calendar semantics, approval rules, retention and stop conditions. Definition changes create a version; they do not silently alter already admitted occurrences.

Each scheduled/event occurrence has a unique identity derived from routine version and intended occurrence/event identity. Materialize ordinary missions/tasks through existing services. Preserve the existing goal schedule's UTC behavior; new local-time schedules specify IANA timezone, daylight-saving behavior, missed-run catch-up, overlap and maximum backlog. Default new routines skip overlapping occurrences and cap catch-up until explicitly configured otherwise.

Pause prevents new dispatch/materialization as specified; in-flight work is shown. Revoke owner/membership/grant or archive scope before dispatch: fail closed and record a useful reason. External event payloads are untrusted input, authenticated/deduplicated and size-bounded, never executable instructions or approval.

## C9 — Access, operations and evidence

Use the existing explicit route registry, roles and session policies. New resources receive cross-workspace/project/private visibility tests and PostgreSQL role tests when workers touch them. Schema migration includes empty-install, populated-upgrade and pending/unknown-work cases. Migration file numbers are allocated only after rebasing against the current head; never reserve the same next integer across parallel agents.

Operational evidence identifies source commit, image digest, schema revision, runtime configuration identity, environment class, test fixture IDs and redaction. Counters distinguish queued, running, waiting, failed and unresolved outcomes. Keep tenant/run identifiers out of unbounded metric labels. Detailed traces remain access-controlled and payload logging is opt-in.

Check verdicts: `PASS` means the expected cases executed and passed; `FAIL` means observed failure; `PARTIAL` means only a subset executed; `BLOCKED` means a required prerequisite is missing; `NOT_RUN` means unexecuted. A report containing required `BLOCKED`, `NOT_RUN` or skipped checks cannot pass the release gate. A fixture verifies controlled behavior, not live provider/IdP compatibility.

## Contract checkpoint output

The [FND-02 contract map](CONTRACT_MAP.md) records existing endpoint/model, proposed additive fields or endpoint, authorizer, mutation/version boundary, migration need, compatibility checks and owning task. Cards follow that checkpoint rather than independently designing competing APIs. A new unsupported family or schema change must update its specific mapping and declared ownership before its consumer lands; it does not require repeatedly reopening unrelated settled contracts. No checkpoint may weaken C1–C9 or the accepted native-first decision without a recorded higher-level review.

### Typed Task dependency evidence (partial M2 implementation, 2026-12-03)

An approved plan may explicitly declare `dependency_evidence` for a dependency edge. The accepted vocabulary is `advisory`, `reviewed_document`, and `functional_qa`. Missing declarations preserve the legacy advisory contract; declared typed requirements never fall back to advisory or static checks. Revalidate contract/plan binding, workspace/project/mission identity, current artifact provenance, review and actor authorization when resolving typed prerequisites. Current functional-QA evidence must match live generation and its immutable persisted trusted receipt, not merely a cached PASS. A restricted worker without actor authority cannot use these typed edges to dispatch automatically. A dependency proof is not a release grant or a task-completion verdict. The reviewed automatic-wave authority contract remains to be implemented under DEL-04.
