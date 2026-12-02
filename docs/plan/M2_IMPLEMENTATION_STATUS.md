# M2 implementation status

M2 is Verified Execution. Initial integration base: `1ee1194181ef7b1a746984bc27c7c46070a55eca`. The current scope is dependency-ready foundation work, not the entire M2 milestone.

| Card | Implementation checkpoint | Remaining work |
| --- | --- | --- |
| RUN-01 | Previously accepted native Run projection | Keep existing evidence and compatibility |
| TOOL-01 | Resolver integrated with durable admission and receipt fences at `19b9a6942eed0ac33cd360c0c97f1c87fa8baf37` | Acceptance evidence |
| RUN-02 | Exact quote and immutable persisted native private-read envelope, migration 0104 | Wider mission/delegation authority is not claimed; acceptance pending |
| RUN-03 | Sequential multi-tool private conversation dispatch and grant selection UI | Acceptance evidence |
| CTX-01 | Initial reference-preview and private Run context manifest at `9614f8e29a870a362eb53503a6a7c6597925b095` | Later tool-call and mission/task-family context coverage; Codex regression coverage and gates |
| DEL-01 | Scoped legacy output collection and native Run output reference at `62034b1857da3aa5c226bb41ad31dd50106dc997` | Codex test source, API-unit/API-scope evidence and generated plan views; actual persisted documents belong to DEL-02 |

The three initial implementation cards depend only on previously accepted FND-02 and, for CTX-01/DEL-01, RUN-01. The other M2 cards follow their actual dependencies in program.json/backlog.json. M0/M1 acceptance remains pending; dependent UX and assurance cards must not be reported dependency-ready merely because their code exists.

Implementation PRs: [#35](https://github.com/ehsanasadi72/agentic-company/pull/35), merged at `543c18dac9c0e9bfdb9cf1ad184517952f7d5408`; [#36](https://github.com/ehsanasadi72/agentic-company/pull/36), merged at `a824963531ec1c6ad7d9dcfee4f2c53c55996050`, contains the initial CTX-01 projection.

## TOOL-01 handoff

The runtime uses existing ToolGrantRow, ToolInvocationRow, Knowledge policy and Project authority services. Migration 0104 adds nullable native policy JSON/digest fields; stop older model workers before migrating and deploy the matching API and worker together. The policy is bound to the exact reviewed quote, scope, model configuration, context, skill pins, reservation and finite call/time limits. It grants no new authority and is not a bearer token. Sequential dispatch resolves each offered function to its pinned read grant; legacy single-grant requests retain their path. Current live authority and committed call/receipt fences are rechecked before continuation. No writes or delegated authority are enabled.

Codex should cover canonical ordering for two approved native tools, duplicate and ambiguous selection, cross-Workspace/Agent/Project scope, revoked/expired or exhausted grants, changed scope/version/Knowledge policy, foreign function proposals, and per-grant/aggregate receipt ceilings. Execute the card's API-unit, API-scope and PostgreSQL gates and retain source-bound receipts. This implementation pass did not write or run test fixtures or invoke CI/build/validation. TOOL-01 remains in_progress.

## CTX-01 handoff

The existing selected-reference preview digest, transcript hash, reference claims, Skill pins and image manifest remain the admission record. The added response field exposes only a bounded metadata projection after existing Workspace/owner/Project checks and current source verification. There is no new persisted context store, raw prompt/credential output or authorization token. The first-call text-message digest reconstructs the worker's text framing; image parts are verified by actual content hash and size but are not returned or included in that text digest. Historical missing pins and revoked or changed groups remain explicit. Later tool-loop inputs and task/mission families still need additional work; CTX-01 is not marked accepted or fully implemented.

Codex should exercise existing preview/hash compatibility, exact initial worker text framing, selected reference ordering, cross-Workspace/private memory denial, expired or changed sources, Skill reactivation, corrupt or revoked image artifacts, Project revocation and legacy missing pins. Required gates: API-unit and API-scope. No checks have been executed by this implementation pass.

## DEL-01 implementation handoff

Implementation PR: [#37](https://github.com/ehsanasadi72/agentic-company/pull/37). Merged into develop at `31a4dc6c9bda24062cac7684749d1db8a6560a8e`.

The implementation registers GET /api/workspaces/{workspace_id}/deliveries using the existing read policy. It validates Workspace, Mission, Task and private Conversation relationships before selection, binds the bounded keyset cursor to the actor and complete filter scope, and projects six canonical output kinds. Managed bytes use their existing visibility and integrity checks. Patch/application and static/functional QA projections verify the recorded generation and distinguish artifact bytes, receipts and scoped review from functional success or release. Research eligibility reuses the existing citation/export authorization without generating Markdown or inventing a stored revision; the existing Run inspection uses the same reference. A revoked or changed source has no content link or success claim. Existing download/export endpoints retain their authority. No migration or external side effect is introduced.

Production source has been written, integrated with the existing readers and merged into develop. No tests, builds, validators or CI jobs were run by the implementation owner. Codex owns test-source coverage and API-unit/API-scope receipts for scope, cursor reuse, private/Project revocation, altered bytes or receipts, legacy missing links, exact review and export compatibility. The implementation is unverified until those checks run. DEL-02 owns actual document revision persistence and API-03 owns exact document decisions.

## Current ledger and next implementation

M2: 1/36 accepted, 5 in progress, 30 not started. TOOL-01 runtime integration is implemented; RUN-02/RUN-03 private-read paths are present, without claiming broader mission/delegation coverage. CTX-01 broader context coverage remains coding work. DEL-01 production code is present and awaits validation. The next slices must follow actual dependency and acceptance status. The canonical JSON ledger is updated; the generated TASKS.md index should be rendered by Codex in its validation/documentation pass. No acceptance receipts were invented.


Native read runtime integration: [PR #38](https://github.com/ehsanasadi72/agentic-company/pull/38) contains the private conversation TOOL-01/RUN-02/RUN-03 runtime and migration 0104. Acceptance remains pending.
