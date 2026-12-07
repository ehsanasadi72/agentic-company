# M2 implementation status

M2 is Verified Execution. Initial integration base: `1ee1194181ef7b1a746984bc27c7c46070a55eca`. The implementation owner is extending the entire M2 milestone in dependency order. This document tracks production-code scope separately from Codex-owned acceptance evidence.

| Card | Implementation checkpoint | Remaining work |
| --- | --- | --- |
| RUN-01 | Previously accepted native Run projection | Keep existing evidence and compatibility |
| TOOL-01 | Resolver integrated with durable admission and receipt fences at `19b9a6942eed0ac33cd360c0c97f1c87fa8baf37` | Acceptance evidence |
| RUN-02 | Exact quote and immutable persisted native private-read envelope, migration 0104 | Wider mission/delegation authority is not claimed; acceptance pending |
| RUN-03 | Sequential multi-tool private conversation dispatch and grant selection UI | Acceptance evidence |
| CTX-01 | Reference preview, private Run context inspection, persisted per-call context manifests and tool receipt bindings at `d061ae9e4a79c745f689e083cdb3464376496e58` | Accepted exact Task consultation and the native payload profiles in the parallel validation |
| DEL-01 | Scoped legacy outputs and matching native Run references verified at `bd86b7810ab512d3715d5248622d0cf768d9bc23` | [API-unit and API-scope evidence](../acceptance/m2-work-outputs.md); durable documents remain under DEL-02 |
| API-03 | Exact immutable document revision review with append-only decision history, exact artifact hash and optimistic review version; OIDC author self-approval is blocked | API-unit/API-scope, concurrent review and PostgreSQL evidence |
| DEL-02 | Migration 0107 adds durable Markdown/text document revisions backed by managed artifact bytes; native turn/run/context/tool receipts are pinned and reauthorized; document is projected into Work outputs | API-unit/API-scope, private/workspace visibility, revocation, tamper, browser review and PostgreSQL evidence |
| A-03 | Immutable Mission contract revisions preserve the original request, approved-plan digest, parent revision and explicit approval state | Dispatch must pin the approved contract revision; plan/API evidence |
| A-04 | Mandatory requirements, decisions and criteria require same-Mission Task and stable check-ID coverage from the exact approved plan | Plan/API evidence for missing, foreign, stale and duplicate coverage |
| A-05 | Change proposals create a new draft chained to the latest approved contract; stale plan/parent revisions fail closed | Native dispatch binding to the approved contract remains in progress |
| A-08 | Criterion evidence ledger verifies Task reports, artifacts, static QA, independent functional QA, settled Runs and accepted document reviews; unverified reports/bytes cannot satisfy a criterion | API-unit/API-scope/PostgreSQL evidence and end-to-end stale/revoked-source coverage |
| A-10 | Document decisions are append-only and bind the exact revision/hash; reviewer role and OIDC author separation enforced | Full rework, independent review and browser evidence |

The three initial implementation cards depend only on previously accepted FND-02 and, for CTX-01/DEL-01, RUN-01. The other M2 cards follow their actual dependencies in program.json/backlog.json. M0/M1 acceptance remains pending; dependent UX and assurance cards must not be reported dependency-ready merely because their code exists.

Implementation PRs: [#35](https://github.com/ehsanasadi72/agentic-company/pull/35), merged at `543c18dac9c0e9bfdb9cf1ad184517952f7d5408`; [#36](https://github.com/ehsanasadi72/agentic-company/pull/36), merged at `a824963531ec1c6ad7d9dcfee4f2c53c55996050`, contains the initial CTX-01 projection.

## TOOL-01 handoff

The runtime uses existing ToolGrantRow, ToolInvocationRow, Knowledge policy and Project authority services. Migration 0104 adds nullable native policy JSON/digest fields; stop older model workers before migrating and deploy the matching API and worker together. The policy is bound to the exact reviewed quote, scope, model configuration, context, skill pins, reservation and finite call/time limits. It grants no new authority and is not a bearer token. The SQLite migration now temporarily preserves the dependent `mission_plan_model_outcomes` view while rebuilding `model_runs`; Codex must verify empty/populated upgrade and downgrade paths. No test or fixture was changed or run by the implementation owner. Sequential dispatch resolves each offered function to its pinned read grant; legacy single-grant requests retain their path. Current live authority and committed call/receipt fences are rechecked before continuation. No writes or delegated authority are enabled.

Codex should cover canonical ordering for two approved native tools, duplicate and ambiguous selection, cross-Workspace/Agent/Project scope, revoked/expired or exhausted grants, changed scope/version/Knowledge policy, foreign function proposals, and per-grant/aggregate receipt ceilings. Execute the card's API-unit, API-scope and PostgreSQL gates and retain source-bound receipts. This implementation pass did not write or run test fixtures or invoke CI/build/validation. TOOL-01 remains in_progress.

## CTX-01 handoff

The existing selected-reference preview digest, transcript hash, reference claims, Skill pins and image manifest remain the admission record. The added response field exposes only a bounded metadata projection after existing Workspace/owner/Project checks and current source verification. Migration 0106 adds nullable canonical context-manifest JSON and digest columns to the existing model-call fence. Chat, planning and advisory consultation workers record the exact application payload digest, message digest, offered tool-schema digest, admitted token bounds and existing context/configuration/Skill/reference/image/policy pins before the corresponding provider send. Subsequent chat calls additionally bind every actual preceding tool response to its exact scoped durable receipt. No new raw prompt, image, tool argument or credential storage is introduced. Private Run inspection exposes the recorded per-call manifest only after current owner, Project, source and tool authority checks; missing legacy records and changed scope are explicit. Advisory consultation capture and source-specific inspection are implemented; the reader checks the exact work, handoff, Run, current Project authority and reconstructed message digest before disclosing metadata. Empty planning Skill sets retain their scope marker. The recorded fence proves the intended input. CTX-01 is accepted on the recorded checks.

Codex should exercise existing preview/hash compatibility, exact initial worker text framing, selected reference ordering, cross-Workspace/private memory denial, expired or changed sources, Skill reactivation, corrupt or revoked image artifacts, Project revocation and legacy missing pins. Required gates: API-unit and API-scope. No checks have been executed by this implementation pass.

[PR #106](https://github.com/ehsanasadi72/agentic-company/pull/106) shares native chat text framing with Run inspection and uses current authorized first-call evidence for historical text-only digests. The [exact integration results](../acceptance/m2-context-framing.md) cover the normal API and worker, revocation, tamper, legacy reads and restricted PostgreSQL. Planning, exact Task consultation, multimodal, resumed and subsequent tool-fed call evidence remain open. The canonical card includes a PostgreSQL gate.

## DEL-01 implementation handoff

Implementation PR: [#37](https://github.com/ehsanasadi72/agentic-company/pull/37). Merged into develop at `31a4dc6c9bda24062cac7684749d1db8a6560a8e`.

The implementation registers GET /api/workspaces/{workspace_id}/deliveries using the existing read policy. It validates Workspace, Mission, Task and private Conversation relationships before selection, binds the bounded keyset cursor to the actor and complete filter scope, and projects six canonical output kinds. Managed bytes use their existing visibility and integrity checks. Patch/application and static/functional QA projections verify the recorded generation and distinguish artifact bytes, receipts and scoped review from functional success or release. Research eligibility reuses the existing citation/export authorization without generating Markdown or inventing a stored revision; the existing Run inspection uses the same reference. A revoked or changed source has no content link or success claim. Existing download/export endpoints retain their authority. No migration or external side effect is introduced.

The initial source owner handed off validation. [PR #103](https://github.com/ehsanasadi72/agentic-company/pull/103) adds the scoped API regressions and fixes accepted version binding, current QA proof and research timestamp serialization. The [acceptance record](../acceptance/m2-work-outputs.md) includes the case mapping, source identity and separate API and sandbox results. DEL-02 owns document revision persistence and API-03 owns exact document decisions.

## RUN-02 SQLite migration compatibility follow-up

[PR #50](https://github.com/ehsanasadi72/agentic-company/pull/50) was merged into develop at `a51dd48d1fe371361c3c6c5078c96f36bdf9cab4`. Migration 0104 now captures the exact SQLite `mission_plan_model_outcomes` view definition, drops it before Alembic rebuilds `model_runs`, and restores it afterward on both upgrade and downgrade. PostgreSQL retains the direct ALTER path. The Company Constitution missing-root error now names the explicit parent allow-set. The RUN-02 ledger remains `in_progress`; Codex must verify empty/populated SQLite upgrade and downgrade, API-unit, API-scope and PostgreSQL gates. No test source or execution evidence was added by the implementation owner.

## Mission contracts and durable document delivery

The M2 implementation branch adds migration `0107_mission_contracts_and_documents` after the call-context manifest migration. It introduces four API-owned tables: `mission_contract_revisions`, `mission_criterion_evidence`, `mission_document_outputs` and `mission_document_reviews`. The API role receives the standard table grants. The dispatcher has a column-limited read of the current contract identity and plan digest, not original request, contract or evidence bodies. No model worker receives access to these tables.

Mission contracts preserve the exact original Mission request, the current approved plan digest, stable requirement/criterion/decision/check IDs, assumptions, source pins and output contract. Draft changes must name the latest approved parent revision and cannot replace it until a separate reviewer approves the exact contract digest. Coverage is validated against current Tasks in the same Mission and the same approved plan. Missing mandatory requirement, decision or criterion coverage blocks approval.

Criterion evidence is append-only and bound to the exact approved contract revision. Task reports are recorded as `reported`; artifact bytes as `available`; static QA is only a pass when its exact trusted report state is passed; functional QA is a pass only after the trusted receipt is independently accepted; document review is a pass only for an accepted review of the exact output hash; a settled model Run remains reported evidence, not proof of criterion completion. The projection returns missing, recorded-unverified, failed, blocked or satisfied and never changes Task completion by itself.

DEL-02 creates a new immutable Markdown/text document revision only from a completed and settled native Run response with an exact response hash. The source manifest records the initial admitted context and every call-context/tool-receipt manifest without storing prompt bodies or credentials. Workspace visibility requires an explicit confirmation; Project scope, source owner, current Mission plan, Run reservation, context, tool grants and artifact bytes are reauthorized on every read. A changed or revoked source suppresses the content URL and the direct artifact route returns no document bytes.

API-03 adds append-only exact-revision decisions (`accepted`, `request_changes`, `rejected`) with an optimistic review-version fence. OIDC authors cannot accept their own output. A later document revision does not rewrite an earlier review. The scoped Work outputs collection now includes the durable `document` kind.

The implementation source and ledger were merged into `develop` through [PR #53](https://github.com/ehsanasadi72/agentic-company/pull/53) at `718f0b080796bb84fd46052445fd780e2d800e13`. No tests, builds, validators, browser checks, PostgreSQL checks or deployments were run by the implementation owner. Codex must execute migration 0107 on empty/populated SQLite and PostgreSQL, exercise stale/concurrent contract and review writes, source revocation and byte tampering, and record exact-head evidence before any acceptance status changes.

## Current ledger and next implementation

M2 has four accepted cards, RUN-01, DEL-01, CTX-01 and TOOL-01. The [program ledger](PROGRAM_ROADMAP.md) tracks the remaining cards. TOOL-01 and RUN-02/RUN-03 have private conversation runtime paths. CTX-01 records per-call provenance for native chat, planning and consultation. Broader typed delegation, document and QA attachment, and the integrated request-to-output recovery journey retain their separate gates.


Native read runtime integration: [PR #38](https://github.com/ehsanasadi72/agentic-company/pull/38) contains the private conversation TOOL-01/RUN-02/RUN-03 runtime and migration 0104. Acceptance remains pending.


### Per-call context integration

Implementation commits: `d6f122db8134af31b802b44a5190371222efbf25` and `d061ae9e4a79c745f689e083cdb3464376496e58`. Migration 0106 follows workspace_invitations (concurrent M3 migration 0105 preserved); old call rows remain nullable, and downgrade refuses to discard recorded manifests. Existing restricted model worker INSERT rights are reused; the database role check explicitly denies updates to context manifest columns. The API does not expose advisory payload bodies. Codex owns test/acceptance evidence for exact canonical payload matching, multi-tool receipt order, corrupt digests, revoked sources/grants, image inputs, planning scope, advisory capture, empty and populated migration, and restricted PostgreSQL roles. No test, build or validation was run by this implementation pass.

Implementation PR: [#40](https://github.com/ehsanasadi72/agentic-company/pull/40). Both native read runtime and Workspace Invitations histories are retained; migration 0106 follows 0105.


### Consultation context inspection

Implementation commit: `6fa603d0206dfc3d29ae03c0ea45048ac081d209`. Read GET /api/workspaces/{wid}/missions/{mid}/tasks/{tid}/consultations/{collaboration_id}/runs/{run_id}/context. This route binds the requested Task, consultation, handoff and Run, checks current Project access and the original executor binding, verifies the exact call manifest and compares reconstructed current messages to the admitted payload digest. It exposes only bounded metadata, current source identities and hashes, never raw guidance, feedback or answer content. Current Task version and current Skill pointer generation are explicitly distinguished from historical send pins. Source changes fail closed. The approved plan hash is a current scope guard, not a claim that the full plan was sent. Historical rows without recorded context remain not_recorded. No new schema or authority is added. No test/build/validation was executed.


Integration: [PR #40](https://github.com/ehsanasadi72/agentic-company/pull/40) merged at `893f5ce8f874c3844e242572fcdeb9b915d878f5` with migration 0106 after Workspace invitations. [PR #41](https://github.com/ehsanasadi72/agentic-company/pull/41) merged at `4377b20062d274252cfe52560153df2c26b9edce`. CTX-01 production code for the existing native chat, planning and bridged consultation paths is implemented; its canonical acceptance remains in_progress. Historical legacy sends without recorded manifests remain unavailable rather than reconstructed as receipts. No test/build/CI execution is claimed.

## Integration source review

The integration owner moved table declarations into a metadata-only module to avoid circular API imports, aligned declared indexes with migration 0107, used SQLite-compatible batch operations while preserving existing view definitions, added only the six contract identity read columns required by the dispatcher and removed a duplicate direct-content authorization hook that could ignore revoked sources. Document access now also checks the source conversation Project and omits unavailable source manifests. OIDC contract approval requires a separate reviewer. These are source corrections, not acceptance receipts. Codex must verify the migrations, role grants, source access and existing native Task dispatch before release. No test, build or deployment was executed by the implementation owner.


## RUN-04 — Typed native decisions (in progress)

Branch: `feat/m2-run-04-native-decisions` · PR: [#54](https://github.com/ehsanasadi72/agentic-company/pull/54)

Implemented: strict version-1 `final` and `input_required` envelopes; bounded one-field input schemas; immutable `native_decisions` receipts with SHA-256; exact Run/turn/message/context origin; current-conversation output-reference verification against authorized Work Outputs; repeat-question guard; append-only model-worker database grants; API and UI projection for waiting input and verified outputs; and exclusion of unverified output claims from later model context. Migration 0108 creates the receipt table.

Still open: task/task-version linkage is not yet available in the current ModelRun contract and is deliberately recorded as null rather than fabricated. Codex must add/run API-unit/API-scope acceptance, migration coverage and database-role checks. RUN-04 is not accepted until those receipts are recorded.

## RUN-05 — Safe-boundary pause and cancellation (in progress)

Branch: `feat/m2-run-04-native-decisions` · PR: [#54](https://github.com/ehsanasadi72/agentic-company/pull/54)

Implemented: durable `stop_requested/stop_reason` fields, migration 0109, explicit `paused` Run state, API pause/cancel intents, dispatch and native-tool stop fences, safe settlement of known model-call usage, preservation of unknown outcomes, worker restart recovery that honors stop intent, and native Run UI controls. A final response already in flight is allowed to complete; an ambiguous send remains unknown; a known tool proposal is not executed after the stop fence is observed.

Still open: Codex must add/run queued-claim race, in-flight provider, stop-before-tool, stop-before-next-call, worker restart, PostgreSQL locking and UI/API acceptance. No remote rollback is promised. RUN-05 is not accepted until those receipts are recorded.


## RUN-06 — Verified native continuation (in progress)

- Added immutable parent Run and checkpoint hash fields to the child Run, with a scoped self-reference and migration 0110.
- Added a canonical checkpoint over exact provider-call order, token usage, tool proposal IDs/digests, completed read receipts and authority pins.
- A resume is a new paid Run and reservation; the original paused Run is preserved. The child is linked to the same blocked conversation turn only after the parent checkpoint, model/config/price/capacity/budget, references, attachments, skills and grant identities are revalidated.
- Rehydrates only hash-verified completed read receipts as untrusted context. Ambiguous provider sends and unknown outcomes are never replayed. A proven-unsent trailing call is retained as a safe fence.
- Binds resume parent/checkpoint into every new provider-call context manifest while preserving canonical hashes of pre-existing manifests.
- Added API/UI resume action and a fail-closed review state when the boundary changes.
- Codex acceptance remains pending for queued claim races, pause/resume concurrency, revoked/expired grants, not-sent vs unknown outcomes, worker restart, SQLite/PostgreSQL migration and duplicate-resume protection.

## RUN-07 — Explicit model selection presets (in progress)

- Added operator-declared tool-calling and structured-output capability flags to model profiles; existing image-input compatibility remains explicit.
- Added versioned per-agent preset mappings for economy, balanced, vision, tool use and structured output, with admin configuration and read-only listing.
- Preset resolution requires an enabled model profile, enabled supported transport and the capabilities declared by that preset. No implicit profile fallback is allowed.
- The selected preset key/version and profile capability snapshot are pinned in the Run config and revalidated under the dispatch lock. A changed mapping requires a fresh quote and cannot switch a model after execution starts.
- Admission uses the existing confirmed price/capacity revisions and budget currency; no live price scraping or token-accounting changes were introduced.
- Codex acceptance remains pending for capability mismatch, disabled profile/connection, price/currency mismatch, model identity mismatch, preset CAS/version changes, and migration/UI/API tests.

## 2026-12-03 — Offline typed dependency and delivery proof (partial)

Branch: `feat/m2-offline-delivery`; source commit `3c420c544d9d28a0ade1a49dec92d7505cf29d44`.

- **DEL-03:** Approved-plan dependency declarations distinguish advisory consultation, reviewed document and functional QA evidence. Existing undeclared edges retain advisory semantics. Typed evidence requires current scoped provenance, exact contract/plan binding and actor authorization. Task detail/board exposes required evidence and explicit blockers. Native production and attachment of every typed evidence kind remains open.
- **DEL-04:** Manual start and queued dispatch reject invalid mission state; the queued owner and specialist set must still match the approved plan. Typed dependencies remain blocked for the restricted dispatcher when it lacks the actor authorization needed to revalidate evidence. No automatic wave authority or broader database role was added. Reviewed execution policy, bounded waves, claim/budget fences and recovery remain open.
- **DEL-06:** Current delivery and QA detail rebind persisted trusted-runner receipts and independent reviews to current Task/artifact/recipe/owner generation. A stale receipt does not establish current functional success. This does not grant release readiness or complete the Task. Other historical projections and full delivery/criterion gates still need review.
- **DEL-05, ORG-01, TOOL-02, remaining UX and assurance:** not completed by this offline pass. Existing RUN-04–07 changes are preserved, not newly accepted.
- All three changed cards remain `in_progress`; no evidence PASS is claimed. No product tests, build, deployment, generated-plan validator or CI run was executed by the implementation owner.

## 2026-12-03 — M0–M2 integration review (development only)

- RUN-05/06/07: repair missing ORM continuation/call fields, matching pair constraint, SQLAlchemy capability default import, narrow worker column grants and read-only preset lookup. Preset writes serialize on the same agent lock.
- DEL-03: preserve every approved prerequisite, including default advisory edges; require reviewed change before adding edges to a contract-bound Task. Explicit evidence requires matching plan and contract pins.
- DEL-04/A-07: bound advisory dispatch to two active intents per Mission; check under graph lock, retain queued intents and count missing/unknown linked Runs as active. This is not a general resource-lock or native wave scheduler.
- ORG-01: add research/writing and engineering/review native role templates, setup metadata and exact-repeat mapping reuse. These do not configure live models or grant authority.
- M0/M1 existing implementation records were reviewed and prior source preserved; Codex acceptance remains outstanding. M2 acceptance remains 1/36; 21 cards in progress and 14 not started. The started count is not completed development.
- Remaining implementation: typed document production/attachment and reviewed automatic dispatch, DEL-05 reviewed delegation, DEL-06 end-to-end delivery, TOOL-02 native workbench, remaining UX, A-06/A-07/A-09/A-11 and integration gates. This is a partial development integration, not M2 completion or a release candidate.

## 2026-12-03 — evidence and delegation integration

- bc8f537e3ec460c2f04a47e67e0785cfeda6719b: live current-generation functional QA proof now gates Work/inbox projection, review admission and criterion evidence. Historical receipt outcome is not current success. Criterion evidence requires mapped Task coverage, current contract pins, check identity and independent exact document review.
- 59d0d6c56e762899d00906fa4bf5a36a90fc49db: delegated child inherits approved contract pins; API and Worker reject non-inheritable Project scope and return proof rechecks exact contract, Project scope and depth. Only necessary contract and link metadata columns granted to restricted workers. Reviewed native document returns remain open.
- Combined source checkpoint: `a09022acd4c85be37da9b8aacf1ce8451574a85a`. M2 ledger: 1 accepted, 22 in progress, 13 not started; development coverage 63.9%, accepted 2.8%. This is not a code-completion estimate. No new tests, builds, deploys or acceptance evidence.
- Outstanding unstarted cards: GATE-02, UX-08/10/11/12/13/14/15/16, TOOL-02, A-06/A-09/A-11. In-progress work still needs completion, particularly native dispatch, typed delivery/delegation, setup UX and assurance. No claim of 100% implementation.

## 2026-12-03 — bounded execution hardening (PR #56)

Base develop: `9035e29517a25721ba95cd99b3efb057c7dc0f2e`. Source checkpoint: `a041d68ead457ee44b24d2d545cb41e55d664f27`. [PR #56](https://github.com/ehsanasadi72/agentic-company/pull/56).

- A-06 / CTX-01 (`fabb09404dc82c64b2af578659fcfd3e22ae641e`): bounded v1 Task advisory context packet; exact plan/contract/Project/attempt and prerequisite receipt identity, canonical handoff and source digests, source reconstruction and claim-time fencing. Migration 0118 after 0117; narrow advisory worker columns. New packet paths remain advisory-only. Reviewed-document and functional-QA source attachment/native execution remain open.
- A-09 / UX-10 (`453958ae4d86538277b81f7c9817d69ad6cc0046`): exact current-Turn lineage inspection, recorded configuration/checkpoint hashes, calls, reservations, state events, owner and live Project scope. Read-only; no new replay, reproduction, fork or multi-resume capability.
- A-11 (`a041d68ead457ee44b24d2d545cb41e55d664f27`): four fixed version-1 read-harness profiles selected through explicit capability-bundle quote. Fast (2 calls, 32,768 context/256 output), Research (4 calls, 131,072/1,024), Engineering (4 calls, 131,072/2,048), High assurance (3 calls, 65,536/1,024), with distinct read-tool allow-sets. These are conservative implementation ceilings chosen for this checkpoint, not provider capacities. Context and output ceilings are per call; cost uses the actual bounded quote and existing reservation rules. Profiles do not grant writes/delegation or bypass approvals, and reject incompatible resume. Historical unprofiled manifests preserve canonical serialization. Wider native Task/mission harness integration remains open.
- Workbench source review: the existing offline runner and fixed inspect/screenshot payloads are present; no durable native job/receipt bridge exists yet. TOOL-02 is not started. Do not treat offline artifacts as native execution proof.
- M2 ledger: 1 accepted, 26 in progress, 9 not started. Development coverage 75.0%, acceptance 2.8%. Unstarted: GATE-02, UX-08, UX-11, UX-12, UX-14, UX-15, UX-16, TOOL-02, UX-13. In-progress typed delivery, delegation, scheduling and assurance still require source implementation. No 100% coding claim, no tests/build/deployment/acceptance performed.

## 2026-12-03 — Native document workflow (PR #57)

- Source checkpoint: `3b8f9d688288b9c0de700dfd3c3daf944ffcdaca`. Native Markdown/text document creation, exact source inspection, visibility confirmation, verified preview, download and independent decision history are wired into Mission and Task screens.
- Source response and artifact content are checked against exact hashes; document discovery is bounded and scoped before candidate limits. Shared output readers cannot inspect private source conversation metadata. Creation and review replay must match actor, visibility and revision bindings.
- Correct continuation call-context availability and last-call sequence checks, require matching harness profile, import Session for annotations and bind history to the current Turn request key.
- UX-15 moves to in_progress; no acceptance or milestone completion is claimed. Native typed dispatch/delegation, general artifact previews, Workbench integration and remaining UX/assurance still need implementation. Tests/build/deployment remain Codex-owned.

## 2026-12-03 — DEL-05 advisory-return lineage hardening ([PR #59](https://github.com/ehsanasadi72/agentic-company/pull/59))

Source checkpoint: `4bfffa059e72e4490775a68d1e0e1bbec3f2f733`. Advisory review now requires the exact Task-bound delivered consultation link; delegation-return verification also rechecks descendant receipts under the existing three-hop lineage limit. Historical receipt digests are unchanged. The interaction worker receives only six consultation-link metadata columns and its role policy rejects full-table read and write authority. No migration. Typed-document delegation, broader native execution authorization, and acceptance remain open. No tests/build/deployment performed by the implementation owner.

## 2026-12-03 — Work and review continuity

[PR #63](https://github.com/ehsanasadi72/agentic-company/pull/63), base `3d503eb2f7c88cfcaba1404af08c46824667e025`, final source `e909321b0c4f246d3cb2597fa8cd109b8dd84ca5`. Six additional cards have substantive source work. M2 development coverage is 34/36 (94.4%); only RUN-01 has accepted evidence. Existing reference composition retained. The bounded scenario is an authorized operator opening a task from a filtered second page or Attention, reviewing actual outcome/evidence, and returning to the same queue; a stale review link must not authorize a newer record.

| Card | Source checkpoint |
|---|---|
| UX-08 | Assistant and specialist/private-note history labels distinguish actual thread mode, saved request/note and native output reference integrity from QA/release; mobile transcript sizing avoids the previous viewport/page-scroll conflict. Existing creation/action paths preserved. Broader visual acceptance pending. |
| UX-11 | Work List/Board now preserve applied filters and view with exact scoped return state; quick view and chip actions synchronize draft and server-applied filters, board overflow contained, bounded restore paging. Remaining browser acceptance pending. |
| UX-12 | Task detail return records scope, context generation, task identity, source queue, applied filters, view, page count, row focus and vertical/horizontal scroll. Return from Attention supported; stale position not reused after access changes. Manual task Escape/back protects unsaved or unknown save outcomes. Browser and mission-detail edge cases pending. |
| UX-13 | Manual Task form validates and focuses first invalid field, provides Cancel beside save, keeps same idempotency key on uncertain create, serializes writes and fences async results across access invalidation. Other entity form harmonization and acceptance remain open. |
| UX-14 | Mission detail does not substitute other Missions for missing exact ID, exposes overview/plan/Tasks/results/documents/evidence navigation, restores parent Tasks section, blocks stale plan inbox links from approval. Full outcome/owner composition and visual acceptance remain open. |
| UX-16 | Review queue clears unauthorized/stale read responses; exposes exact recorded version/hash and decision effect. Stale revision links block plan/patch/task/execution action until explicitly opening current revision. Execution review now binds record ID/control generation/evidence hash, checks approved plan and performs CAS; secured callers require exact binding, Local legacy payload preserved. Browser/API/concurrency acceptance pending. |

Reserved paths: WorkInbox.tsx/.css, ManualTasks.tsx/.css, WorkspaceView.tsx, ReviewInbox.tsx, ReviewRevision.tsx, MissionsPanel.tsx, MissionTaskBoard.tsx, PatchProposalPanel.tsx, ConversationsPanel.tsx/.css, AssistantDesk.css, api.ts, mission_delivery.py. Locks: web-work, web-review, web-shell, native-review-contract, API-client. No migrations. Exact execution review is additive in Local mode and mandatory for secured clients; update API clients with the source release. No test/build/visual verification or deployment performed. See Codex handoff.

## 2026-12-03 — TOOL-02 native offline Workbench job bridge

[PR #68](https://github.com/ehsanasadi72/agentic-company/pull/68), base `76c3e715762ef3598636ed18cf8b63d52f96875c`, final source `8b8f71c6ca364443871545049fa6cfad7e601e44`. Human-associated native Workbench job for an owned completed/paused non-Project, non-test Run; fixed artifact/sha/image/capability grant, live scope checks, finite quota and idempotent immutable job, migration 0125. Separate operator transfer runner uses existing isolated terminal.inspect/browser.screenshot profiles and signs exact receipt/artifact with configured Ed25519 key. API checks signature, exact manifest, source and artifact identity, text metadata or PNG framing; terminal receipt append-only, revocation-aware access and native Run UI. No automatic dispatch, online runner, model-callable Workbench tool or automatic injection into model context; broader native execution integration and Codex validation remain open.

Migration 0125 adds scoped immutable job and result rows, with API append-only restrictions; no new model worker or Docker permission. The initial workflow is explicit human transfer, not automatic dispatch or model continuation. See [Workbench guide](WORKBENCH_JOB_BRIDGE.md) and Codex handoff. M2 source coverage 35/35, canonical coverage 35/36. Across M0–M5 all 104 implementation-bearing cards now have source work or prior accepted source scope; implementation completion is not inferred.

## 2026-12-06 — Exact tool context and resumed parent (PR #107)

[PR #107](https://github.com/ehsanasadi72/agentic-company/pull/107) advances CTX-01, TOOL-01, RUN-03 and RUN-06 from the Codex-verified source `110a687509a6271be9f99d95fca23fad0ebb54b9`. Source commits `3a7fd518f680bb32d3b0490ec0493712404f55b7` and `358953ef090a7a1d1ae7798be5e100ec470ee900`. No migration.

- Use one canonical proposal digest for provider parsing, bundle grant selection and continuation context. A new read must match the latest recorded provider proposal and deterministic request identity; exact replay must match its linked completed receipt. Stop intent cannot authorize another read.
- At the provider send fence, verify the entire original message prefix against preceding manifests and each ordered assistant proposal/tool-result pair against its preceding recorded call and linked receipt. Reject missing, reordered, changed, repeated or cross-scope context; preserve original manifest format/digests.
- Revalidate paused parent capabilities after the Turn moves to the single exact child; read-only fallback requires the same scoped Turn and current compatible native policies. No old Run dispatch, broader scope, increased allowance, or multi-resume support. A resumed payload must include the verified checkpoint exactly once. Correct trailing not-sent composite key comparison.

The previous Codex evidence is retained at its historical source identity. These four cards remain in progress. This is a source-stage correction, not a new successful test or complete M2 implementation. Planning/consultation/multimodal context acceptance, broad typed delivery and delegation remain open. See [parallel Codex assignment](CODEX_PARALLEL_20261206.md) for precise regression and work ownership.

## 2026-12-06 — Native Task document attachment and typed return (PR #109)

[PR #109](https://github.com/ehsanasadi72/agentic-company/pull/109) advances DEL-02, DEL-03, DEL-05, UX-15 and API-03 from the post-PR #108 integration. Source commits: `834ec1f35ceb071cb836a673279b1e95dc3d3ace`, `443781e4aa56a5eff4ccd7f7ecf6313e90894639`, `baf919255ea6c85310ba5621514fb9509a109140`, `c5e14ed403063ea1c2b0884ceb6f9b19a2331d01`.

- Explicitly attach a completed settled native response from the current assigned Agent and active Task attempt, with Task version and consent, exact attempt-start event, owner, actor, plan/contract, Project, Run, turn and content identity. Source preview and reads fail closed on changed scope or provenance. Existing origin-linked documents remain readable under the existing contract.
- Current reviewed-document dependencies recheck shared bytes and independent review authority. Advisory prerequisites require the exact delivered Task consultation.
- Add an immutable API-only reviewed-document return receipt with scoped lineage, generations and request identity (migration 0139). Parent/child current authority, attempts, accepted relationship, plan, contract, Project, child output/review and descendant work are rechecked. Parent Relations exposes an exact inspected revision and explicit return decision; parent advisory review recognizes only a currently verified return. Legacy advisory receipts stay separate; stale typed returns require fresh confirmation.
- Record the exact return receipt digest in the Task event. Fence pending UI relation reads on permission/session and scope changes.

Remaining: automatic Task-origin native admission, typed automatic dispatch, actual model-context use of typed returns, mixed typed/advisory worker continuation, broader output formats, full execution/QA/recovery and acceptance. See [Codex handoff](CODEX_PR109_HANDOFF.md). No runtime tests, test-source changes, build, migration execution, deployment or new acceptance by the development owner. Canonical and source coverage counts are unchanged.


## December 6 parallel validation

CTX-01 passed the current deterministic context gates for native text, image, planning, Task consultation, sequential tools and a resumed child. PR #111 fixed the SQLite allowance race and reduced-allowance resume. The repaired cases passed on SQLite and restricted PostgreSQL, including cursor history, a text-only child, both cost units, concurrent replay and unknown or revoked parent denial. TOOL-01 passed. RUN-03 awaits RUN-02 and RUN-06 awaits RUN-05 and the remaining cross-scope checkpoint cases. See the [case mapping and handoff](../acceptance/parallel-20261206.md).

## Exact continuation scope follow-up — 2026-12-06

The source owner hardened original Turn/actor/Project lineage and unified checkpoint verification for send and inspection boundaries after PR #111 acceptance. See [the Codex execution handoff](CODEX_M2_CHECKPOINT_SCOPE_HANDOFF_20261206.md). RUN-02 through RUN-06 retain their explicit dependency and acceptance gates. No test/build/validation or new acceptance is claimed.

## M2 native lifecycle and contract fixes — 2026-12-06

Integrated PR #112 lineage source and repaired the three Codex-reported blockers #120, #121 and #124: stale attachment rejection, exact covered Mission contract approval, contended first admission, verified no-call pause and specific invalid-checkpoint withholding. Source-only; no new acceptance or coverage count. See [production changelog and validation handoff](CODEX_M2_NATIVE_LIFECYCLE_HANDOFF_20261206.md). The draft regression branch #123 remains Codex-owned. Full native delegation, Task-bound execution, remaining authority and predecessor gates remain open.

### Native Task execution implementation checkpoint (2026-12-06)

Implemented the bounded Task-native text execution profile and exact admission/claim/send/result/attachment fences, migration 0140, owner-scoped status and explicit settled-run rework, plus Task detail controls. See [production scope and Codex validation handoff](CODEX_M2_NATIVE_TASK_ADMISSION_HANDOFF_20261206.md). Full general DAG execution, typed child-result consumption, Project scope and Task-native resume/input-resolution remain open. No new acceptance is asserted; the source owner did not execute tests, builds or deployment.

## Lifecycle validation follow-up

Exact first admission, proven-unsent resume, invalid-checkpoint withholding, stale attachment and covered contract approval passed the scoped regression suites. Full native Task-linked authority and delivery remain open. Issue #127 covers unresolved input eligibility. [Current test and acceptance evidence](../acceptance/native-lifecycle-20261206.md).

PR #128 adds an explicitly confirmed leaf profile with exact Task and attempt authority. RUN-02 and RUN-03 are accepted after dual-database verification. RUN-04 through RUN-06 retain their remaining Task and predecessor gates. [Exact acceptance](../acceptance/native-lifecycle-20261206.md).

## December 7 — A-03 declared input eligibility

Source repair for [#127](https://github.com/ehsanasadi72/agentic-company/issues/127) resolves exact current artifact, Knowledge and Skill references before contract approval and Task binding, and rechecks them at native Task quote. Unsupported source identity profiles remain fail-closed. See [production scope and Codex validation](CODEX_CONTRACT_SOURCE_ELIGIBILITY_HANDOFF_20261207.md). No new acceptance is asserted.

## December 7 — Task missing-input resolution

Source repair for [#131](https://github.com/ehsanasadi72/agentic-company/issues/131) binds new native decisions to exact admitted Task generations, removes question responses from attachable output status, and adds typed input confirmation via an explicitly quoted new bounded Task attempt. Prior receipt/history is retained. See [production scope and Codex validation](CODEX_TASK_INPUT_RESOLUTION_HANDOFF_20261207.md). Same-attempt Task checkpoint resume, broader typed DAG/Project support and acceptance remain open. No new acceptance is asserted.


## December 7 — Integrated contract/input validation and production follow-up

[PR #136](https://github.com/ehsanasadi72/agentic-company/pull/136) accepted DEL-03, RUN-04 and RUN-05. Official acceptance is 41/171, including 11/36 in M2. Preserve all prior evidence. [PR #138](https://github.com/ehsanasadi72/agentic-company/pull/138) integrates Workspace-first contract source mutation locking to address #137; the [Codex lock-order handoff](CODEX_CONTRACT_SOURCE_LOCK_HANDOFF_20261207.md) specifies repeated restricted PostgreSQL verification. A-03 remains in progress. [PR #139](https://github.com/ehsanasadi72/agentic-company/pull/139) addresses the separate UX-02 reflow failure, pending [browser evidence](CODEX_UX02_REFLOW_HANDOFF_20261207.md). RUN-06 remains in progress; the [same-attempt continuation development contract](RUN06_TASK_CHECKPOINT_CONTINUATION.md) records the current root-binding, worker-authority and delivery gaps. No same-attempt Task continuation implementation or new acceptance is claimed. Native Memory activation is paused by the owner.
