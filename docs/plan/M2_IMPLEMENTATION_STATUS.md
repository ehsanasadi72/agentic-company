# M2 implementation status

M2 is Verified Execution. Initial integration base: `1ee1194181ef7b1a746984bc27c7c46070a55eca`. The current scope is dependency-ready foundation work, not the entire M2 milestone.

| Card | Implementation checkpoint | Remaining work |
| --- | --- | --- |
| RUN-01 | Previously accepted native Run projection | Keep existing evidence and compatibility |
| TOOL-01 | Internal capability bundle and resolver at `11523a145155b26ea8a95aecb26c1fb603494039` | Codex regression coverage and required gates; RUN-02 durable admission binding and RUN-03 dispatch integration |
| CTX-01 | Initial reference-preview and private Run context manifest at `9614f8e29a870a362eb53503a6a7c6597925b095` | Later tool-call and mission/task-family context coverage; Codex regression coverage and gates |
| DEL-01 | Not started in this batch | Scoped versioned output projection |

The three initial implementation cards depend only on previously accepted FND-02 and, for CTX-01/DEL-01, RUN-01. The other M2 cards follow their actual dependencies in program.json/backlog.json. M0/M1 acceptance remains pending; dependent UX and assurance cards must not be reported dependency-ready merely because their code exists.

Implementation PRs: [#35](https://github.com/ehsanasadi72/agentic-company/pull/35), merged at `543c18dac9c0e9bfdb9cf1ad184517952f7d5408`; [#36](https://github.com/ehsanasadi72/agentic-company/pull/36), merged at `a824963531ec1c6ad7d9dcfee4f2c53c55996050`, contains the initial CTX-01 projection.

## TOOL-01 handoff

The implementation uses the existing ToolGrantRow, ToolInvocationRow, Knowledge policy and Project authority services. It introduces no migration, external API, credential store or new grant. The manifest is bounded by the existing model-call limit. Its digest is for server-side admission binding, not a bearer token. Current single-grant requests continue through their existing path. Multi-tool requests are not enabled until RUN-02 and RUN-03 integrate the new contract.

Codex should cover canonical ordering for two approved native tools, duplicate and ambiguous selection, cross-Workspace/Agent/Project scope, revoked/expired or exhausted grants, changed scope/version/Knowledge policy, foreign function proposals, and per-grant/aggregate receipt ceilings. Execute the card's API-unit, API-scope and PostgreSQL gates and retain source-bound receipts. This implementation pass did not write or run test fixtures or invoke CI/build/validation. TOOL-01 remains in_progress.

## CTX-01 handoff

The existing selected-reference preview digest, transcript hash, reference claims, Skill pins and image manifest remain the admission record. The added response field exposes only a bounded metadata projection after existing Workspace/owner/Project checks and current source verification. There is no new persisted context store, raw prompt/credential output or authorization token. The first-call text-message digest reconstructs the worker's text framing; image parts are verified by actual content hash and size but are not returned or included in that text digest. Historical missing pins and revoked or changed groups remain explicit. Later tool-loop inputs and task/mission families still need additional work; CTX-01 is not marked accepted or fully implemented.

Codex should exercise existing preview/hash compatibility, exact initial worker text framing, selected reference ordering, cross-Workspace/private memory denial, expired or changed sources, Skill reactivation, corrupt or revoked image artifacts, Project revocation and legacy missing pins. Required gates: API-unit and API-scope. No checks have been executed by this implementation pass.

## Current ledger and next implementation

M2: 1/36 accepted, 2 in progress, 33 not started. The next independent card is DEL-01. The canonical JSON ledger is updated; the generated TASKS.md index should be rendered by Codex in its validation/documentation pass. No acceptance receipts were invented.
