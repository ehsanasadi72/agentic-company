# M2 implementation status

M2 is Verified Execution. Initial integration base: `1ee1194181ef7b1a746984bc27c7c46070a55eca`. The current scope is dependency-ready foundation work, not the entire M2 milestone.

| Card | Implementation checkpoint | Remaining work |
| --- | --- | --- |
| RUN-01 | Previously accepted native Run projection | Keep existing evidence and compatibility |
| TOOL-01 | Internal capability bundle and resolver at `11523a145155b26ea8a95aecb26c1fb603494039` | Codex regression coverage and required gates; RUN-02 durable admission binding and RUN-03 dispatch integration |
| CTX-01 | Not started in this batch | Bounded authorized context manifest |
| DEL-01 | Not started in this batch | Scoped versioned output projection |

The three initial implementation cards depend only on previously accepted FND-02 and, for CTX-01/DEL-01, RUN-01. The other M2 cards follow their actual dependencies in program.json/backlog.json. M0/M1 acceptance remains pending; dependent UX and assurance cards must not be reported dependency-ready merely because their code exists.

Implementation PR: [#35](https://github.com/ehsanasadi72/agentic-company/pull/35).

## TOOL-01 handoff

The implementation uses the existing ToolGrantRow, ToolInvocationRow, Knowledge policy and Project authority services. It introduces no migration, external API, credential store or new grant. The manifest is bounded by the existing model-call limit. Its digest is for server-side admission binding, not a bearer token. Current single-grant requests continue through their existing path. Multi-tool requests are not enabled until RUN-02 and RUN-03 integrate the new contract.

Codex should cover canonical ordering for two approved native tools, duplicate and ambiguous selection, cross-Workspace/Agent/Project scope, revoked/expired or exhausted grants, changed scope/version/Knowledge policy, foreign function proposals, and per-grant/aggregate receipt ceilings. Execute the card's API-unit, API-scope and PostgreSQL gates and retain source-bound receipts. This implementation pass did not write or run test fixtures or invoke CI/build/validation. TOOL-01 remains in_progress.
