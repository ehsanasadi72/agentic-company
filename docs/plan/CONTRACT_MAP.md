# Additive contract checkpoint

## Status and source

This is the FND-02 implementation contract, grounded in application source `0979e820eb7c64723a76a2dd3a3608054b3e7c1b` and the FND-04 inventory committed as `e1bf7a52e3dbc279bac247b90902c5e135f766d0`. The FND-04 receipt head is `b481a9a01009bf0ab024a411e710b06cdd7ccc90`. These foundation commits change documentation, not the native runtime. [ACTION_PATHS](ACTION_PATHS.md) gives the existing route/worker/budget trace; [CONTRACTS](CONTRACTS.md) gives the invariants.

**All additions named below are implementation targets, not APIs or tables already deployed.** A consumer may use an addition only after its owning card lands. Until then it uses the supported existing response or shows that the capability is unavailable. FND-02 creates no product schema, endpoint, model call, runtime adapter or permission grant.

Paths below are repository-relative; unqualified Python modules are under `apps/api/agentic_company/`, tests under `apps/api/tests/`. Route notation `W`, `M`, `T`, `C` and `R` is defined in ACTION_PATHS. Request/response names below are proposed public types unless explicitly marked existing.

## Contract ownership and reuse

| Contract | Existing authoritative source | Frozen additive boundary | Owning implementation |
| --- | --- | --- | --- |
| C1 identity/scope/version | `security.py`, `authorized_routes.py`, scoped foreign keys in `db.py`, `project_scope.py`, private conversation/artifact checks | Reuse workspace IDs, private owner, existing Project bindings and each operation's exact version/hash/request identity. No generic client-controlled scope resolver or replacement identity store. | Every resource card; API-01/03, RUN/DEL, ORG and AUTO enforce their own scoped additions. |
| C2 state dimensions | `task_work_status.py`, `task_qa_flow.py`, `model_runs.py`, `apps/web/src/taskStatus.ts`, `workBoard.ts`, `missionStatus.ts` | Keep stored enums and old response meanings. Any summary is a named projection with an exhaustive mapping and explicit unknown state. | API-02, RUN-01, DEL-01, UX consumers. |
| C3 run/events | `ModelRunRow`, `ModelRunCallRow`, `ModelRunStateEventRow`; `run_inspection.py`, `run_events.py`, `model_run_calls.py`, `MissionTaskEventRow` | Add a versioned read envelope to existing run inspection first; retain original fields and event cursor. A normalized event does not become an execution queue. | RUN-01 first; DEL-04 owns bounded mission scheduling, RUN-05/06 own explicit stop/continuation boundaries. |
| C4 outputs/review | `ManagedArtifactRow`, `MissionTaskWorkReportRow`, patch/execution/QA evidence, `research_briefs.py`, existing effect-specific review routes | Typed legacy output references first; real immutable document grouping/revisions next; exact human document review separately. | DEL-01 projection, DEL-02 document persistence, API-03 review, DEL-05 reviewed delegation returns, UX-15/16 presentation. |
| C5 readiness | `chat_admission.admission_for_agent`, conversation readiness/start, `mission_plan_model.quote_plan`, task/Project predicates | One redacted read projection for a finite action/scope. It performs no reservation, provider/network request, mutation or approval. | API-01; UX-09/Home, ManualTasks, AssistantFlow, ConversationReadiness and AgentConfiguration consume it. |
| C6 native policy/tools/effects | `ToolGrantRow`, `ToolInvocationRow`, `tool_registry.py`, `tool_invocation.py`, `external_operations.py`, `external_operation_worker.py` | Bounded policy composes existing authority; versioned tool schemas and exact effect receipts remain authoritative. No default external runtime or universal shell. | RUN-02 policy, RUN-03/04 loop/results, TOOL cards and later CAP cards. |
| C7 context/memory/skills | `context_preview.py`, `run_references.py`, `runtime_prompt_skills.py`, knowledge/memory revision models | Manifest derived from exact existing pins; summaries are bounded derived context, never a new source of permission or truth. | CTX cards, KNW cards, runtime integration. |
| C8 routines | `GoalScheduleRow`, `GoalCheckInRow`, `goal_schedules.py`, `goal_schedule_worker.py` | New routine versions and occurrence identities materialize existing work; current UTC goal cadence remains unchanged. | AUTO-01..06 in P4. |
| C9 access/ops/evidence | Explicit route registry, security/session/audit models, `db_role_policy.py`, migration tree, existing test/evaluation scripts | Every new route/model has a named role/scope/migration owner; evidence separates executed checks from skipped/unavailable checks and source inspection. | QA/OPS/REL, FND-03 evidence schema; all mutation owners. |

## ORG-04 / ORG-05 invitation identity and lifecycle

A Workspace invitation is an OIDC issuer+subject binding using the existing SHA-256 principal identity, one reviewed Workspace role, creator identity, request UUID, creation/expiry and terminal acceptance/revocation timestamps. Email is not an identity proof. The server generates a 256-bit random token, persists only its SHA-256 digest, and returns a one-time share link with the secret in a fragment, never a request URL or audit field. The initial creation response is the only recoverable link; a repeated request UUID or pending target conflicts without generating a second token. An administrator may revoke and explicitly create a new invitation. No external message is sent. Migration 0105 creates the API-only invitation table; workers must not read or write it.

Workspace invitation list/create/revoke routes require current Workspace admin authority or current configured platform administrator. Redemption uses a narrowly allowlisted authenticated `POST /api/auth/workspace-invitations/accept` with invitation ID and secret in the body and normal CSRF/rate-limit enforcement. It requires the exact authenticated target and current issuer authority. Membership updates, invitation acceptance/revocation and archival share the Workspace transaction lock (SQLite writer serialization). Direct membership changes supersede pending target invitations; administrator demotion/revocation invalidates that creator's pending invitations. Accept consumes the exact unexpired, unrevoked token and inserts the member and sanitized audit event in one transaction. An existing grant is never overwritten by invitation acceptance. No token, hash or share link appears in list/audit responses. A platform administrator retains their separately configured platform authority. Local mode keeps its direct operator behavior and does not redeem invitations.

The existing human-access administration UI provides explicit creation/copy/revocation, expiry and terminal states. The fragment landing removes the secret from the URL and keeps it only in tab memory; sign-in occurs in a separate tab and the user explicitly refreshes identity and accepts. Network-unknown writes require checking saved state before a new request. ORG-05 wider UX dependencies and acceptance remain pending.

## C1 and C2 compatibility rules

1. Retain the current public request fields and response fields. New optional response members are additive. Do not reinterpret `reviewed`, `completed`, `unknown`, `advisory_only`, reservation settlement, QA verdict or effect verification as another dimension's success.
2. Resolve a requested object by workspace plus its actual parent/owner relation. A supplied pair of valid UUIDs does not establish a relationship. Existing non-disclosure remains: inaccessible private/foreign targets return the same not-found behavior as the existing resource route.
3. Use current action roles: `edit` is editor/admin; `review` is reviewer/admin. A read endpoint may explain that a requested action is denied, but does not confer that action's authority. Local mode uses its existing operator identity; it is not an excuse to omit secured-mode tests.
4. Existing mutation contracts keep their current concurrency tokens: model run `version`, task `version`, execution `control_version`, plan/content SHA-256, QA generation/receipt, and exact confirmation fields. New mutations use the appropriate explicit expected version/hash. No arbitrary new expected version is added to legacy create routes.
5. Same scoped request identity plus the same canonical payload returns the original recorded result; changed content conflicts. Reauthorization is still required on replay. A stale record must not become a fresh provider/effect attempt through an idempotency wrapper.
6. Preserve `assistant_intake.context_project_id` from the Codex/recovery feature as background context. It remains distinct from `ProjectConversationRow`, Project executor membership, knowledge grants and Project budget scope. New readiness/run views may show execution Project only from actual canonical bindings.

For new endpoints, invalid syntax/action-scope shape uses 422 with a stable safe code; inaccessible resources preserve 404; known permission denial uses the route's established 403 behavior or a redacted denied readiness view after resource visibility validation; stale version/hash/request conflict uses 409. Do not change old string `detail` errors into a new global format as part of these cards. New structured errors use `detail: {code: <stable uppercase code>}` and no private data.

## C3: first run projection

### Route and field decision

RUN-01 retains `GET R/run` and `GET R/run/events`. Add `native` to the inspection response and `native_items` to the event page; leave all existing top-level fields, `items`, integer `after`, `next_cursor` and `history_complete` intact. There is no new workspace-wide run list, generic run mutation or event broker in RUN-01. `apps/web/src/api.ts` consumers treat these additive members as optional during rollout.

The first emitted run family is `run_kind: "model"`. Mission planning and advisory model calls keep their existing underlying `ModelRunRow`; association with work does not make the original private run endpoint workspace-readable. Other families use explicitly implemented adapters later; an unimplemented adapter yields no envelope/control, not a fabricated success record.

| `NativeRunView` member | Source and meaning |
| --- | --- |
| `schema_version` | Integer `1`; consumers decline unknown versions safely. |
| `workspace_id`, `run_kind`, `run_id`, `run_version` | Existing scoped `ModelRunRow` identity and integer version; no duplicate run identity. |
| `scope` | Exact conversation/turn and optional canonical Project/work IDs after authorization; absent optional relationships are omitted. |
| `state`, `reason` | Stored model state and allowlisted safe reason. Model completion is not task completion. |
| `observed_at` | UTC server observation time, not invented event time or provider completion time. |
| `supported_controls` | `cancel` only when existing `can_stop_model_run` and current role/owner checks permit it; otherwise empty. No pause/resume/retry inferred from state text. |
| `input_refs` | Safe references to existing context hash, capacity/price revision IDs, prompt-skill pins and attachment/reference manifest hashes. No prompt text, credentials, connection endpoint or private source excerpts. |
| `output_refs` | C4 typed references to actual authorized output/evidence, or empty. Ordinary chat text stays in its current turn response unless a supported typed output exists. No simulated document. |
| `cost_ref` | Existing run/reservation identity and state; amounts retain existing currency/declared-rate semantics. No provider-invoice assertion. |

`native_items` maps each returned `ModelRunStateEventRow` one-to-one: `event_id="model_state:<existing integer id>"`, `cursor=<same integer id>`, `occurred_at=<created_at>`, `run_kind="model"`, existing run ID/version/scope, `kind="run_state"`, state and safe reason. Repeated reads return the same IDs. A recorded model call has a separate stable reference `model_call:<run_id>:<sequence>` and its actual receipt state; do not pretend its sequence is a work-task event sequence.

Task event adapters reuse `MissionTaskEventRow.id` and `version`; execution adapters use `MissionExecutionRow.id` and `control_version`; functional QA adapters use `TaskQAJobRow.job_id`, `version` and exact generation/receipt. These identities are frozen for later adapters. Do not merge unrelated families under a fake total-order timestamp cursor. Old events missing optional links remain readable with those links absent; `history_complete=false` remains meaningful. A future pruned cursor requires an explicit resnapshot response, not silent history loss.

`POST R/run/cancel` remains the current mutation owner. New RUN-06 controls require a separate named operation, expected concrete-family version and request identity, current authority and a tested safe boundary. Unknown provider/effect outcome cannot be resumed as an unsent operation.

**Storage:** RUN-01 has no new table/migration and does not rewrite existing event rows. Its source is current durable state. Scope/event compatibility tests are mandatory; live model execution is not required to prove this read mapping.

### Implemented model inspection slice

RUN-01 adds the version-1 envelope in `native_run_projection.py` to the existing owner-private inspection and event routes. `call_refs` preserves each actual provider call receipt and adds its stable `model_call:<run_id>:<sequence>` reference. The envelope does not change the older `model_calls` field. Both reads use `Cache-Control: no-store`.

Input references contain validated hashes, scoped capacity/price IDs and metadata for existing same-workspace Skill revisions; no model configuration, prompt instructions or source excerpts are copied. A canonical Project run binding is included only while its conversation, membership and recorded executor version still match. Assistant background context is not promoted to a run binding. Controls consult the existing cancellation predicate and current route role; the actual cancellation endpoint still decides whether a stop is possible.

The first slice keeps `output_refs` empty. DEL-01 owns typed delivery adapters, and later task/execution/QA adapters retain the identities above. Missing legacy history stays empty/incomplete. Unknown provider outcomes and reconciled reservations retain their actual state; no task completion, document revision or successful business result is inferred.

Regression coverage in `test_native_run_projection.py` exercises actual admission/claim/unknown transitions, stable cursor paging, legacy responses, owner/workspace/Project revocation, role/send-fence controls, safe input/reason projection and read-only SQL. Existing inspection, event, Skill, Project and unknown-closure tests cover compatibility. Exact executed results are recorded in `progress.json`; fixture results do not establish a live provider run.

## C4: outputs and document revisions

### DEL-01: read existing outputs without inventing revision history

Add `GET W/deliveries` with route policy `read`. Optional filters are `mission_id`, `task_id` and `conversation_id`; validate every supplied relation and authorize before projection. A private conversation filter remains owner-private. Use bounded `limit` (default 25, maximum 100) and an opaque versioned keyset cursor bound to actor, workspace and complete filter scope. A cursor for another filter/scope is invalid. No write, provider call or inference is allowed in the collection.

The initial `WorkOutputRef` carries `schema_version=1`, a stable namespaced `output_ref`, existing `source_kind`/source ID, authorized work links, title, actual content or receipt hash with `hash_basis`, media type and byte length when known, producer reference when known, availability, supported preview/download/detail route keys and exact scoped review facts. Hash/size/media values are nullable when the legacy record does not store them. `delivery_id` and `revision` are nullable for legacy records. Supported legacy kinds are `task_report`, `code_proposal`, `applied_edit`, `static_qa`, `functional_qa`, and `research_brief`. Preserve the original viewers/routes and review meanings.

A receipt hash is labelled `evidence_receipt`, not `artifact_bytes`. A live export does not acquire a persisted revision merely by receiving a collection entry. For `research_brief`, the collection references the actual eligible settled turn and its existing export route; it does not assemble Markdown or invent an export hash. That route still performs current citation validation and returns the generated export/hash when explicitly opened. An inaccessible linked source yields a safe unavailable link or omission according to its parent visibility; it must not leak the source title/text. Do not return every historical Assistant message as a delivery. A general workspace list cannot reveal another person's private answer, including its presence/count/title. DEL-01 introduces no database tables and does not regenerate outputs during collection reads.

Implementation: `work_outputs.py` registers the read-only collection and uses a versioned, actor/Workspace/filter-bound `after` keyset cursor. It projects six existing record families, preserving stable namespaced references, nullable legacy document revisions, verified managed bytes, exact execution/QA receipt bindings and effect-specific review facts. The cursor orders by creation time, source kind and source ID; a bounded scan may omit a record invalidated during selection without implying end of collection. Research eligibility shares the existing export authorization in `research_briefs.py`, and the same eligible output reference is attached to the existing native Run projection. Unavailable output content never supplies an artifact download, source title or success verdict. Existing content/export routes remain the reauthorization boundary. No migration, automatic document creation, publication or provider call is added. The added source ownership for the research and native Run adapters is recorded in the DEL-01 card; DEL-02 owns persisted document revisions.

### DEL-02: actual document storage

Add genuine document persistence for bounded UTF-8 text/Markdown, reusing `ManagedArtifactRow` bytes and `verified_content`. The proposed models/tables are:

| Proposed model/table | Required identity and constraints |
| --- | --- |
| `DocumentDeliveryRow` / `document_deliveries` | UUID ID, workspace, human owner, title, optional validated Project/mission/task/conversation links, `current_revision` and optimistic integer `version`. Scoped composite keys/FKs; no client-supplied cross-scope producer link. |
| `DocumentRevisionRow` / `document_revisions` | Unique `(workspace_id, delivery_id, revision)` with positive revision number; exact artifact ID/SHA-256/byte length/media type, purpose, actual producer run/turn, input/context/source reference manifest hash, creation time, explicit visibility, request identity and canonical payload hash. Content, provenance and purpose never update in place. |

First revision is 1. Subsequent revisions lock/CAS the delivery head and increment both revision and head version. The first producer emits at most one Markdown revision per actual model run, enforced by unique `(workspace_id, producer_run_id)` in the revision table. Its human owner is resolved through the authorized producing conversation, never supplied by generated text. New content revision requires a new admitted producing run. Idempotency binds the producer/request identity to content, provenance, purpose and explicit visibility: repeated finalization with identical payload reuses the saved revision; changed payload under that identity conflicts. The byte artifact and revision metadata commit as one logical finalization; an interrupted finalization reconciles the recorded artifact/hash rather than forging a duplicate revision. Unknown provider outcome never creates a completed document.

New detail routes: `GET W/deliveries/{delivery_id}` and `GET W/deliveries/{delivery_id}/revisions/{revision}` with `read` policy plus resource visibility. The collection adds `source_kind="document_revision"` only for actual persisted revisions. Byte downloads keep the existing managed-artifact route after the same effective access check; previews use existing safe Markdown rendering. Active HTML, executable embeds and arbitrary filesystem paths are unsupported. New document writes originate only from the bounded native producer in this slice, not an unrestricted public upload-to-complete endpoint.

The existing `research_briefs.research_brief` is reusable generation/validation logic for a settled cited answer. Persisting a draft must still verify its producing response, exact selected references and current source policy. Existing on-demand Markdown export keeps its route and behavior.

### Visibility decision

The default produced revision is **private to its human owner**. A workspace-visible revision requires explicit output visibility in the admitted work request/policy and current eligibility of every included source for that visibility; merely attaching a Project/mission does not share content. Where that explicit contract is not yet implemented, only private output is supported. Preserve the existing grant-versus-selected-reference and Project knowledge restrictions.

DEL-02 adds a document-backed artifact authorization hook in `managed_artifacts.py` and the existing direct-content route. That hook resolves actual document provenance and rechecks the producing source/Project policy before returning bytes. Existing `visible_artifact` owner/workspace checks alone are insufficient for document-backed bytes. Ordinary uploaded artifacts retain their current semantics. A revoked-source direct-content regression must prove that a saved artifact ID cannot bypass document/source access.

Revision metadata and backing artifact must have compatible visibility. Private historical revisions stay private even if a later revision was explicitly workspace-visible. Both the delivery route and direct artifact content route reauthorize. Initial document support does not invent a Project-only visibility mode on top of workspace-visible bytes. A later sharing mutation must bind an exact revision/hash and update or create the underlying authorized byte reference consistently; it cannot be smuggled into a read or a Project-link operation.

### API-03: exact review

Add `POST W/deliveries/{delivery_id}/revisions/{revision}/review` with route policy `review`; authenticated human/local operator identity and visible exact document required. Add `DocumentReviewRow` / `document_reviews` as append-only history with unique `(workspace_id, delivery_id, revision)` for the first slice: one final decision per revision. A requested change is addressed by a new content revision, not by overwriting the old decision.

The new request is `{request_id, expected_delivery_version, expected_review_version, content_sha256, decision, feedback}`. `decision` is `accepted` or `changes_required`; `feedback` is bounded and nonempty for changes required. `expected_review_version` is 0 for an undecided revision; the recorded decision version is 1. The row binds actor, exact revision/hash, purpose, canonical request hash and timestamp. Same request/payload replays after reauthorization; changed payload conflicts.

Under one transaction, lock the delivery head, recheck current authority/output/source availability, exact artifact bytes/hash, current revision and expected versions, then append the decision. For the first slice, reviewing a no-longer-current revision conflicts with 409 and requires refresh; it never approves a newer revision. Existing decisions on old revisions remain historic facts. A duplicate review with another request ID conflicts once a decision exists. Human acceptance approves only that revision for its recorded purpose; it cannot authorize publication, spend, execution, QA or release.

Document rework references the exact changes-required review/revision and creates a new native attempt/revision under the current admission contract. It does not erase the original review. DEL-05 extends the existing delegation return with an exact reviewed document reference and revalidates child/task/output/source scope before parent continuation. Existing plan/advisory/code/QA review endpoints are unchanged.

**Migrations:** DEL-02 owns the grouping/revision migration and necessary worker/API grants; API-03 owns the review migration. Allocate migration identifiers only on the then-current head. Both require real PostgreSQL upgrade/scope/concurrency/role gates. DEL-01 needs only additive reads, explicit route registration and unit/scope checks.

## C5: action-readiness implementation contract

### Route, scope and purity

Add `GET W/action-readiness` with route policy `read` and `Cache-Control: no-store`. The `action` query is one of `save_task`, `assistant_reply`, `plan_mission`, `consult_specialist`, `execute_task`, `review_delivery`. Optional scope inputs are validated UUIDs `agent_id`, `conversation_id`, `turn_id`, `mission_id`, `task_id`, `tool_grant_id`, `delivery_id`, plus positive integer `revision` and finite `execution_kind`. Reject unknown query keys and invalid combinations rather than ignoring them. A turn requires its conversation; task requires its mission in the initial mission-task execution projection.

No `project_id` override is accepted. Derive execution Project from the actual authorized conversation/mission/task binding. No request/prompt text, output bytes, arbitrary tool arguments or destination URL belongs in this summary query. It must not flush/commit rows, reserve money, invoke providers/tools, refresh a remote catalog, create a conversation, increment an attempt or issue an approval. Checks may call pure existing services or a narrowly extracted shared read predicate; do not call HTTP handlers or duplicate their policy with guessed defaults.

| Action | Accepted initial scope | Current reuse and summary boundary |
| --- | --- | --- |
| `save_task` | Workspace only | Edit authority and workspace lifecycle. Ready without a configured model. Field validation still belongs to manual task creation. Reject unrelated IDs. |
| `assistant_reply` | No IDs for Home setup; agent-only for agent setup; or exact conversation with optional turn/tool grant | Use `assistant_intake.routed_agent` for the Home configured/default selection, actual conversation agent otherwise, and existing owner/Project/grant/admission predicates. No client agent override on an existing conversation. Missing saved conversation/turn is `unknown` request scope, while known setup blockers remain `blocked`. Exact context/image/reference quote is still the existing readiness/start path. |
| `plan_mission` | Required mission, optional selected agent | Current mission eligibility, previous managed outcome/attempt bounds, actual Project executor scope and `quote_plan`. Missing agent is a selection blocker. Summary omits the exact quote; the user follows the existing plan readiness route before dispatch. It never routes to legacy no-confirmation planning as a fallback. |
| `consult_specialist` | Required mission/task, optional target agent | Exact current plan/task, accountable owner, eligible distinct specialist, latest consultation, unknown-result/attempt/dependency limits, current applicable Project authority and target agent admission. Missing specialist is a selection blocker. Required purpose/result and exact task version are still validated by the mutation. |
| `execute_task` | Required mission/task and `execution_kind` of `advisory`, `code`, or `functional_qa` | Inspect only that existing family. Advisory reuses task/dependency/capability predicates; code requires the actual develop/patch/worktree path; functional QA uses its operator gate and trusted artifact generation. If required payload, specialist policy, worktree or trusted preflight cannot be established from the scoped read, return `unknown` with the concrete existing detail/preflight route. `ready_to_start` alone is not execution readiness. |
| `review_delivery` | Optional delivery/revision pair reserved for actual C4 records | Before DEL-02/API-03 integration, return supported=false with `CAPABILITY_NOT_IMPLEMENTED`, no imagined storage lookup or successful review path. After integration, require exact visible current revision and review role; use the document review predicate. It never substitutes task/QA approval. |

An initial explicitly unsupported scope/family is represented as unsupported, not silently redirected to another action. Missing data necessary to determine a supported action is unknown, not ready. An existing family whose deeper preflight is required remains supported with unknown readiness; the UI preserves the existing detailed action flow.

### Response

`ActionReadinessView` has these required members:

- `schema_version: 1`, `action`, complete authorized `scope` and optional applicable `execution_kind`.
- `supported: boolean`.
- `authorization: "allowed" | "denied" | "unknown"`; unknown is reserved for an unimplemented capability or unresolved required scope. Known denied authority is not reported as a configuration problem.
- `readiness: "ready" | "blocked" | "unknown"`.
- `observed_at` and `stale_after` as UTC timestamps; use a 30-second freshness hint. It is not a permission/cache lease.
- `checks`: ordered bounded array of `{code, status, label_key, remediation?}`. Status is `passed`, `blocked`, `unknown` or `not_required`. Codes/label keys and remediation kinds come from finite server-owned maps. Do not emit exception text.
- `preflight_kind`: `null`, `conversation`, `mission_plan`, `task_consultation`, `task_dispatch`, `task_development`, `task_functional_qa`, or `document_review`.

Known denial yields readiness blocked and no configuration/budget detail. Unsupported capability yields readiness unknown; authorization may be unknown. Otherwise any relevant blocked check wins; absent blockers, an unresolved necessary check yields unknown; ready requires every necessary check passed/not-required. The result is a prerequisite snapshot, never authorization or a reservation.

Initial safe reason families include `ACTION_NOT_ALLOWED`, `WORKSPACE_INACTIVE`, `REQUEST_SCOPE_REQUIRED`, `AGENT_REQUIRED`, `AGENT_UNAVAILABLE`, `MODEL_SETUP_REQUIRED`, `CAPACITY_NOT_CONFIGURED`, `PRICE_NOT_CONFIGURED`, `BUDGET_NOT_CONFIGURED`, `BUDGET_EXCEEDED`, `PROJECT_EXECUTION_UNAVAILABLE`, `PLAN_REVIEW_REQUIRED`, `TASK_DEPENDENCIES_PENDING`, `ATTEMPTS_EXHAUSTED`, `OUTCOME_UNKNOWN`, `EXACT_PREFLIGHT_REQUIRED`, and `CAPABILITY_NOT_IMPLEMENTED`. Map existing internal errors explicitly; unknown/internal errors yield a safe unavailable check, not a fabricated ready result. Non-admin responses expose neither amounts/balances, provider endpoints/credentials, private references nor raw configuration errors.

A remediation is `ask_admin`, `open_route`, `refresh`, or `select_agent`. `open_route` uses an allowlisted internal route key plus already-authorized IDs, not an arbitrary URL. A caller denied the action does not receive an administrator-only deep link masquerading as an available remedy.

The client keys results by actor/action/full scope and discards late results after switching scope. All starts/approvals still call their current exact endpoint and reauthorize at mutation/dispatch. The test must change a grant/model/scope after a ready read and show that the real operation rejects it. A no-model workspace must still save a manual task. No readiness test may require a live provider.

**Storage:** API-01 has no migration. Existing services remain the authority. If a necessary predicate is nested in an HTTP registration function, extract only that pure predicate with compatibility coverage and declare the exact extra write path/lock before editing it. Do not turn API-01 into a new universal dispatcher.

## C6-C8 extension boundaries

### Native work policy and tools

TOOL-01, RUN-02 and RUN-03 connect the opt-in private conversation read envelope through existing native readiness, start, admission, worker and receipt paths. Readiness accepts repeated `tool_grant_ids` (one to three distinct approved grants) and an exact saved `turn_id`; the legacy single-grant request remains mutually exclusive and backward compatible. Only the conversation owner with current execution authority may quote a bundle. The response includes capability and quote SHA-256 digests, approved grant identities, versions, expiry and remaining calls. Start repeats grant IDs, both expected digests, the exact context hash, reviewed model price/capacity revisions, output limit and reservation in the existing budget currency. Changed scope, configuration, price, capacity, skill pins or limits require a fresh quote; exact replay does not reserve twice. Bundles cannot combine selected references, images or automatic Assistant follow-up.

The immutable versioned capability manifest pins workspace, agent, conversation, actor, optional Project executor revision, Knowledge policy revision, each grant/tool version and scope digest, expiry and calls. Knowledge bundles require finite source scope. Admission locks grants in deterministic order. No model-supplied grant or write is permitted. The native policy pins the Run and turn, quote, context/configuration/skill digests, price/capacity identities, token limits, reservation and currency, one concurrent call, zero delegation, a finite wall-time limit, expiry and at most four model calls including the final answer. The existing reservation remains the spending authority.

Migration 0104 adds nullable policy JSON and digest together; old rows remain null. The worker may read but not update these fields. The first deterministic grant remains the legacy accounting marker only; the resolver independently maps every offered function to its approved grant. Stop old workers before applying the migration and deploy the matching API and worker together. Downgrade refuses to discard recorded policies.

Sequential dispatch presents only eligible schemas, resolves one proposed function server-side, requires a durable provider response before a new tool step, and uses existing accounting and immutable receipt paths. Every continuation revalidates owner, membership, Project, context, model, skills, grant pins, expiry and limits. Exact receipt replay does not consume another grant call; unknown provider outcomes are not retried. The conversation UI supports a primary grant and up to two additional distinct grants with explicit confirmation of the reviewed quote. This is the private native read slice, not universal mission/delegation authority. Required acceptance gates remain unexecuted.

TOOL cards extend `ToolSpec`, exact `ToolGrantRow` versions and `ToolInvocationRow` receipts. MCP discovery remains discovery until a pinned-schema invocation card lands. Keep draft/effect proposal, exact approval, committed send marker and bounded reconciliation separate. A model-generated tool name, conversation instruction or work discussion cannot approve a protected effect. Code manifests and live-browser/export capabilities remain later CAP work with explicit source/target/egress/credential bounds.

### Context and learning

CTX-01 derives `ContextManifestView` from existing `context_sha256`, selected-reference claims/preview hash, image manifest, prompt-skill pins and actual Project/agent policy. Each item has kind, scoped object ID, exact revision/hash, purpose, included bounds and safe availability; text expansion reauthorizes. Current selected-reference bounds in `context_preview.py` remain in force unless an owning card deliberately changes them with capacity tests. The first CTX-01 implementation adds an optional `context_manifest` to the existing reference preview and private Run inspection responses without changing preview hashes, context selection, routes, admission or provider dispatch. Preview manifests describe only successfully authorized selected references. Run manifests reconstruct the pinned initial conversation history, reference excerpts, current activated Skill revisions and current-message images using existing authority and integrity checks. An inaccessible or changed group emits a sanitized exclusion, not its historical IDs, hashes or content. The text-message digest uses the same transcript, selected-reference framing and Skill composition as the worker; image bytes are verified separately, and the digest is explicitly text-only. Current Knowledge policy revision and declared per-call token bounds are labeled as such. Later tool-call context and mission/task families require further integration; this first-call projection is not a universal per-call recorder or proof of a send. No schema migration or new permission is introduced.

Compaction records the source range/hash and bounded derived summary under a distinct type; it must not overwrite original messages/citations, promote untrusted source instructions or erase an unresolved turn. Memory uses existing `MemoryRecordRow`/`MemoryRevisionRow` lifecycle; skills use `SkillRevisionRow`/`ActiveSkillRow` and evaluated activation. New evaluations pin actual model/skill/scenario identity and report skips explicitly. Syntactic validity never becomes a behavioral quality claim.

### Routines and occurrences

AUTO-01 proposes `RoutineRow` and immutable `RoutineVersionRow`; AUTO-02 proposes `RoutineOccurrenceRow` with unique `(workspace_id, routine_id, routine_version, occurrence_key)`, actual task/mission link, owner/policy identity and materialization state. New CRUD is workspace-scoped edit authority plus accountable owner/admin checks; reads are read authority plus resource scope. Route names and request fields for the P4 routine builder are finalized in that card before its consumer, not guessed by earlier UI work.

Occurrence creation reuses current ordinary work creation/authorization services. Existing `GoalScheduleRow`/`GoalCheckInRow` UTC cadence and unique scheduled slot are not migrated to another schedule meaning. New local-calendar routines explicitly pin IANA timezone, daylight-saving behavior, missed-run/catch-up limit and overlap policy. Duplicate scheduler/event delivery cannot create a second occurrence. New trigger authentication, payload bounds and deduplication are owned by AUTO-03; triggering does not approve provider spend or protected effects. These optional P4 additions do not block the earlier native document journey.

## Migration, route and evidence ownership

| Card/boundary | Schema / registration requirement | Compatibility evidence |
| --- | --- | --- |
| API-01 | New module/read route in `main.py` and explicit `read` registry entry; no migration | Existing manual save, exact reply/plan admission, role redaction, invalid/foreign scope, zero-write/provider-call tests. |
| RUN-01 | Additive optional members on current read routes; no migration | Old response consumers, stable event IDs/cursors, private ownership, legacy absent links and unknown cost/state. |
| DEL-01 | Read collection plus explicit `read` entry; no new output storage | Existing report/patch/QA/download visibility and nullable legacy revision identity. |
| DEL-02 | New delivery/revision models and allocated migration; `db_role_policy.py` grants only to actual API/producer workers; read route registration and document-backed direct-content authorization hook | Empty/populated upgrade, duplicate/concurrent finalization, immutable revisions, private direct download, revoked source, invalid text, unknown provider and worker role denial. |
| API-03 | Append-only review model/migration, exact `review` route and grants | Current versus stale revision, same-key replay/changed-payload conflict, racing review/revision, revoked reviewer/source and no unrelated effect approval. |
| RUN-02 or later persisted policy | Declare schema/grant paths and `postgres` gate before mutation if persistence is added | Legacy/pending/unknown runs retain behavior and reservations; no new authority from policy text. |
| AUTO/ORG/CTX persistence | Each owning card allocates its schema change on the then-current migration tip | Scoped FKs, role grants, pending work/upgrade and explicit lifecycle semantics. |
| QA-01 / FND-03 | Shared actual-outcome collection, versioned evidence packet and plan validation; no product state | Executed/pass/fail/skip distinctions, all-skipped rejection, exact source/check identity and deterministic valid/invalid packets. |

The current audited schema tip is `browser_session_inventory` with parent `security_audit_history`. It is provenance, not a reserved next migration name. Before any schema edit, inspect the current Alembic heads and rebase; allocate one migration per coherent change and hold the shared schema lock. A public route must be explicitly registered in `authorized_routes.py`, with resource authorization and its real worker grant tests where applicable.

## Checkpoint acceptance mapping

| FND-02 criterion | Concrete review check |
| --- | --- |
| Dependent cards have executable reuse/addition decisions | C3/C4/C5 route/type/predicate/storage tables identify the current service, proposed addition and owning card; implementation cards declare needed file/schema locks. |
| No proposed API/table represented as implemented | Status banner and per-card sections separate existing routes/models from new names; unsupported readiness is explicit. |
| Migration/permission compatibility is explicit | Migration/route table; scoped FK and underlying byte visibility requirements; legacy fields/queues/unknown reservations unchanged. |
| Feature delta is retained | C1 rule preserves background `context_project_id` without elevating it into execution authority. |
| No duplicate permission/budget source | C5 purity, C6 derived policy and current action inventory; native ledger and concrete action authorizers remain authoritative. |
| No silent enum/route/consumer break | C2 preserved states, optional C3 additions, typed legacy C4 refs, explicit rollout rule and role registry ownership. |

FND-02 evidence is a reviewed source/design mapping plus focused plan/docs checks. It does not require live inference, a browser or PostgreSQL to establish these proposed contracts, and it does not count those future implementation gates as executed.

## API-02 first bounded Work summary slice

The existing authorized Work inbox GET accepts optional `include_summary=true` on its first page only; combining it with `after` returns 422. Its original response is unchanged unless the flag is requested. The additive `summary` has schema version 1, the exact workspace/filter scope, observation time, scan limit, scanned/matched counts, `complete`, nullable `total`, Work board counts, raw business and current QA state counts, recorded advisory/manual outcomes and scoped assigned-profile task counts. It excludes private model runs and explicitly reports that their separate authorized projection is unavailable. It never uses worker heartbeat or an enabled profile as proof of execution. Counts use the same filtered candidate rows, readiness and attention predicates as the first page and are bounded at 200; incomplete scans do not supply a total. PostgreSQL uses REPEATABLE READ and SQLite begins an explicit read transaction for this optional combined view. Subsequent pages preserve the existing cursor contract. No reservation, grant or dispatch is introduced. The API-02 implementation now includes the owner-private run projection and shared consumers on Work, Home and Team. Work requests the selected filter scope; Home requests the unfiltered visible-work snapshot; Team requests only Agent-owned tasks and displays per-profile counts separately from runs in conversations owned by the current principal. A bounded scan never presents an incomplete result as a workspace total, and unavailable private run data is not rendered as zero. The remaining work is execution/review of the API-unit, API-scope and PostgreSQL snapshot evidence on the exact candidate; these gates are intentionally not claimed by this source update. Tests are in `apps/api/tests/test_workspace_work_summary.py`.
